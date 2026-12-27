"""Isolate copilot tests from the real repository's machine-local state.

Production modules resolve default runtime paths from ``Path.cwd()``,
``find_repo_root()`` and ``Path.home()``. Without isolation, running the unit
suite mutates the operator's ``.runtime/`` and ``~/.omo/memor/copilot/sessions``.

This conftest gives every test a fake repo root in ``tmp_path`` that mirrors the
real top-level entries via symlinks (so asset/schema lookups still resolve),
but owns fresh ``.runtime/`` and ``audit-results/`` directories. It chdirs into
the fake root and patches the module-level path constants that were captured at
import time. Tests that call ``monkeypatch.chdir(tmp_path)`` override the chdir
for their scope and are restored afterwards by monkeypatch.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[2]
_FRESH_DIRS = (".runtime", "audit-results")
_SKIP_ENTRIES = {".git", ".runtime", "audit-results"}


def _build_fake_repo(fake_root: Path) -> Path:
    fake_root.mkdir(parents=True, exist_ok=True)
    for entry in _REPO_ROOT.iterdir():
        if entry.name in _SKIP_ENTRIES:
            continue
        try:
            os.symlink(entry, fake_root / entry.name, target_is_directory=entry.is_dir())
        except OSError:
            continue
    for name in _FRESH_DIRS:
        (fake_root / name).mkdir(exist_ok=True)
    return fake_root


@pytest.fixture(autouse=True)
def _isolate_copilot_runtime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, request) -> Path:
    """Redirect production runtime/memor/session defaults into a fake repo root."""
    import copilot.observ_query as observ_query
    import copilot.quality.health as health
    import copilot.session as session

    fake_root = _build_fake_repo(tmp_path / "fake-repo")
    runtime = fake_root / ".runtime"

    monkeypatch.chdir(fake_root)
    monkeypatch.setattr(
        health, "SKILL_HEALTH_FILE", runtime / "health" / "skill-metrics.jsonl"
    )
    monkeypatch.setattr(
        observ_query, "METRICS_JSONL", runtime / "metrics" / "metrics.jsonl"
    )
    monkeypatch.setattr(
        observ_query, "LEGACY_HEALTH_JSONL", runtime / "health" / "skill-metrics.jsonl"
    )
    monkeypatch.setattr(
        session, "_MEMOR_DIR", runtime / "memor" / "copilot" / "sessions"
    )

    # Some tests derive paths from their own module-level REPO_ROOT (notably
    # test_lc5_integration writes staged fixtures there); point it at the fake
    # root whose symlinks keep read-only fixture/schema lookups working.
    module = getattr(request, "module", None)
    if module is not None and hasattr(module, "REPO_ROOT"):
        monkeypatch.setattr(module, "REPO_ROOT", fake_root)

    return fake_root
