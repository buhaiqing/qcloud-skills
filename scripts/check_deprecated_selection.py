#!/usr/bin/env python3
"""Guard against deprecated CLI/API selections in skill runbooks (AX E5.2).

Scans the ```bash and ```sh fenced blocks of qcloud-*/SKILL.md and
qcloud-*/references/**/*.md for deprecated selections listed in
assets/shared/deprecated_selections.json.

A line is a violation when it contains a deprecated pattern and carries no
teaching/negation marker on the same line (U+274C cross mark, "do not",
"don't", "NOT ", "deprecated", "instead of", "avoid", "anti-pattern").

Exit codes: 0 clean, 1 violations found, 2 usage/config error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Iterator

from gate_inputs import require_nonempty

# qcloud-agsx-ops/SKILL.md is excluded on purpose: it carries pre-existing
# unrelated user edits, so the gate must not report findings against that file.
EXCLUDED_FILES = frozenset({"qcloud-agsx-ops/SKILL.md"})

PATTERNS_REL = Path("assets/shared/deprecated_selections.json")

# Fences may be indented (e.g. list items); match any leading whitespace.
FENCE_OPEN_RE = re.compile(r"^\s*```(?:bash|sh)\b")
FENCE_CLOSE_RE = re.compile(r"^\s*```\s*$")
FENCE_ANY_RE = re.compile(r"^\s*```")

# A line carrying any of these teaches or negates the deprecated option.
# Word markers use word boundaries so "avoids"/"ANNOTATE" do not excuse a line;
# "NOT" stays case-sensitive on purpose so lowercase prose cannot hide a hit.
_NEG_ICASE = ("do not", "don't", "deprecated", "instead of", "avoid", "anti-pattern")
_NEGATION_RE_CASE_INSENSITIVE = re.compile(
    "❌|" + "|".join(rf"(?<!\w){re.escape(m)}(?!\w)" for m in _NEG_ICASE),
    re.IGNORECASE,
)
_NEGATION_NOT_RE = re.compile(r"(?<!\w)NOT(?!\w)")


class ConfigError(RuntimeError):
    """The deprecated-selection data cannot be read; maps to exit code 2."""


def has_teaching_marker(line: str) -> bool:
    """True when the line negates or teaches the deprecated option."""
    if _NEGATION_NOT_RE.search(line):
        return True
    return bool(_NEGATION_RE_CASE_INSENSITIVE.search(line))


def load_patterns(root: Path) -> list[dict[str, str]]:
    """Load the deprecated selections; prefer the scanned root's own copy."""
    candidates = [
        root / PATTERNS_REL,
        Path(__file__).resolve().parent.parent / PATTERNS_REL,
    ]
    path = next((p for p in candidates if p.is_file()), None)
    if path is None:
        raise ConfigError(f"missing {PATTERNS_REL} (looked in {candidates})")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from exc
    if not isinstance(data, list) or not data:
        raise ConfigError(f"{path} must hold a non-empty list")
    for index, entry in enumerate(data):
        if not isinstance(entry, dict) or not {"id", "pattern"} <= set(entry):
            raise ConfigError(f"{path}[{index}] needs string `id` and `pattern`")
    return data


def skill_dirs(root: Path) -> list[Path]:
    """Return the scanned qcloud-* skill directories."""
    return [d for d in sorted(root.glob("qcloud-*")) if d.is_dir()]


def iter_documents(root: Path, dirs: list[Path]) -> Iterator[Path]:
    """Yield each SKILL.md and references/**/*.md file to scan."""
    for skill_dir in dirs:
        skill_md = skill_dir / "SKILL.md"
        if (
            skill_md.is_file()
            and skill_md.relative_to(root).as_posix() not in EXCLUDED_FILES
        ):
            yield skill_md
        refs = skill_dir / "references"
        if not refs.is_dir():
            continue
        for md in sorted(refs.rglob("*.md")):
            if any(part.startswith(".") for part in md.relative_to(refs).parts):
                continue
            if md.relative_to(root).as_posix() not in EXCLUDED_FILES:
                yield md


def iter_fenced_lines(path: Path) -> Iterator[tuple[int, str]]:
    """Yield (lineno, line) for every line inside a closed ```bash / ```sh fence.

    Lines are buffered until the closing fence is seen, so an unterminated fence
    (malformed doc) cannot swallow the rest of the document as shell and report
    prose as a violation.
    """
    in_block = False
    buf: list[tuple[int, str]] = []
    text = path.read_text(encoding="utf-8", errors="replace")
    for lineno, line in enumerate(text.splitlines(), 1):
        if FENCE_CLOSE_RE.match(line):
            if in_block:
                yield from buf
            in_block = False
            buf = []
            continue
        if FENCE_ANY_RE.match(line):
            in_block = bool(FENCE_OPEN_RE.match(line))
            buf = []
            continue
        if in_block:
            buf.append((lineno, line))


def scan(root: Path, patterns: list[dict[str, str]]) -> list[dict[str, object]]:
    """Return every deprecated selection used without a teaching marker."""
    findings: list[dict[str, object]] = []
    for path in iter_documents(root, skill_dirs(root)):
        rel = path.relative_to(root).as_posix()
        for lineno, line in iter_fenced_lines(path):
            if has_teaching_marker(line):
                continue
            for entry in patterns:
                if entry["pattern"] in line:
                    findings.append(
                        {
                            "path": rel,
                            "line": lineno,
                            "id": entry["id"],
                            "pattern": entry["pattern"],
                            "replacement": entry.get("replacement", ""),
                        }
                    )
    return findings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", default=".", help="Repo root to scan (default: .)")
    parser.add_argument("--json", action="store_true", help="emit a machine-readable report")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"ERROR: root not found: {root}", file=sys.stderr)
        return 2

    try:
        patterns = load_patterns(root)
    except ConfigError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    dirs = skill_dirs(root)
    if not require_nonempty(len(dirs), "qcloud-*/ skill dirs", root):
        return 2

    findings = scan(root, patterns)

    if args.json:
        print(
            json.dumps(
                {
                    "root": str(root),
                    "finding_count": len(findings),
                    "findings": findings,
                },
                indent=2,
                sort_keys=False,
            )
        )
    else:
        for hit in findings:
            print(
                f"{hit['path']}:{hit['line']}: {hit['id']}: "
                f"deprecated selection `{hit['pattern']}` — use {hit['replacement']}"
            )
        if findings:
            print(f"FAILED: {len(findings)} deprecated selection(s) found.")
        else:
            print(f"OK: no deprecated selections in {len(dirs)} qcloud-*/ skill dir(s).")

    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
