#!/usr/bin/env python3
"""
check_doc_cli_flags.py — AX C2 documentation CLI-flag drift guard.

The tccli global option is lowercase ``--region``. The uppercase spelling
``--Region`` is drift and must not appear in product documentation.

Scope: ``qcloud-*/SKILL.md``, ``qcloud-*/references/**/*.md``, ``README.md`` and
``README_CN.md``. Documentation under ``docs/superpowers/**`` and
``audit-results/**`` is not scanned.

Excluded file: ``qcloud-agsx-ops/SKILL.md``. It carries pre-existing unrelated
user edits (one remaining ``--Region`` on the sandbox-tool example), so only that
file is skipped — every other qcloud-* doc is scanned.

Only the exact token ``--Region`` is flagged, and only when it is not followed by
an alphanumeric or underscore character. ``--RegionId`` is the Aliyun spelling
mentioned in warnings and therefore never matches. ``--SecretId`` and
``--SecretKey`` are not flagged either: they collide with legitimate CAM API
parameters (for example ``ListApiKey --SecretId``), so the gate stays narrow to
avoid false positives.

Exit codes:
  0 = clean
  1 = violations found (path:line + snippet)
  2 = missing root or no qcloud-* directories

Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from gate_inputs import require_nonempty

EXCLUDED_FILES = {"qcloud-agsx-ops/SKILL.md"}
SKIPPED_DIR_NAMES = {"superpowers", "audit-results"}
ROOT_DOCS = ("README.md", "README_CN.md")
DRIFT_RE = re.compile(r"--Region(?![A-Za-z0-9_])")
MESSAGE = "tccli global option is lowercase --region (found --Region)"

# GetMonitorData does not accept --Dimensions; the required parameter is
# --Instances (Array of Instance with a nested Dimensions). Measured on tccli
# 3.1.211.1: `tccli monitor GetMonitorData --Dimensions '[]'` -> rc=252
# ("Unknown options"), while `--Instances '[]'` reaches credential validation
# (rc=255). The dynamic AX eval (2026-12-27) found this in a bare-baseline
# answer, and 53 doc occurrences were fixed in the same change set.
GETMONITORDATA_DIMENSIONS_RE = re.compile(r"GetMonitorData[^\n]*\n(?:[^\n]*\n){0,6}?[^\n]*--Dimensions")
GETMONITORDATA_MESSAGE = (
    "GetMonitorData requires --Instances with nested Dimensions "
    "(--Dimensions is rejected, exit 252)"
)


def iter_markdown_files(root: Path) -> list[Path]:
    """Return the markdown files covered by the gate, in a stable order."""
    files: list[Path] = []
    for skill_dir in sorted(root.glob("qcloud-*")):
        if not skill_dir.is_dir():
            continue
        skill_md = skill_dir / "SKILL.md"
        if skill_md.is_file() and skill_md.relative_to(root).as_posix() not in EXCLUDED_FILES:
            files.append(skill_md)
        refs = skill_dir / "references"
        if refs.is_dir():
            files.extend(
                path
                for path in sorted(refs.rglob("*.md"))
                if not SKIPPED_DIR_NAMES.intersection(path.relative_to(skill_dir).parts)
            )
    for name in ROOT_DOCS:
        doc = root / name
        if doc.is_file():
            files.append(doc)
    return files


def scan_file(path: Path, root: Path) -> list[dict[str, object]]:
    """Return one finding per ``--Region`` or GetMonitorData --Dimensions hit."""
    findings: list[dict[str, object]] = []
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    for lineno, line in enumerate(lines, 1):
        for _match in DRIFT_RE.finditer(line):
            findings.append(
                {
                    "path": path.relative_to(root).as_posix(),
                    "line": lineno,
                    "message": MESSAGE,
                    "snippet": line.strip(),
                }
            )
    for match in GETMONITORDATA_DIMENSIONS_RE.finditer(text):
        lineno = text[: match.start()].count("\n") + 1
        findings.append(
            {
                "path": path.relative_to(root).as_posix(),
                "line": lineno,
                "message": GETMONITORDATA_MESSAGE,
                "snippet": lines[lineno - 1].strip() if lineno <= len(lines) else "",
            }
        )
    return findings


def run(root: Path) -> tuple[list[dict[str, object]], dict[str, object]]:
    """Scan ``root`` and return the findings plus a machine-readable report."""
    skill_dirs = [path for path in sorted(root.glob("qcloud-*")) if path.is_dir()]
    files = iter_markdown_files(root)
    findings: list[dict[str, object]] = []
    for path in files:
        findings.extend(scan_file(path, root))
    report = {
        "root": str(root),
        "skill_dirs": len(skill_dirs),
        "files_scanned": len(files),
        "finding_count": len(findings),
        "findings": findings,
    }
    return findings, report


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI parser."""
    parser = argparse.ArgumentParser(description="Guard docs against tccli flag drift.")
    parser.add_argument("--root", default=".", help="Repository root (default: .)")
    parser.add_argument("--json", action="store_true", help="emit a machine-readable report")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the gate and return its exit code."""
    args = build_parser().parse_args(argv)
    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"ERROR: root not found: {root}", file=sys.stderr)
        return 2

    findings, report = run(root)
    if not require_nonempty(report["skill_dirs"], "qcloud-* skill dirs", root):
        return 2
    if not require_nonempty(report["files_scanned"], "markdown files", root):
        return 2

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=False))
    elif findings:
        for hit in findings:
            print(f"{hit['path']}:{hit['line']}: {hit['message']}")
            print(f"  → {hit['snippet']}")
        print(f"FAILED: {len(findings)} finding(s) found.")
    else:
        print(
            f"OK: no CLI flag drift found in {report['files_scanned']} file(s) "
            f"across {report['skill_dirs']} qcloud-* dir(s)."
        )
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
