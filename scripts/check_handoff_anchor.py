#!/usr/bin/env python3
"""Handoff anchor gate: 9 §4 assertions (lower bound, never reduce).

Implements the machine-checkable half of `skill://handoff-anchor` §4 for this
repo. Command bodies are taken verbatim from the skill; only the harness
wrapper (`ck`) is adapted to plain Python. Exit 0 = all pass, 1 = any fail.

Usage:
    python3 scripts/check_handoff_anchor.py [--root ROOT]
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _run(cmd: str, cwd: Path) -> tuple[int, str]:
    r = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=ROOT)
    args = ap.parse_args(argv)
    root = args.root.resolve()
    r0 = root / "handoff" / "R0.md"
    failures: list[str] = []

    def ck(label: str, cmd: str) -> None:
        code, out = _run(cmd, root)
        if code != 0:
            failures.append(f"{label}: exit {code}" + (f" ({out})" if out else ""))

    # 1. workflow chain documented in AGENTS.md
    ck("workflow chain is documented in AGENTS.md",
       "grep -q \"handoff/R0.md\" AGENTS.md && grep -q \"docs/superpowers/retros/\" AGENTS.md")

    # 2. handoff anchor exists with ticket table
    ck("handoff anchor exists with ticket table",
       "test -f handoff/R0.md && grep -q \"^最后更新：\" handoff/R0.md && grep -q \"^| T1\" handoff/R0.md")

    # 3. handoff anchor is at least as new as HEAD (date granularity)
    if r0.is_file():
        m = re.search(r"^最后更新[：:]\s*(\d{4}-\d{2}-\d{2})", r0.read_text(), re.M)
        doc_date = m.group(1) if m else ""
        head_date = subprocess.run(
            ["git", "log", "-1", "--format=%ad", "--date=short"],
            cwd=root, capture_output=True, text=True,
        ).stdout.strip()
        if not (doc_date and head_date and doc_date >= head_date):
            failures.append(f"handoff anchor is at least as new as HEAD: doc={doc_date!r} head={head_date!r}")
    else:
        failures.append("handoff anchor is at least as new as HEAD: handoff/R0.md missing")

    # 4. handoff anchor is newer than every tracked change (file mtime)
    if r0.is_file():
        r0_mtime = r0.stat().st_mtime
        r = subprocess.run(["git", "diff", "--name-only", "HEAD"], cwd=root,
                           capture_output=True, text=True)
        for f in r.stdout.split():
            p = root / f
            if p.is_file() and p.stat().st_mtime > r0_mtime:
                failures.append(f"handoff anchor is newer than every tracked change: {f} is newer than R0.md")
                break
    else:
        failures.append("handoff anchor is newer than every tracked change: handoff/R0.md missing")

    # 5. handoff anchor records this round's gate counts (verbatim skill §4 body)
    ck("handoff anchor records this round's gate counts",
       "grep -qE \"check-claims.*PASS=[0-9]+ FAIL=[0-9]+\" handoff/R0.md")

    # 6. handoff anchor has no open ticket (pending/running)
    if r0.is_file():
        text = r0.read_text()
        if re.search(r"^\| T[0-9]+ \|.*\| (pending|running)[^|]*\|", text, re.M):
            failures.append("handoff anchor has no open ticket: found pending/running ticket")
    else:
        failures.append("handoff anchor has no open ticket: handoff/R0.md missing")

    # 7. AGENTS.md points at the handoff spec single source
    ck("AGENTS.md points at the handoff spec single source",
       "grep -q \"skill://handoff-anchor\" AGENTS.md")

    # 8. handoff-referenced doc paths exist (outside ticket table)
    if r0.is_file():
        lines = [ln for ln in r0.read_text().splitlines() if not ln.strip().startswith("| T")]
        blob = "\n".join(lines)
        for p in sorted(set(re.findall(r"docs/[a-z0-9/_.-]+\.md", blob))):
            if not (root / p).is_file():
                failures.append(f"handoff-referenced doc paths exist: missing {p}")
                break
    else:
        failures.append("handoff-referenced doc paths exist: handoff/R0.md missing")

    # 9. semantic backlog cites existing owner paths
    if r0.is_file():
        text = r0.read_text()
        m_start = text.find("<!-- semantic-backlog:start -->")
        m_end = text.find("<!-- semantic-backlog:end -->")
        if m_start != -1 and m_end != -1 and m_end > m_start:
            section = text[m_start:m_end]
            for p in sorted(set(re.findall(r"(?:src|packages|scripts|docs|\.codebuddy)/[A-Za-z0-9_./-]+", section))):
                if not (root / p).is_file():
                    failures.append(f"semantic backlog cites existing owner paths: missing {p}")
                    break
        else:
            failures.append("semantic backlog cites existing owner paths: markers missing")
    else:
        failures.append("semantic backlog cites existing owner paths: handoff/R0.md missing")

    if failures:
        for f in failures:
            print(f"FAIL: {f}", file=sys.stderr)
        print(f"FAILED: {len(failures)} assertion(s)", file=sys.stderr)
        return 1
    print("OK: 9 handoff-anchor assertion(s) passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
