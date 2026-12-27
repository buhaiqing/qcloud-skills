#!/usr/bin/env python3
"""Auto-restore committed assets and surface repo-state drift after a pytest session.

Defence-in-depth against test pollution (H-10): even if a test forgets a
tearDown and writes into the production assets tree, this conftest
snapshots the load-bearing files at session start and restores them
at session finish, regardless of pass/fail. The restore is *additive* —
it does not silence legitimate production-state writes the suite wants
to assert; it only catches the case where a test forgot to clean up.

H-60 extends the invariant signal to machine-local production dirs
(``audit-results/``, ``.runtime/``): the session snapshots every file
under those dirs and, at finish, prints one consolidated WARN listing
added/removed/changed counts and up to 5 example paths. It never
deletes or overwrites them (they are gitignored local artifacts that
smoke/CLI runs may legitimately produce); the signal makes drift
visible rather than silently accumulating.

If a test wants to assert a permanent change to a committed file, it
must commit it in the same change and the snapshot check below will
warn (not fail) so the discrepancy stays visible.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Sequence

import pytest

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT_KEYS = ("assets/shared/thresholds.json",)
# Machine-local production dirs that tests must not silently mutate (H-60).
GUARDED_DIRS = ("audit-results", ".runtime")

_SNAPSHOT: dict[str, tuple[str, int]] = {}
_TREE_SNAPSHOT: dict[str, tuple[int, str]] = {}


def _sha256_file(path: Path) -> str:
    """Return the hex sha256 digest of a file's bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot_tree(root: Path, rel_dirs: Sequence[str]) -> dict[str, tuple[int, str]]:
    """Return ``{relative_posix_path: (size, sha256)}`` for files under *rel_dirs*.

    Only existing files are included. Paths are relative to *root* and use
    POSIX separators so the result is stable across platforms.
    """
    snap: dict[str, tuple[int, str]] = {}
    for rel_dir in rel_dirs:
        base = root / rel_dir
        if not base.exists():
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            try:
                snap[rel] = (path.stat().st_size, _sha256_file(path))
            except OSError:
                # File disappeared or became unreadable during the walk; skip it
                # so the guard stays best-effort and never breaks the session.
                continue
    return snap


def diff_tree(
    before: dict[str, tuple[int, str]],
    after: dict[str, tuple[int, str]],
) -> tuple[list[str], list[str], list[str]]:
    """Return ``(added, removed, changed)`` relative-path lists.

    Each list is sorted. *changed* means the path exists in both snapshots
    but its ``(size, sha256)`` fingerprint differs.
    """
    before_keys = set(before)
    after_keys = set(after)
    added = sorted(after_keys - before_keys)
    removed = sorted(before_keys - after_keys)
    changed = sorted(path for path in (before_keys & after_keys) if before[path] != after[path])
    return added, removed, changed


def pytest_sessionstart(session: pytest.Session) -> None:
    """Snapshot the load-bearing files before any test runs."""
    for rel in SNAPSHOT_KEYS:
        p = ROOT / rel
        if p.exists():
            _SNAPSHOT[rel] = (p.read_text(encoding="utf-8"), p.stat().st_size)
        else:
            _SNAPSHOT[rel] = ("", -1)
    _TREE_SNAPSHOT.clear()
    _TREE_SNAPSHOT.update(snapshot_tree(ROOT, GUARDED_DIRS))


def _warn_tree_drift(added: list[str], removed: list[str], changed: list[str]) -> None:
    """Emit one consolidated WARN for guarded-dir drift (H-60)."""
    parts = [f"added={len(added)}", f"removed={len(removed)}", f"changed={len(changed)}"]
    examples = (added + changed + removed)[:5]
    example_str = ", ".join(examples) if examples else "(none)"
    sys.stderr.write(
        "\nconftest.py: WARN guarded dirs drifted from session snapshot "
        f"({', '.join(parts)}). "
        f"Examples: {example_str}. "
        "These dirs are machine-local; do not leave production-path writes in tests. "
        "If intentional (smoke/CLI), no restore is performed.\n"
    )


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """Restore load-bearing files; warn if guarded dirs drifted."""
    for rel, (text, size) in _SNAPSHOT.items():
        p = ROOT / rel
        if not p.exists():
            continue
        current = p.read_text(encoding="utf-8")
        # Only restore if the change is *exactly* what a known polluting
        # test pattern produces (single-key dict, <committed size) — this
        # avoids clobbering legitimate session-level edits.
        try:
            current_parsed = json.loads(current)
        except json.JSONDecodeError:
            current_parsed = None
        if (
            isinstance(current_parsed, dict)
            and len(current_parsed) <= 2
            and len(current) < size
        ):
            p.write_text(text, encoding="utf-8")
            sys.stderr.write(
                f"\nconftest.py: restored {rel} ({size} bytes) — "
                f"a test wrote a partial/single-key dict and left it on disk; "
                f"please move that test into a tempfile.TemporaryDirectory.\n"
            )
        elif current != text:
            sys.stderr.write(
                f"\nconftest.py: WARN {rel} drifted from session snapshot "
                f"({len(current)} bytes vs {size} committed). "
                f"If intentional, commit it; otherwise the polluting test "
                f"needs a tempdir fix.\n"
            )

    added, removed, changed = diff_tree(_TREE_SNAPSHOT, snapshot_tree(ROOT, GUARDED_DIRS))
    if added or removed or changed:
        _warn_tree_drift(added, removed, changed)
