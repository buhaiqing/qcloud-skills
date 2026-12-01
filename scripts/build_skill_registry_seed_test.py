#!/usr/bin/env python3
"""Regression tests for the L32 skip/pass accounting in build_skill_registry --check.

KPI#3's floor is ">=5 parseable golden files". A seed placeholder counts as a
file but verifies nothing, so a seed-only skill used to read as "5 golden
scenarios" with no hint that zero assertions could run. The floor is unchanged
(spec-mandated); the fix is that --check now also reports the seed/real split.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "build_skill_registry.py"


def _seed() -> dict:
    return {
        "_seed": True,
        "_seed_generator": "generate_golden_seeds.py",
        "intent": "seed",
        "expected": {"fixture": None, "assertions": [{"path": "$.Response", "op": "exists"}]},
    }


def _real() -> dict:
    return {
        "intent": "real",
        "expected": {"fixture": "assets/fixtures/x.json", "assertions": [{"path": "$.Response", "op": "exists"}]},
    }


class SeedBreakdownTest(unittest.TestCase):
    def test_is_seed_scenario_keys_on_seed_marker_only(self) -> None:
        """Must agree with sandbox_e2e: only `_seed: true` is a seed.

        A non-seed scenario with no fixture is an authoring error there (exit 1),
        so folding it into the seed bucket would hide that error (Critic r2 M-3).
        """
        sys.path.insert(0, str(SCRIPT.parent))
        try:
            import build_skill_registry as bsr
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as td:
            seed = Path(td) / "seed.json"
            seed.write_text(json.dumps(_seed()), encoding="utf-8")
            real = Path(td) / "real.json"
            real.write_text(json.dumps(_real()), encoding="utf-8")
            nofix = Path(td) / "nofix.json"
            nofix.write_text(json.dumps({"intent": "x", "expected": {"fixture": None}}), encoding="utf-8")
            self.assertTrue(bsr._is_seed_scenario(seed))
            self.assertFalse(bsr._is_seed_scenario(real))
            # NOT a seed: it is an authoring error, reported separately.
            self.assertFalse(bsr._is_seed_scenario(nofix))

    def test_seed_marker_with_fixture_is_not_a_seed(self) -> None:
        """Critic r3 MAJOR-3: the skip predicate must match sandbox_e2e exactly.

        sandbox_e2e only SKIPs when there is no fixture AND ``_seed`` is set, so a
        ``_seed`` scenario that does name a fixture is executed there. Counting it
        as a seed here would understate coverage.
        """
        sys.path.insert(0, str(SCRIPT.parent))
        try:
            import build_skill_registry as bsr
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as td:
            marker_only = Path(td) / "m.json"
            marker_only.write_text(json.dumps(_seed()), encoding="utf-8")
            # The discriminating case: _seed marker AND a named fixture.
            # sandbox_e2e executes this one, so it must not be counted as a seed.
            marker_plus_fixture = Path(td) / "mf.json"
            marker_plus_fixture.write_text(
                json.dumps(
                    {
                        "_seed": True,
                        "intent": "seed marker but a fixture is named",
                        "expected": {
                            "fixture": "assets/fixtures/x.json",
                            "assertions": [{"path": "$.Response", "op": "exists"}],
                        },
                    }
                ),
                encoding="utf-8",
            )
            self.assertTrue(bsr._is_seed_scenario(marker_only))
            self.assertFalse(bsr._is_seed_scenario(marker_plus_fixture))

    def test_fixture_present_requires_the_file_on_disk(self) -> None:
        """`non-seed` must not be reported as verifiable (Critic r2 M-2).

        A scenario naming a fixture that was never authored cannot run an
        assertion, so it must not inflate the "with a fixture on disk" count.
        """
        sys.path.insert(0, str(SCRIPT.parent))
        try:
            import build_skill_registry as bsr
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as td:
            skill = Path(td)
            (skill / "assets" / "golden").mkdir(parents=True)
            (skill / "assets" / "fixtures").mkdir(parents=True)
            ghost = skill / "assets" / "golden" / "ghost.json"
            ghost.write_text(json.dumps(_real()), encoding="utf-8")  # names fixtures/x.json
            self.assertFalse(bsr._fixture_present(ghost, skill))
            (skill / "assets" / "fixtures" / "x.json").write_text("{}", encoding="utf-8")
            self.assertTrue(bsr._fixture_present(ghost, skill))

    def test_check_reports_assertion_capability_and_seed_counts(self) -> None:
        """--check on a real repo must print the split, not just a bare OK."""
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--check"],
            capture_output=True,
            text=True,
            cwd=str(SCRIPT.parent.parent),
            check=False,
        )
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0, msg=out)
        self.assertIn("with a fixture on disk", out)
        self.assertIn("seed placeholder", out)
        # A repo where no golden has a fixture must name that condition.
        self.assertIn("can run 0 assertions", out)


if __name__ == "__main__":
    from unittest import main

    main()
