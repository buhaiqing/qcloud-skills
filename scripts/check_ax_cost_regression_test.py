#!/usr/bin/env python3
"""Unit tests for scripts/check_ax_cost_regression.py."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "check_ax_cost_regression.py"

TOL = {"quality": 0.1, "success": 0.1, "cost_ratio": 0.25}


def _arms(quality=5.0, tokens_in=100, tokens_out=50, tokens_cache=1000, success=1.0):
    base = {
        "quality_mean": quality,
        "success_rate": success,
        "tokens_in": {"mean": tokens_in},
        "tokens_out": {"mean": tokens_out},
        "tokens_cache": {"mean": tokens_cache},
    }
    return {"arms": [
        {"name": "A-skill", "summary": dict(base)},
        {"name": "C-combo", "summary": dict(base)},
        {"name": "M-minimal", "summary": dict(base)},
    ]}


def _run(arms: dict, baseline: dict) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "arms.json").write_text(json.dumps(arms), encoding="utf-8")
        (root / "baseline.json").write_text(json.dumps(baseline), encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--arms", str(root / "arms.json"),
             "--baseline", str(root / "baseline.json")],
            capture_output=True, text=True, check=False,
        )


class CostRegressionGateTests(unittest.TestCase):
    def test_identical_measurement_passes(self) -> None:
        arms = _arms()
        result = _run(arms, arms)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("OK:", result.stdout)

    def test_cost_growth_fails(self) -> None:
        baseline = _arms()
        grown = _arms(tokens_in=900)
        result = _run(grown, baseline)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("mean tokens grew", result.stdout)

    def test_quality_drop_fails(self) -> None:
        baseline = _arms()
        dropped = _arms(quality=3.0)
        result = _run(dropped, baseline)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("quality regressed", result.stdout)

    def test_missing_baseline_arm_fails(self) -> None:
        baseline = _arms()
        missing = _arms()
        missing["arms"] = [a for a in missing["arms"] if a["name"] != "A-skill"]
        result = _run(missing, baseline)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("missing from the candidate", result.stdout)

    def test_missing_input_is_exit_2_not_regression(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "--arms", f"{tmp}/nope.json",
                 "--baseline", f"{tmp}/nope2.json"],
                capture_output=True, text=True, check=False,
            )
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()