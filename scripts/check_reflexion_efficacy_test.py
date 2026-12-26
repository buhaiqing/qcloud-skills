#!/usr/bin/env python3
"""Tests for check_reflexion_efficacy.py."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_reflexion_efficacy as crpe


class TestReflexionEfficacyGate(unittest.TestCase):
    """Assert the CI gate for the reflexion memory loop."""

    def _write_thresholds(self, data: dict) -> None:
        # Write to a scratch file, never the tracked repo copy: writing the real
        # thresholds.json here clobbers the shared constants for every later
        # gate run in the same working tree (the file is not restored).
        path = Path(self.tmpdir.name) / "thresholds.json"
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        self._threshold_path = path

    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self._threshold_path = ROOT / "assets" / "shared" / "thresholds.json"

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def _vacuous(self) -> dict:
        """No traces with injection."""
        return {
            "runs_total": 78,
            "runs_with_injection": 0,
            "hint_coverage": 0.0,
            "non_vacuous": False,
            "patterns": {},
        }

    def _non_vacuous(self, n: int = 3) -> dict:
        """n traces carrying ≥1 failure-pattern hint."""
        return {
            "runs_total": 78,
            "runs_with_injection": n,
            "hint_coverage": round(n / 78, 3),
            "non_vacuous": True,
            "patterns": {
                "L3|credential_leak": {
                    "injected_runs": n,
                    "failed_after_injection": 0,
                    "recurred_runs": 0,
                    "prevention_rate": 1.0,
                }
            },
        }

    @patch("subprocess.run")
    def test_vacuous_corpus_exits_1(self, mock_run: unittest.mock.MagicMock) -> None:
        mock_run.return_value.stdout = json.dumps(self._vacuous())
        self._write_thresholds({"reflexion_min_injected_runs": 1})
        with patch.object(crpe, "THRESHOLDS", self._threshold_path):
            with patch.object(crpe, "load_thresholds", crpe.load_thresholds):
                # both live and fixture vacuous => fail-closed
                with patch.object(crpe, "load_efficacy_report", lambda *_a, **_k: self._vacuous()):
                    self.assertEqual(crpe.main(), 1)

    @patch("subprocess.run")
    def test_below_threshold_exits_1(self, mock_run: unittest.mock.MagicMock) -> None:
        self._write_thresholds({"reflexion_min_injected_runs": 5})
        with patch.object(crpe, "THRESHOLDS", self._threshold_path):
            # both live and fixture below threshold => fail
            with patch.object(crpe, "load_efficacy_report", lambda *_a, **_k: self._non_vacuous(3)):
                self.assertEqual(crpe.main(), 1)

    @patch("subprocess.run")
    def test_sufficient_injections_exits_0(self, mock_run: unittest.mock.MagicMock) -> None:
        self._write_thresholds({"reflexion_min_injected_runs": 3})
        with patch.object(crpe, "THRESHOLDS", self._threshold_path):
            with patch.object(crpe, "load_efficacy_report", lambda *_a, **_k: self._non_vacuous(5)):
                self.assertEqual(crpe.main(), 0)

    @patch("subprocess.run")
    def test_missing_threshold_key_exits_2(self, mock_run: unittest.mock.MagicMock) -> None:
        self._write_thresholds({})
        with patch.object(crpe, "THRESHOLDS", self._threshold_path):
            with patch.object(crpe, "load_efficacy_report", lambda *_a, **_k: self._non_vacuous(5)):
                self.assertEqual(crpe.main(), 2)



    @patch("subprocess.run")
    def test_fixture_fallback_when_live_vacuous(self, mock_run: unittest.mock.MagicMock) -> None:
        """Live corpus vacuous (common on clean checkout) but committed fixture has injections => pass."""
        self._write_thresholds({"reflexion_min_injected_runs": 1})

        def fake_report(trace_dir=None, **_k):
            # live (default trace dir) is vacuous; fixture dir is non-vacuous
            if trace_dir and "fixtures" in str(trace_dir):
                return self._non_vacuous(2)
            return self._vacuous()

        with patch.object(crpe, "THRESHOLDS", self._threshold_path):
            with patch.object(crpe, "load_efficacy_report", side_effect=fake_report):
                self.assertEqual(crpe.main(), 0)

    @patch("subprocess.run")
    def test_fixture_vacuous_still_fails(self, mock_run: unittest.mock.MagicMock) -> None:
        """Negative control: vacuous fixture corpus must NOT make the gate pass."""
        self._write_thresholds({"reflexion_min_injected_runs": 1})

        def fake_report(trace_dir=None, **_k):
            if trace_dir and "fixtures" in str(trace_dir):
                return self._vacuous()
            return self._vacuous()

        with patch.object(crpe, "THRESHOLDS", self._threshold_path):
            with patch.object(crpe, "load_efficacy_report", side_effect=fake_report):
                self.assertEqual(crpe.main(), 1)

if __name__ == "__main__":
    unittest.main()
