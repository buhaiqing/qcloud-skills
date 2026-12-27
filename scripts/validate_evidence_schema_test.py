#!/usr/bin/env python3
"""Regression tests for evidence schema validator (H-11 rotation)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "scripts" / "fixtures" / "evidence" / "evidence-safety-clean.jsonl"


def _run_validator(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "scripts/validate_evidence_schema.py", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def _one_record() -> dict:
    line = next(
        raw
        for raw in FIXTURE.read_text(encoding="utf-8").splitlines()
        if raw.strip()
    )
    return json.loads(line)


def test_jsonl_fixture_passes():
    r = _run_validator(str(FIXTURE))
    assert r.returncode == 0, r.stdout + r.stderr


def test_rotated_jsonl_archive_is_parsed_as_jsonl(tmp_path: Path):
    # H-11: rotated archives are named evidence-<run>.jsonl.N and must be
    # validated line-by-line (JSONL), not as a single JSON document.
    rotated = tmp_path / "evidence-r.jsonl.1"
    rec = _one_record()
    rotated.write_text(
        json.dumps(rec, ensure_ascii=False) + "\n" + json.dumps(rec, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    r = _run_validator(str(rotated))
    assert r.returncode == 0, r.stdout + r.stderr


def test_rotated_jsonl_malformed_line_fails(tmp_path: Path):
    bad = tmp_path / "evidence-r.jsonl.2"
    rec = _one_record()
    bad.write_text(json.dumps(rec, ensure_ascii=False) + "\n{not-json}\n", encoding="utf-8")
    r = _run_validator(str(bad))
    assert r.returncode == 1
    assert "cannot parse JSONL line" in (r.stdout + r.stderr)


def test_rotated_jsonl_freshness_flags_work(tmp_path: Path):
    p = tmp_path / "evidence-aged.jsonl.1"
    rec = _one_record()
    rec["provenance"]["captured_at"] = "2000-01-01T00:00:00Z"
    p.write_text(json.dumps(rec, ensure_ascii=False) + "\n", encoding="utf-8")
    r = _run_validator("--max-age-days", "30", "--min-records", "1", str(p))
    assert r.returncode == 1
    out = r.stdout + r.stderr
    assert "0 fresh record(s) read" in out
    assert "aged out" in out
