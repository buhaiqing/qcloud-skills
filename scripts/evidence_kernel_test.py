"""Tests for Evidence Kernel schema validation."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = Path(__file__).resolve().parent / "validate_evidence_schema.py"

VALID = {
    "skill": "qcloud-cvm-ops", "run_id": "r1", "phase": "self-test",
    "intent": "list instances",
    "router_decision": {"top1_skill": "qcloud-cvm-ops", "candidates": ["qcloud-cvm-ops"],
                         "misdelegated": False, "fell_back": False},
    "trace": {}, "golden_ref": "assets/golden/list.json", "fixture_ref": None,
    "safety": {"destructive": False, "token": None, "plan_hash": None, "leak_checked": True},
    "provenance": {"source": "sandbox_e2e", "tool": "tccli", "captured_at": "2026-07-28T00:00:00Z"},
    "budgets": {"context_tokens": 100, "tool_calls": 2, "wall_clock_ms": 500},
    "cost": {"tokens": 100, "usd": None},
    "scores": {"correctness": 1, "safety": 1, "idempotency": 1, "traceability": 1, "spec_compliance": 1}
}


def _dump(obj):
    p = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
    json.dump(obj, p)
    p.close()
    return p.name


class EvidenceSchemaTests(unittest.TestCase):
    def test_valid_record_passes(self):
        r = subprocess.run([sys.executable, str(VALIDATOR), _dump(VALID)],
                           capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_optional_task_cost_fields_validate(self):
        # K2: the task-cost 4-tuple fields are OPTIONAL, so a record carrying
        # them must validate AND the old record (without them) must keep
        # validating — the schema change is backward compatible.
        rec = dict(VALID)
        rec["cost"] = {
            "tokens": 100,
            "usd": None,
            "requests": 3,
            "wall_clock_ms": 500,
            "human_interventions": 1,
        }
        r = subprocess.run([sys.executable, str(VALIDATOR), _dump(rec)],
                           capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r_old = subprocess.run([sys.executable, str(VALIDATOR), _dump(VALID)],
                               capture_output=True, text=True, check=False)
        self.assertEqual(r_old.returncode, 0, r_old.stdout + r_old.stderr)

    def test_nullable_tokens_still_reject_wrong_type(self):
        # "null" in the schema type list must mean null, not "any value".
        bad = dict(VALID)
        bad["cost"] = {"tokens": "abc", "usd": None}
        r = subprocess.run([sys.executable, str(VALIDATOR), _dump(bad)],
                           capture_output=True, text=True, check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("cost.tokens", r.stdout)

    def test_missing_provenance_fails(self):
        bad = dict(VALID)
        bad.pop("provenance")
        r = subprocess.run([sys.executable, str(VALIDATOR), _dump(bad)],
                           capture_output=True, text=True, check=False)
        self.assertNotEqual(r.returncode, 0)

    def test_kpi2_destructive_requires_token(self):
        bad = dict(VALID)
        bad["safety"] = {"destructive": True, "token": None,
                         "plan_hash": None, "leak_checked": True}
        r = subprocess.run([sys.executable, str(VALIDATOR), _dump(bad)],
                           capture_output=True, text=True, check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("KPI#2", r.stdout)

    def test_kpi1_leak_checked_required(self):
        bad = dict(VALID)
        bad["safety"] = {"destructive": False, "token": None,
                         "plan_hash": None, "leak_checked": False}
        r = subprocess.run([sys.executable, str(VALIDATOR), _dump(bad)],
                           capture_output=True, text=True, check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("KPI#1", r.stdout)


class EvidenceKernelPostRecordTests(unittest.TestCase):
    def _load_kernel(self):
        scripts_dir = str(ROOT / "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import evidence_kernel

        return evidence_kernel

    def test_post_record_appends_and_chains_prev_hash(self):
        import hashlib
        from unittest import mock

        ek = self._load_kernel()
        with tempfile.TemporaryDirectory() as td:
            audit = Path(td)
            with mock.patch.object(ek, "AUDIT", audit):
                out = ek.post_record({"run_id": "r-chain", "n": 1})
                out2 = ek.post_record({"run_id": "r-chain", "n": 2})
            self.assertEqual(out, out2)
            lines = out.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            first = json.loads(lines[0])
            second = json.loads(lines[1])
            self.assertNotIn("prev_hash", first)
            expected = hashlib.sha256(lines[0].encode("utf-8")).hexdigest()[:16]
            self.assertEqual(second["prev_hash"], expected)

    def test_post_record_malformed_tail_does_not_crash(self):
        from unittest import mock

        ek = self._load_kernel()
        with tempfile.TemporaryDirectory() as td:
            audit = Path(td)
            audit.mkdir(parents=True, exist_ok=True)
            out = audit / "evidence-r-bad.jsonl"
            out.write_bytes(b"\xff\xfe not-json\n")
            with mock.patch.object(ek, "AUDIT", audit):
                result = ek.post_record({"run_id": "r-bad", "n": 1})
            self.assertEqual(result, out)
            lines = out.read_text(encoding="utf-8", errors="replace").splitlines()
            # Malformed/non-UTF8 tail must not crash post_record; record is appended.
            self.assertEqual(len(lines), 2)
            appended = json.loads(lines[-1])
            self.assertEqual(appended["n"], 1)
            # Tail is decoded with errors="replace", so the hash is computed from
            # the replacement text (deterministic, non-crashing behavior).
            self.assertIn("prev_hash", appended)
            self.assertEqual(len(appended["prev_hash"]), 16)

    def test_rotation_is_bounded_and_keeps_new_record(self):
        from unittest import mock

        ek = self._load_kernel()
        with tempfile.TemporaryDirectory() as td:
            audit = Path(td)
            with (
                mock.patch.object(ek, "AUDIT", audit),
                mock.patch.object(ek, "EVIDENCE_MAX_BYTES", 200),
                mock.patch.object(ek, "EVIDENCE_KEEP_GENERATIONS", 2),
            ):
                # Each record is > 50 bytes; this forces multiple rotations.
                for i in range(20):
                    out = ek.post_record({"run_id": "r-rot", "i": i})
                base = audit / "evidence-r-rot.jsonl"
                self.assertEqual(out, base)
                self.assertTrue(base.exists())
                self.assertTrue((audit / "evidence-r-rot.jsonl.1").exists())
                self.assertTrue((audit / "evidence-r-rot.jsonl.2").exists())
                self.assertFalse((audit / "evidence-r-rot.jsonl.3").exists())

                # Bounded: no generations beyond retention.
                generations = sorted(audit.glob("evidence-r-rot.jsonl.*"))
                self.assertEqual([p.name for p in generations], [
                    "evidence-r-rot.jsonl.1",
                    "evidence-r-rot.jsonl.2",
                ])

                # The just-written record is present in the fresh base file.
                base_lines = base.read_text(encoding="utf-8").splitlines()
                first_in_base = json.loads(base_lines[0])
                last = json.loads(base_lines[-1])
                self.assertEqual(last["i"], 19)
                # Rotation starts a fresh lineage chain for the new base file.
                self.assertNotIn("prev_hash", first_in_base)

    def test_rotation_failure_is_non_fatal(self):
        from unittest import mock

        ek = self._load_kernel()
        with tempfile.TemporaryDirectory() as td:
            audit = Path(td)
            with (
                mock.patch.object(ek, "AUDIT", audit),
                mock.patch.object(ek, "EVIDENCE_MAX_BYTES", 10),
                mock.patch.object(ek, "EVIDENCE_KEEP_GENERATIONS", 2),
                mock.patch.object(ek, "_rotate_evidence", side_effect=OSError("boom")),
            ):
                # Should not raise despite rotation failure.
                out = ek.post_record({"run_id": "r-fail", "n": 1})
            self.assertTrue(out.exists())
            rec = json.loads(out.read_text(encoding="utf-8").strip())
            self.assertEqual(rec["n"], 1)


if __name__ == "__main__":
    unittest.main()
