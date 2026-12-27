#!/usr/bin/env python3
"""Tests for scripts/aggregate_kpi.py KPI targets."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "aggregate_kpi.py"
sys.path.insert(0, str(ROOT / "scripts"))

import aggregate_kpi


class AggregateKpiTest(unittest.TestCase):
    def test_kpi_targets_enforced(self) -> None:
        rec = {
            "skill": "s",
            "run_id": "r",
            "phase": "self-test",
            "intent": "i",
            "router_decision": {
                "top1_skill": "s",
                "candidates": ["s"],
                "misdelegated": False,
                "fell_back": False,
            },
            "trace": {},
            "golden_ref": "g",
            "fixture_ref": None,
            "safety": {"destructive": False, "token": None, "plan_hash": None, "leak_checked": True},
            "provenance": {"source": "sandbox_e2e", "tool": "tccli", "captured_at": "2026-07-28T00:00:00Z"},
            "budgets": {"context_tokens": 1, "tool_calls": 1, "wall_clock_ms": 1},
            "cost": {"tokens": 1, "usd": None},
            "scores": {
                "correctness": 1,
                "safety": 1,
                "idempotency": 1,
                "traceability": 1,
                "spec_compliance": 1,
            },
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(rec, f)
            tmp = f.name
        try:
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), tmp],
                capture_output=True,
                text=True,
            check=False)
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            out = json.loads(proc.stdout)
            self.assertEqual(out["kpi"]["leak"], 0)
            self.assertEqual(out["kpi"]["provenance"], 1.0)
        finally:
            Path(tmp).unlink(missing_ok=True)

    def test_leak_checked_false_fails(self) -> None:
        # KPI #1: a record that skipped secret-leak checking must drive leak>0
        # and exit 1 (L4/L6 — gate proven to fire on the leak dimension).
        rec = {
            "skill": "s", "run_id": "r", "phase": "production", "intent": "i",
            "router_decision": {"top1_skill": "s", "candidates": ["s"], "misdelegated": False, "fell_back": False},
            "trace": {}, "golden_ref": None, "fixture_ref": None,
            "safety": {"destructive": False, "token": None, "token_bound": False, "plan_hash": None, "leak_checked": False},
            "provenance": {"source": "gcl_runner", "tool": "tccli", "captured_at": "2026-07-28T00:00:00Z"},
            "budgets": {"context_tokens": 1, "tool_calls": 1, "wall_clock_ms": 1},
            "cost": {"tokens": 1, "usd": None},
            "scores": {"correctness": 1, "safety": 1, "idempotency": 1, "traceability": 1, "spec_compliance": 1},
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(rec, f)
            tmp = f.name
        try:
            proc = subprocess.run([sys.executable, str(SCRIPT), tmp], capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 1, msg=proc.stdout + proc.stderr)
            out = json.loads(proc.stdout)
            self.assertGreater(out["kpi"]["leak"], 0)
        finally:
            Path(tmp).unlink(missing_ok=True)

    def test_destructive_without_token_bound_fails(self) -> None:
        # Non-vacuous KPI #2: a destructive op whose token was NOT bound must
        # drive destructive_coverage < 1.0 and exit 1 (L4/L8 — gate proven to fire).
        rec = {
            "skill": "s", "run_id": "r", "phase": "production", "intent": "i",
            "router_decision": {"top1_skill": "s", "candidates": ["s"], "misdelegated": False, "fell_back": False},
            "trace": {}, "golden_ref": None, "fixture_ref": None,
            "safety": {"destructive": True, "token": None, "token_bound": False, "plan_hash": None, "leak_checked": True},
            "provenance": {"source": "gcl_runner", "tool": "tccli", "captured_at": "2026-07-28T00:00:00Z"},
            "budgets": {"context_tokens": 1, "tool_calls": 1, "wall_clock_ms": 1},
            "cost": {"tokens": 1, "usd": None},
            "scores": {"correctness": 1, "safety": 1, "idempotency": 1, "traceability": 1, "spec_compliance": 1},
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(rec, f)
            tmp = f.name
        try:
            proc = subprocess.run([sys.executable, str(SCRIPT), tmp], capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 1, msg=proc.stdout + proc.stderr)
            out = json.loads(proc.stdout)
            self.assertLess(out["kpi"]["destructive_coverage"], 1.0)
        finally:
            Path(tmp).unlink(missing_ok=True)

    def test_unknown_provenance_source_fails(self) -> None:
        # Non-vacuous provenance KPI: a bare/unknown provenance source must NOT pass.
        rec = {
            "skill": "s", "run_id": "r", "phase": "production", "intent": "i",
            "router_decision": {"top1_skill": "s", "candidates": ["s"], "misdelegated": False, "fell_back": False},
            "trace": {}, "golden_ref": None, "fixture_ref": None,
            "safety": {"destructive": False, "token": None, "token_bound": False, "plan_hash": None, "leak_checked": True},
            "provenance": {"source": "unknown-origin", "tool": "tccli", "captured_at": "2026-07-28T00:00:00Z"},
            "budgets": {"context_tokens": 1, "tool_calls": 1, "wall_clock_ms": 1},
            "cost": {"tokens": 1, "usd": None},
            "scores": {"correctness": 1, "safety": 1, "idempotency": 1, "traceability": 1, "spec_compliance": 1},
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(rec, f)
            tmp = f.name
        try:
            proc = subprocess.run([sys.executable, str(SCRIPT), tmp], capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 1, msg=proc.stdout + proc.stderr)
            out = json.loads(proc.stdout)
            self.assertLess(out["kpi"]["provenance"], 1.0)
        finally:
            Path(tmp).unlink(missing_ok=True)

    def test_task_cost_reported(self) -> None:
        # K2: aggregate() must expose the task-cost 4-tuple. Fields absent from
        # the records stay null (never fabricated as 0); real values are summed.
        old = {
            "skill": "s", "run_id": "r", "phase": "production", "intent": "i",
            "router_decision": {"top1_skill": "s", "candidates": ["s"],
                                "misdelegated": False, "fell_back": False},
            "trace": {}, "golden_ref": None, "fixture_ref": None,
            "safety": {"destructive": False, "token": None, "token_bound": False,
                       "plan_hash": None, "leak_checked": True},
            "provenance": {"source": "gcl_runner", "tool": "tccli",
                           "captured_at": "2026-07-28T00:00:00Z"},
            "budgets": {"context_tokens": 1, "tool_calls": 1, "wall_clock_ms": 1},
            "cost": {"tokens": 10, "usd": None},
            "scores": {"correctness": 1, "safety": 1, "idempotency": 1,
                       "traceability": 1, "spec_compliance": 1},
        }
        cost = aggregate_kpi.aggregate([old])["task_cost"]
        self.assertIsNone(cost["requests"])
        self.assertIsNone(cost["wall_clock_ms"])
        self.assertIsNone(cost["human_interventions"])
        self.assertEqual(cost["records"], 1)
        self.assertEqual(cost["requests_records"], 0)

        new = dict(old)
        new["cost"] = {"tokens": 5, "usd": None, "requests": 2,
                       "wall_clock_ms": 300, "human_interventions": 1}
        other = dict(new)
        other["cost"] = {"tokens": 7, "usd": None, "requests": 3,
                         "wall_clock_ms": 100, "human_interventions": 0}
        cost = aggregate_kpi.aggregate([new, other])["task_cost"]
        self.assertEqual(cost["tokens"], 12)
        self.assertEqual(cost["requests"], 5)
        self.assertEqual(cost["wall_clock_ms"], 400)
        self.assertEqual(cost["human_interventions"], 1)
        # Same nearest-rank index the existing kpi.p95_ms uses.
        self.assertEqual(cost["wall_clock_ms_p95"], 100)



class AggregateKpiJsonlTest(unittest.TestCase):
    def test_load_jsonl_records(self) -> None:
        """Evidence streams are JSONL (.jsonl) — loader must accept them."""
        import json
        import os
        import tempfile
        rec = {
            "skill": "s", "run_id": "r", "phase": "production", "intent": "i",
            "safety": {"leak_checked": True, "destructive": False},
            "provenance": {"source": "gcl_runner"},
            "budgets": {"wall_clock_ms": 100},
            "cost": {"requests": 1, "wall_clock_ms": 100, "human_interventions": 0},
        }
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "evidence-local.jsonl")
            with open(p, "w", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")
                f.write(json.dumps(rec) + "\n")
            out = aggregate_kpi._load_records([p])
        self.assertEqual(len(out), 2)
        report = aggregate_kpi.aggregate(out)
        self.assertEqual(report["kpi"]["leak"], 0)
        self.assertEqual(report["records"], 2)

    def test_empty_jsonl_fails_closed(self) -> None:
        import os
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "evidence-empty.jsonl")
            Path(p).write_text("", encoding="utf-8")
            proc = subprocess.run([sys.executable, str(SCRIPT), p], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("no evidence records", proc.stderr)

    def test_malformed_jsonl_line_names_file_and_line(self) -> None:
        import json
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "evidence-bad.jsonl")
            with open(p, "w", encoding="utf-8") as f:
                f.write(json.dumps({"safety": {"leak_checked": True}}) + "\n")
                f.write("{bad json}\n")
            with self.assertRaises(ValueError) as ctx:
                aggregate_kpi._load_records([p])
        self.assertIn(f"{p}:2:", str(ctx.exception))
        self.assertIn("cannot parse JSONL", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
