#!/usr/bin/env python3
"""Negative controls for the 9 §4 handoff-anchor assertions.

Each control breaks exactly one assertion in an isolated temp repo and asserts
the gate goes red with that assertion's label. Wired into pytest by CI.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "scripts" / "check_handoff_anchor.py"
LABELS = [
    "workflow chain is documented in AGENTS.md",
    "handoff anchor exists with ticket table",
    "handoff anchor is at least as new as HEAD",
    "handoff anchor is newer than every tracked change",
    "handoff anchor records this round's gate counts",
    "handoff anchor has no open ticket",
    "AGENTS.md points at the handoff spec single source",
    "handoff-referenced doc paths exist",
    "semantic backlog cites existing owner paths",
]


@pytest.fixture
def sandbox(tmp_path: Path) -> Path:
    for rel in ("AGENTS.md", "handoff/R0.md", "scripts/check_handoff_anchor.py"):
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, target)
    r0 = tmp_path / "handoff" / "R0.md"
    r0.write_text(r0.read_text().replace("最后更新：2026-12-27", f"最后更新：{date.today().isoformat()}"))
    for rel in set(re.findall(r"docs/[a-z0-9/_.-]+\.md", r0.read_text())):
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, target)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=tmp_path, check=True)
    return tmp_path


def run_gate(root: Path) -> tuple[int, str, str]:
    proc = subprocess.run([sys.executable, str(GATE), "--root", str(root)],
                          capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


def test_baseline_passes_all_nine(sandbox: Path) -> None:
    code, out, err = run_gate(sandbox)
    assert code == 0, err
    assert "9 handoff-anchor assertion(s) passed" in out


@pytest.mark.parametrize("label", LABELS)
def test_negative_controls(sandbox: Path, label: str) -> None:
    r0 = sandbox / "handoff" / "R0.md"
    agents = sandbox / "AGENTS.md"
    text, doc = r0.read_text(), agents.read_text()

    if label == LABELS[0]:
        doc = doc.replace("docs/superpowers/retros/", "docs/superpowers/xxx/")
    elif label == LABELS[1]:
        text = "\n".join(ln for ln in text.splitlines() if not ln.startswith("| T1"))
    elif label == LABELS[2]:
        text = text.replace("最后更新：", "最后更新：2000-01-01 # ")
    elif label == LABELS[3]:
        agents.write_text(doc + "\n# touch\n")
        os.utime(agents, (r0.stat().st_mtime + 60,) * 2)
    elif label == LABELS[4]:
        text = "\n".join(ln for ln in text.splitlines() if "PASS=" not in ln)
    elif label == LABELS[5]:
        text = text.replace("| done |", "| pending |", 1)
    elif label == LABELS[6]:
        doc = doc.replace("skill://handoff-anchor", "skill://removed")
    elif label == LABELS[7]:
        text += "\nSee docs/no-such-handoff-doc.md for details.\n"
    elif label == LABELS[8]:
        text = text.replace("docs · handoff/R0.md", "scripts/no-such-owner.py")

    if label != LABELS[3]:
        r0.write_text(text)
        agents.write_text(doc)
    code, _, err = run_gate(sandbox)
    assert code == 1, f"{label} did not fail"
    assert f"FAIL: {label}:" in err, err
