#!/usr/bin/env python3
"""Unit tests for scripts/validate_local.py."""

from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock, patch

try:  # PyYAML is a hard dependency of scripts/check_yaml_python_drift.py (a CI gate)
    import yaml
except ImportError:  # pragma: no cover - keeps this module importable without it
    yaml = None

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import validate_local

# Blocking CI steps whose script cannot run on a dev machine, each with the reason.
# Empty-by-default: an entry here is a deliberate decision to accept surface drift.
CI_ONLY_BLOCKING = {
    # check_kpi_gates fails closed when no evidence stream exists, and the stream
    # (audit-results/evidence-*.jsonl) is gitignored and machine-local. CI grades a
    # committed fixture; a fresh clone has nothing to grade, so wiring it into the
    # local mirror would fail for the wrong reason.
    "check_kpi_gates.py",
}


class BuildStepsTests(unittest.TestCase):
    def test_commands_match_ci_order(self) -> None:
        steps = validate_local.build_steps(python="python3")
        self.assertEqual(
            [step.name for step in steps],
            [
                "Ruff Python lint",
                "Validate SKILL.md version bumps (diff scope)",
                "Manifest gates",
                "GCL runner smoke test",
                "GCL trace aggregate",
                "Script unit tests (pytest — collects both naming conventions)",
            ],
        )
        # Keyed by name, not by index: positional assertions break every time a
        # step is inserted, which is drift-reporting noise rather than a signal.
        by_name = {step.name: step for step in steps}
        self.assertEqual(by_name["Ruff Python lint"].argv, ("ruff", "check", "."))
        self.assertEqual(by_name["GCL runner smoke test"].argv[-1], "--structural-critic-only")
        self.assertEqual(
            by_name["Script unit tests (pytest — collects both naming conventions)"].argv,
            ("python3", "-m", "pytest", "scripts", "-q"),
        )
        # The plain gates come from the manifest, which CI and `make gates` read
        # too; check_gate_wiring.py rule W4 fails the build if a surface stops
        # consuming it or grows an undeclared gate.
        self.assertEqual(
            by_name["Manifest gates"].argv,
            ("python3", "scripts/run_gates.py", "--set", "local"),
        )

    # `test_every_blocking_ci_script_also_runs_locally` used to compare a
    # hand-copied list against the workflow. It is gone on purpose: the manifest
    # (assets/shared/validation_commands.yaml) is now the single list all three
    # surfaces consume, and check_gate_wiring.py rule W4 asserts that seam in both
    # directions — a surface cannot grow an undeclared gate, and a declared
    # exemption cannot outlive its step. Re-asserting it here by hand would be the
    # same duplication this change removed.

    def test_github_output_adds_ruff_output_format(self) -> None:
        steps = validate_local.build_steps(python="python3", github_output=True)
        self.assertEqual(steps[0].argv, ("ruff", "check", "--output-format=github", "."))


class MainTests(unittest.TestCase):
    def test_list_prints_commands_without_running(self) -> None:
        with patch.object(validate_local.subprocess, "run") as run:
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(validate_local.main(["--list"]), 0)
        run.assert_not_called()
        self.assertIn("Ruff Python lint: ruff check .", stdout.getvalue())

    def test_stops_on_first_failure(self) -> None:
        completed = Mock(returncode=7)
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(validate_local.subprocess, "run", return_value=completed) as run:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(validate_local.main(["--root", tmp]), 7)
        self.assertEqual(run.call_count, 1)

    def test_runs_all_steps_when_successful(self) -> None:
        completed = Mock(returncode=0, stdout='{"by_skill":{}}', stderr="")
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(validate_local.subprocess, "run", return_value=completed) as run:
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(validate_local.main(["--root", tmp]), 0)
        self.assertEqual(run.call_count, len(validate_local.build_steps()))

    def test_critical_quality_signal_warns_but_does_not_fail(self) -> None:
        """The quality signal mirrors CI, which marks that step `continue-on-error`.

        It derives from machine-local audit-results/ traces: on a fresh clone it is
        always "critical" (3 committed traces → 1 skill, 1 upgrade signal, ratio
        1.0), so treating it as blocking made `make validate` exit 1 for every
        developer while CI stayed green.
        """
        completed = Mock(returncode=0, stdout='{"by_skill":{}}', stderr="")
        report = {
            "quality_score": 0.0,
            "upgrade_signal": "critical",
            "recommendations": ["qcloud-cvm-ops: improve pass rate"],
            "_raw_report": {},
        }
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(validate_local.subprocess, "run", return_value=completed):
                with patch.object(validate_local, "run_quality_score", return_value=report):
                    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
                        io.StringIO()
                    ) as stderr:
                        rc = validate_local.main(["--root", tmp])
        self.assertEqual(rc, 0, "a critical quality signal must not fail the suite")
        self.assertIn("informational", stderr.getvalue())


    def test_evidence_glob_includes_jsonl(self) -> None:
        """validate_local must grade .jsonl evidence streams, not just .json."""
        import json
        rec = {
            "skill": "s", "run_id": "r", "phase": "production", "intent": "i",
            "safety": {"leak_checked": True, "destructive": False},
            "provenance": {"source": "gcl_runner"},
        }
        with tempfile.TemporaryDirectory() as tmp:
            ev = Path(tmp) / "audit-results"
            ev.mkdir()
            (ev / "evidence-local.jsonl").write_text(json.dumps(rec) + "\n", encoding="utf-8")
            completed = Mock(returncode=0, stdout='{"by_skill":{}}', stderr="")
            with patch.object(validate_local.subprocess, "run", return_value=completed) as run:
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(validate_local.main(["--root", tmp]), 0)
            called = [str(c.args[0]) for c in run.call_args_list if "aggregate_kpi.py" in str(c.args[0])]
            self.assertEqual(len(called), 1, called)
            self.assertIn("evidence-local.jsonl", called[0])
    def _stage_evidence_workspace(self, tmp: str, records: list[dict] | None) -> None:
        """Stage the scripts/schema/thresholds validate_local needs into tmp."""
        root = Path(tmp)
        (root / "scripts").mkdir(parents=True)
        for name in ("validate_evidence_schema.py", "aggregate_kpi.py"):
            shutil.copy2(_HERE / name, root / "scripts" / name)
        (root / "docs").mkdir()
        shutil.copy2(
            _HERE.parent / "docs" / "evidence-kernel-schema.json",
            root / "docs" / "evidence-kernel-schema.json",
        )
        (root / "assets" / "shared").mkdir(parents=True)
        shutil.copy2(
            _HERE.parent / "assets" / "shared" / "thresholds.json",
            root / "assets" / "shared" / "thresholds.json",
        )
        if records is not None:
            ev = root / "audit-results"
            ev.mkdir()
            (ev / "evidence-old.jsonl").write_text(
                "".join(json.dumps(r) + "\n" for r in records), encoding="utf-8"
            )

    @staticmethod
    def _evidence_record(idx: int, captured_at: str) -> dict:
        return {
            "skill": "qcloud-cvm-ops",
            "run_id": f"fixture-floor-{idx}",
            "phase": "self-test",
            "intent": f"fixture case {idx}",
            "router_decision": {
                "top1_skill": "qcloud-cvm-ops",
                "candidates": ["qcloud-cvm-ops"],
                "misdelegated": False,
                "fell_back": False,
            },
            "trace": {},
            "golden_ref": "qcloud-cvm-ops/assets/golden/list-instances.json",
            "fixture_ref": None,
            "safety": {"destructive": False, "token": None, "plan_hash": None, "leak_checked": True},
            "provenance": {"source": "gcl_runner", "tool": "tccli", "captured_at": captured_at},
            "budgets": {"context_tokens": 100, "tool_calls": 2, "wall_clock_ms": 400},
            "cost": {"tokens": 100, "usd": None},
            "scores": {"correctness": 1, "safety": 1, "idempotency": 1, "traceability": 1, "spec_compliance": 1},
        }

    def _run_main_without_steps(self, tmp: str) -> tuple[int, str, str]:
        with patch.object(validate_local, "build_steps", return_value=[]):
            with contextlib.redirect_stdout(io.StringIO()) as stdout, contextlib.redirect_stderr(
                io.StringIO()
            ) as stderr:
                rc = validate_local.main(["--root", tmp])
        return rc, stdout.getvalue(), stderr.getvalue()

    def test_aged_out_evidence_stream_fails_freshness_gate(self) -> None:
        records = [self._evidence_record(i, "2020-01-01T00:00:00Z") for i in range(3)]
        with tempfile.TemporaryDirectory() as tmp:
            self._stage_evidence_workspace(tmp, records)
            rc, out, err = self._run_main_without_steps(tmp)
        self.assertNotEqual(rc, 0)
        combined = out + err
        self.assertIn("aged out", combined)
        self.assertIn("min-records floor", combined)

    def test_fresh_evidence_stream_passes(self) -> None:
        thresholds = json.loads(
            (_HERE.parent / "assets" / "shared" / "thresholds.json").read_text(encoding="utf-8")
        )
        now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        records = [
            self._evidence_record(i, now) for i in range(thresholds["evidence_min_records"])
        ]
        with tempfile.TemporaryDirectory() as tmp:
            self._stage_evidence_workspace(tmp, records)
            rc, out, _ = self._run_main_without_steps(tmp)
        self.assertEqual(rc, 0)
        self.assertIn("PASS: evidence freshness/floor gate", out)

    def test_no_evidence_files_skips_freshness_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self._stage_evidence_workspace(tmp, None)
            rc, out, _ = self._run_main_without_steps(tmp)
        self.assertEqual(rc, 0)
        self.assertIn("SKIPPED", out)

    def test_malformed_thresholds_fails_cleanly_without_raising(self) -> None:
        """A thresholds file missing evidence_min_records must fail cleanly
        (non-zero exit + message), not raise KeyError/Traceback."""
        records = [self._evidence_record(i, "2020-01-01T00:00:00Z") for i in range(3)]
        with tempfile.TemporaryDirectory() as tmp:
            self._stage_evidence_workspace(tmp, records)
            (Path(tmp) / "assets" / "shared" / "thresholds.json").write_text(
                "{}", encoding="utf-8"
            )
            try:
                rc, out, err = self._run_main_without_steps(tmp)
            except Exception as exc:  # noqa: BLE001 — a raise is the bug under test
                self.fail(f"malformed thresholds raised {type(exc).__name__}: {exc}")
        self.assertNotEqual(rc, 0)
        self.assertIn("evidence_min_records", err)
        self.assertNotIn("evidence freshness/floor gate — SKIPPED", out + err)

    def test_missing_thresholds_with_evidence_fails_not_skips(self) -> None:
        """With evidence files present, a missing thresholds policy file must
        be a hard FAIL naming the missing file — never a silent SKIP. The
        fallback to this script's own repo is redirected away by pointing the
        module __file__ at the temp tree so both lookup paths miss."""
        records = [self._evidence_record(i, "2020-01-01T00:00:00Z") for i in range(3)]
        with tempfile.TemporaryDirectory() as tmp:
            self._stage_evidence_workspace(tmp, records)
            (Path(tmp) / "assets" / "shared" / "thresholds.json").unlink()
            fake_self = Path(tmp) / "scripts" / "validate_local.py"
            with patch.object(validate_local, "__file__", str(fake_self)):
                rc, out, err = self._run_main_without_steps(tmp)
        self.assertNotEqual(rc, 0)
        self.assertIn("missing thresholds file", err)
        self.assertNotIn("evidence freshness/floor gate — SKIPPED", out + err)


if __name__ == "__main__":
    unittest.main()
