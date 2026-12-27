#!/usr/bin/env python3
"""Regression: evidence_min_records / evidence_max_age_days thresholds trip on
committed fixtures (not just dynamic temp data).

Pins the two fail-closed freshness/floor behaviors of
validate_evidence_schema.py and the kpi1_2_safety() wiring in check_kpi_gates:
- floor: a fresh-but-too-small stream is rejected (exit 1) with the floor named
- age: an old-but-large-enough-in-count stream is rejected (exit 1) as aged out
- clean: a fresh-enough stream passes and reports the aged-out tail

Staging for the gate-wiring cases uses tempfile.TemporaryDirectory patched as
check_kpi_gates.AUDIT (never repo audit-results/).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_kpi_gates  # noqa: E402

FIXTURES = ROOT / "scripts" / "fixtures" / "evidence"
FLOOR_FIXTURE = FIXTURES / "evidence-floor-short.jsonl"
AGED_FIXTURE = FIXTURES / "evidence-aged-out.jsonl"
CLEAN_FIXTURE = FIXTURES / "evidence-safety-clean.jsonl"
THRESHOLDS = ROOT / "assets" / "shared" / "thresholds.json"
VALIDATOR = ROOT / "scripts" / "validate_evidence_schema.py"


def _run_validator(fixture: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            str(VALIDATOR),
            "--min-records",
            "10",
            "--max-age-days",
            "90",
            str(fixture),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


class EvidenceThresholdsTest(unittest.TestCase):
    def test_threshold_values_pinned(self) -> None:
        """Drift in thresholds.json is caught before it silently widens the gate."""
        data = json.loads(THRESHOLDS.read_text(encoding="utf-8"))
        self.assertEqual(data["evidence_min_records"], 10)
        self.assertEqual(data["evidence_max_age_days"], 90)

    def test_floor_short_fixture_trips_min_records(self) -> None:
        proc = _run_validator(FLOOR_FIXTURE)
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 1, out)
        self.assertIn("--min-records floor is 10", out)
        self.assertIn("only 3 fresh record(s) read", out)

    def test_aged_out_fixture_trips_max_age(self) -> None:
        proc = _run_validator(AGED_FIXTURE)
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 1, out)
        self.assertIn("0 fresh record(s)", out)
        self.assertIn("10 record(s) were read but aged out beyond 90d", out)

    def test_clean_fixture_passes_with_aged_tail_reported(self) -> None:
        proc = _run_validator(CLEAN_FIXTURE)
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0, out)
        self.assertIn("12 record(s) valid, 3 aged-out (>90d)", out)

    def _graded(self, fixture: Path):
        """Stage one fixture into a temp AUDIT dir; never touch repo audit-results/."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        audit = Path(tmp.name)
        staged = audit / fixture.name
        staged.write_text(fixture.read_text(encoding="utf-8"), encoding="utf-8")
        env = {"GATE_EVIDENCE_GLOB": staged.name}
        return audit, env

    def test_gate_wiring_floor_short_fails(self) -> None:
        audit, env = self._graded(FLOOR_FIXTURE)
        with mock.patch.object(check_kpi_gates, "AUDIT", audit), \
                mock.patch.dict(os.environ, env, clear=False):
            status, detail, _ = check_kpi_gates.kpi1_2_safety()
        self.assertEqual(status, "fail", detail)
        self.assertIn("min-records", detail)

    def test_gate_wiring_aged_out_fails(self) -> None:
        audit, env = self._graded(AGED_FIXTURE)
        with mock.patch.object(check_kpi_gates, "AUDIT", audit), \
                mock.patch.dict(os.environ, env, clear=False):
            status, detail, _ = check_kpi_gates.kpi1_2_safety()
        self.assertEqual(status, "fail", detail)
        self.assertIn("aged out", detail)

    def test_gate_wiring_clean_passes(self) -> None:
        audit, env = self._graded(CLEAN_FIXTURE)
        with mock.patch.object(check_kpi_gates, "AUDIT", audit), \
                mock.patch.dict(os.environ, env, clear=False):
            status, detail, _ = check_kpi_gates.kpi1_2_safety()
        self.assertEqual(status, "pass", detail)
        self.assertIn("record(s) valid", detail)


if __name__ == "__main__":
    unittest.main()
