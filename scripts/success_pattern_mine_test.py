#!/usr/bin/env python3
"""Unit tests for success_pattern_mine.py.

Covers:
  T1: substitution merge — same key from pending updates hot count++/last_hit/avg_iter
  T2: warm revive       — key in warm within 30 days → moved back to hot
  T3: silence hot       — hot over limit → oldest last_hit demoted to warm
  T4: silence warm     — warm over limit → oldest last_hit archived to cold
  T5: cold hard cap    — cold over limit → lowest count pruned
  V1: self_verify detects duplicate keys across layers
  V2: self_verify detects capacity breach
  V3: self_verify detects key in two layers simultaneously
  V4: self_verify detects missing required fields
  V5: self_verify detects invalid last_hit format
"""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[0]))
from success_pattern_mine import (
    COLD_LIMIT,
    HOT_LIMIT,
    WARM_LIMIT,
    SuccessEntry,
    load_pending,
    make_key,
    merge_batch,
    self_verify,
    write_pending_with_lock,
)

# Shared sig that matches from_pending("tccli cvm RunInstances")[:80]
_PENDING_CMD = "tccli cvm RunInstances"
_PENDING_SIG = _PENDING_CMD  # [:80] of itself
_PENDING_OP = "RunInstances"

# Use today's date for recency_decay = 1.0 in most tests
_TODAY = date.today().strftime("%Y-%m-%d")


def e(skill="cvm", op=None, sig=None, cmd=None,
       iter_=1, count=1, first=None, last=None):
    op = op or _PENDING_OP
    sig = sig or _PENDING_SIG
    cmd = cmd or _PENDING_CMD
    return SuccessEntry(
        skill=skill, operation=op, command_signature=sig,
        full_command=cmd, iter=iter_, count=count,
        first_hit=first or _TODAY, last_hit=last or _TODAY,
        scores={}, avg_iter=float(iter_),
    )


class TestSubstitutionMerge(unittest.TestCase):

    def test_same_key_count_increment(self):
        """Pending with same key increments count and updates last_hit."""
        pending = [{
            "skill": "cvm", "operation": _PENDING_OP,
            "command": _PENDING_CMD,
            "iter": 1, "scores": {}, "timestamp": f"{_TODAY}T00:00:00",
        }]
        hot = {make_key(e(count=5, last=_TODAY)): e(count=5, last=_TODAY)}
        warm, cold = {}, {}
        h, _, _ = merge_batch(pending, hot, warm, cold)
        key = make_key(e())
        self.assertEqual(h[key].count, 6)
        self.assertEqual(h[key].last_hit, _TODAY)

    def test_avg_iter_weighted_update(self):
        """avg_iter is updated as weighted average."""
        pending = [{
            "skill": "cvm", "operation": _PENDING_OP,
            "command": _PENDING_CMD,
            "iter": 3, "scores": {}, "timestamp": f"{_TODAY}T00:00:00",
        }]
        hot = {make_key(e()): e(iter_=1, count=1, last=_TODAY)}
        warm, cold = {}, {}
        h, _, _ = merge_batch(pending, hot, warm, cold)
        key = make_key(e())
        # avg = (1*1 + 3*1) / 2 = 2.0
        self.assertAlmostEqual(h[key].avg_iter, 2.0)

    def test_new_key_appended_to_hot(self):
        """Pending with new key is appended to hot."""
        pending = [{
            "skill": "cvm", "operation": "StopInstances",
            "command": "tccli cvm StopInstances",
            "iter": 1, "scores": {}, "timestamp": f"{_TODAY}T00:00:00",
        }]
        hot, warm, cold = {}, {}, {}
        h, _, _ = merge_batch(pending, hot, warm, cold)
        self.assertEqual(len(h), 1)
        self.assertEqual(h[next(iter(h.keys()))].operation, "StopInstances")


class TestWarmRevive(unittest.TestCase):

    def test_revive_within_30_days(self):
        """Key in warm revived to hot when pending arrives within 30 days."""
        pending = [{
            "skill": "cvm", "operation": _PENDING_OP,
            "command": _PENDING_CMD,
            "iter": 1, "scores": {}, "timestamp": f"{_TODAY}T00:00:00",
        }]
        key = make_key(e())
        hot = {}
        warm = {key: e(count=3, last=_TODAY)}  # warm entry from today
        cold = {}
        h, w, _ = merge_batch(pending, hot, warm, cold)
        self.assertIn(key, h)
        self.assertNotIn(key, w)
        self.assertEqual(h[key].count, 4)

    def test_no_revive_beyond_30_days(self):
        """Key in warm NOT revived when gap > 30 days (new entry created in hot)."""
        pending = [{
            "skill": "cvm", "operation": _PENDING_OP,
            "command": _PENDING_CMD,
            "iter": 1, "scores": {}, "timestamp": f"{_TODAY}T00:00:00",
        }]
        hot = {}
        # Warm entry 45 days ago → beyond 30-day revive window
        old_date = (date.today().replace(day=1) -
                    __import__('datetime').timedelta(days=45)).strftime("%Y-%m-%d")
        warm = {make_key(e()): e(count=3, last=old_date)}
        cold = {}
        h, w, _ = merge_batch(pending, hot, warm, cold)
        # Stale warm entry is dropped (same key must not exist in two layers)
        self.assertNotIn(make_key(e()), w)
        # New entry in hot with count=1
        self.assertEqual(len(h), 1)
        self.assertEqual(h[make_key(e())].count, 1)


class TestSilenceEviction(unittest.TestCase):

    def test_hot_over_limit_evicts_oldest(self):
        """Hot over HOT_LIMIT: oldest last_hit entries demoted to warm."""
        hot = {}
        for i in range(HOT_LIMIT + 2):
            key = f"(cvm, Run, cmd{i:03d})"
            # Create entries with clearly ordered dates
            month = 6 if i < HOT_LIMIT else 5
            day = 1 + i
            last = f"2025-{month:02d}-{day:02d}"
            hot[key] = e(skill="cvm", op="Run", sig=f"cmd{i:03d}",
                          count=1, last=last)
        pending, warm, cold = [], {}, {}
        h, w, _ = merge_batch(pending, hot, warm, cold)
        self.assertEqual(len(h), HOT_LIMIT)
        self.assertEqual(len(w), 2)

    def test_warm_over_limit_evicts_oldest(self):
        """Warm over WARM_LIMIT: oldest last_hit entries archived to cold."""
        warm = {}
        for i in range(WARM_LIMIT + 2):
            key = f"(cvm, Run, cmd{i:03d})"
            month = 6 if i < WARM_LIMIT else 5
            day = 1 + i
            last = f"2025-{month:02d}-{day:02d}"
            warm[key] = e(skill="cvm", op="Run", sig=f"cmd{i:03d}",
                           count=1, last=last)
        pending, hot, cold = [], {}, {}
        _, w, c = merge_batch(pending, hot, warm, cold)
        self.assertEqual(len(w), WARM_LIMIT)
        self.assertEqual(len(c), 2)


class TestColdHardCap(unittest.TestCase):

    def test_cold_prunes_lowest_count(self):
        """Cold over COLD_LIMIT: lowest count entries are pruned."""
        cold = {}
        for i in range(COLD_LIMIT + 5):
            key = f"(cvm, Run, cmd{i:03d})"
            cold[key] = e(skill="cvm", op="Run", sig=f"cmd{i:03d}",
                           count=100 - i)  # cmd000: count=100, cmdXXX: count=lowest
        pending, hot, warm = [], {}, {}
        _, _, c = merge_batch(pending, hot, warm, cold)
        self.assertEqual(len(c), COLD_LIMIT)
        # Highest count entries (cmd000..cmdXXX sorted desc) should remain
        self.assertEqual(c["(cvm, Run, cmd000)"].count, 100)


class TestSelfVerify(unittest.TestCase):

    def test_v1_duplicate_keys(self):
        hot = {make_key(e()): e()}
        warm = {make_key(e()): e()}  # duplicate
        errors = self_verify(hot, warm, {})
        self.assertTrue(any("V1" in e for e in errors))

    def test_v2_hot_exceeds_limit(self):
        hot = {f"key{i}": e() for i in range(HOT_LIMIT + 1)}
        errors = self_verify(hot, {}, {})
        self.assertTrue(any("V2" in e for e in errors))

    def test_v3_key_in_two_layers(self):
        entry = e()
        hot = {make_key(entry): entry}
        warm = {make_key(entry): entry}
        errors = self_verify(hot, warm, {})
        self.assertTrue(any("V3" in e for e in errors))

    def test_v4_missing_required_field(self):
        hot = {make_key(e()): e()}
        hot[make_key(e())].count = None
        errors = self_verify(hot, {}, {})
        self.assertTrue(any("V4" in e for e in errors))

    def test_v5_invalid_last_hit_format(self):
        hot = {make_key(e()): e()}
        hot[make_key(e())].last_hit = "not-a-date"
        errors = self_verify(hot, {}, {})
        self.assertTrue(any("V5" in e for e in errors))

    def test_pass_legitimate_layers(self):
        hot = {make_key(e(skill="cvm")): e(skill="cvm")}
        warm = {make_key(e(skill="redis")): e(skill="redis")}
        cold = {make_key(e(skill="cdb")): e(skill="cdb")}
        errors = self_verify(hot, warm, cold)
        self.assertEqual(errors, [])


class TestMakeKey(unittest.TestCase):

    def test_key_is_skill_op_sig(self):
        entry = e(skill="cvm", op="Run", sig="tccli cvm Run")
        self.assertEqual(make_key(entry), ("cvm", "Run", "tccli cvm Run"))


class TestSourceIdempotence(unittest.TestCase):

    def test_same_source_replay_is_idempotent(self):
        """Replaying identical pending entries (same run_id) is idempotent."""
        pending = [{
            "skill": "cvm", "operation": _PENDING_OP,
            "command": _PENDING_CMD,
            "iter": 1, "scores": {}, "timestamp": f"{_TODAY}T00:00:00",
            "run_id": "run-1",
        }]
        hot, warm, cold = {}, {}, {}
        h, w, c = merge_batch(pending, hot, warm, cold)
        h, w, c = merge_batch(pending, h, w, c)
        key = make_key(e())
        self.assertEqual(h[key].count, 1)
        self.assertEqual(sorted(h[key].sources), ["run-1"])
        self.assertAlmostEqual(h[key].avg_iter, 1.0)

    def test_two_distinct_sources_increment_count(self):
        """Two distinct run_ids for same key => count 2 with both sources."""
        p1 = [{
            "skill": "cvm", "operation": _PENDING_OP,
            "command": _PENDING_CMD,
            "iter": 1, "scores": {}, "timestamp": f"{_TODAY}T00:00:00",
            "run_id": "run-1",
        }]
        p2 = [{
            "skill": "cvm", "operation": _PENDING_OP,
            "command": _PENDING_CMD,
            "iter": 3, "scores": {}, "timestamp": f"{_TODAY}T00:00:00",
            "run_id": "run-2",
        }]
        hot, warm, cold = {}, {}, {}
        h, w, c = merge_batch(p1, hot, warm, cold)
        h, w, c = merge_batch(p2, h, w, c)
        key = make_key(e())
        self.assertEqual(h[key].count, 2)
        self.assertEqual(sorted(h[key].sources), ["run-1", "run-2"])
        self.assertAlmostEqual(h[key].avg_iter, 2.0)

    def test_same_source_suffix_iter_is_idempotent(self):
        """run_id with #iter-N suffix is treated as same source."""
        p1 = [{"skill": "cvm", "operation": _PENDING_OP, "command": _PENDING_CMD,
               "iter": 1, "scores": {}, "timestamp": f"{_TODAY}T00:00:00", "run_id": "run-1#iter-1"}]
        p2 = [{"skill": "cvm", "operation": _PENDING_OP, "command": _PENDING_CMD,
               "iter": 9, "scores": {}, "timestamp": f"{_TODAY}T00:00:00", "run_id": "run-1#iter-2"}]
        h, w, c = merge_batch(p1, {}, {}, {})
        h, w, c = merge_batch(p2, h, w, c)
        key = make_key(e())
        self.assertEqual(h[key].count, 1)
        self.assertEqual(sorted(h[key].sources), ["run-1"])
        self.assertAlmostEqual(h[key].avg_iter, 1.0)

    def test_replay_after_save_load_is_idempotent(self):
        """Sources survive round-trip so replayed batch does not inflate count."""
        import tempfile
        from success_pattern_mine import load_layer, save_layer

        pending = [{"skill": "cvm", "operation": _PENDING_OP, "command": _PENDING_CMD,
                    "iter": 2, "scores": {"C": 1.0}, "timestamp": f"{_TODAY}T00:00:00",
                    "run_id": "run-1"}]
        h, w, c = merge_batch(pending, {}, {}, {})
        with tempfile.TemporaryDirectory() as tmpdir:
            p = Path(tmpdir) / "hot.md"
            save_layer(p, h, "Hot (Test)")
            loaded = load_layer(p)
            h2, _, _ = merge_batch(pending, loaded, {}, {})
        key = make_key(e())
        self.assertEqual(h2[key].count, 1)
        self.assertEqual(sorted(h2[key].sources), ["run-1"])
        self.assertAlmostEqual(h2[key].avg_iter, 2.0)

    def test_legacy_row_without_sources_column_preserves_count_on_sourced_pending(self):
        """Legacy table row (no Sources column) keeps count when a sourced pending arrives."""
        legacy = e(count=3, iter_=1)
        legacy.sources = set()
        legacy._sources_recorded = False
        hot = {make_key(legacy): legacy}
        pending = [{"skill": "cvm", "operation": _PENDING_OP, "command": _PENDING_CMD,
                    "iter": 2, "scores": {}, "timestamp": f"{_TODAY}T00:00:00", "run_id": "run-new"}]
        h, _, _ = merge_batch(pending, hot, {}, {})
        key = make_key(e())
        self.assertEqual(h[key].count, 4)
        self.assertEqual(sorted(h[key].sources), ["run-new"])
        self.assertAlmostEqual(h[key].avg_iter, 1.25)

    def test_legacy_no_source_pending_keeps_increment(self):
        """No-source pending against legacy row keeps per-observation increment."""
        legacy = e(count=2, iter_=1)
        legacy.sources = set()
        legacy._sources_recorded = False
        hot = {make_key(legacy): legacy}
        pending = [{"skill": "cvm", "operation": _PENDING_OP, "command": _PENDING_CMD,
                    "iter": 3, "scores": {}, "timestamp": f"{_TODAY}T00:00:00"}]
        h, _, _ = merge_batch(pending, hot, {}, {})
        key = make_key(e())
        self.assertEqual(h[key].count, 3)
        self.assertEqual(sorted(h[key].sources), [])
        self.assertAlmostEqual(h[key].avg_iter, (1.0 * 2 + 3.0) / 3)

    def test_warm_revive_same_source_is_idempotent(self):
        """Reviving warm entry with same source does not double-count."""
        warm_entry = e(count=1, last=_TODAY)
        warm_entry.sources = {"run-1"}
        warm_entry._sources_recorded = True
        warm = {make_key(warm_entry): warm_entry}
        pending = [{"skill": "cvm", "operation": _PENDING_OP, "command": _PENDING_CMD,
                    "iter": 1, "scores": {}, "timestamp": f"{_TODAY}T00:00:00", "run_id": "run-1"}]
        h, w, _ = merge_batch(pending, {}, warm, {})
        key = make_key(e())
        self.assertIn(key, h)
        self.assertEqual(h[key].count, 1)
        self.assertEqual(sorted(h[key].sources), ["run-1"])

    def test_stale_warm_reobservation_does_not_duplicate_across_layers(self):
        """Stale warm entry is dropped before creating the fresh hot entry."""
        old_date = "2020-01-01"
        warm_entry = e(count=3, last=old_date)
        warm = {make_key(warm_entry): warm_entry}
        pending = [{
            "skill": "cvm", "operation": _PENDING_OP, "command": _PENDING_CMD,
            "iter": 1, "scores": {}, "timestamp": f"{_TODAY}T00:00:00", "run_id": "run-new",
        }]
        h, w, c = merge_batch(pending, {}, warm, {})
        key = make_key(e())
        self.assertIn(key, h)
        self.assertNotIn(key, w)
        self.assertNotIn(key, c)
        self.assertEqual(self_verify(h, w, c), [])

    def test_cold_hit_reconciles_and_revives_when_recent(self):
        """Cold key is reconciled in place; recent last_hit revives to hot cleanly."""
        key = make_key(e())
        cold_entry = e(count=5, last=_TODAY)
        cold_entry.sources = {"old"}
        cold_entry._sources_recorded = True
        pending = [{
            "skill": "cvm", "operation": _PENDING_OP, "command": _PENDING_CMD,
            "iter": 1, "scores": {}, "timestamp": f"{_TODAY}T00:00:00", "run_id": "run-new",
        }]
        h, w, c = merge_batch(pending, {}, {}, {key: cold_entry})
        self.assertIn(key, h)
        self.assertNotIn(key, c)
        self.assertEqual(h[key].count, 6)
        self.assertEqual(sorted(h[key].sources), ["old", "run-new"])
        self.assertEqual(self_verify(h, w, c), [])

    def test_cold_hit_old_reconciles_in_place_without_duplicate(self):
        key = make_key(e())
        cold_entry = e(count=5, last="2020-01-01")
        cold_entry.sources = {"old"}
        cold_entry._sources_recorded = True
        pending = [{
            "skill": "cvm", "operation": _PENDING_OP, "command": _PENDING_CMD,
            "iter": 1, "scores": {}, "timestamp": f"{_TODAY}T00:00:00", "run_id": "run-new",
        }]
        h, w, c = merge_batch(pending, {}, {}, {key: cold_entry})
        self.assertNotIn(key, h)
        self.assertIn(key, c)
        self.assertEqual(c[key].count, 6)
        self.assertEqual(sorted(c[key].sources), ["old", "run-new"])
        self.assertEqual(self_verify(h, w, c), [])

    def test_old_format_table_round_trip_preserves_count(self):
        """Old hot table without Sources column parses as legacy and keeps count."""
        import tempfile
        from success_pattern_mine import load_layer, save_layer

        old = (
            "# Success Patterns — Hot\n"
            "| Skill | Operation | CommandSignature | FullCommand | Iter | Count | FirstHit | LastHit | Scores | AvgIter |\n"
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
            "| `cvm` | `RunInstances` | `tccli cvm RunInstances` | `tccli cvm RunInstances` | 1 | 3 | 2026-01-01 | 2026-01-01 | {} | 1.0 |\n"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            p = Path(tmpdir) / "hot.md"
            p.write_text(old, encoding="utf-8")
            loaded = load_layer(p)
            pending = [{"skill": "cvm", "operation": "RunInstances", "command": "tccli cvm RunInstances",
                        "iter": 2, "scores": {}, "timestamp": f"{_TODAY}T00:00:00", "run_id": "run-new"}]
            h2, _, _ = merge_batch(pending, loaded, {}, {})
            key = ("cvm", "RunInstances", "tccli cvm RunInstances")
            self.assertEqual(h2[key].count, 4)
            self.assertEqual(sorted(h2[key].sources), ["run-new"])
            save_layer(p, h2, "Hot")
            text = p.read_text(encoding="utf-8")
            self.assertIn("Sources", text)
            self.assertIn("run-new", text)


class TestFullScanProvenance(unittest.TestCase):

    def _trace(self, trace_id="trace-abc"):
        return {
            "trace_id": trace_id,
            "skill": "cvm",
            "iterations": [{"generator": {"command": _PENDING_CMD}}],
            "final": {"status": "PASS", "iter": 1},
        }

    def test_full_scan_pending_is_idempotent_on_replay(self):
        """Pending built by full_scan carries provenance so replay does not inflate count."""
        import json
        import tempfile
        import success_pattern_mine as spm

        captured = []
        real_merge = spm.merge_batch

        def spy_merge(pending, hot, warm, cold):
            captured.extend(pending)
            return real_merge(pending, hot, warm, cold)

        with tempfile.TemporaryDirectory() as tmpdir:
            audit_dir = Path(tmpdir) / "audit-results"
            audit_dir.mkdir()
            (audit_dir / "gcl-trace-20260101T000000.json").write_text(
                json.dumps(self._trace()), encoding="utf-8"
            )
            old_root = spm.ROOT
            spm.ROOT = Path(tmpdir)
            spm.merge_batch = spy_merge
            try:
                spm.full_scan()
            finally:
                spm.ROOT = old_root
                spm.merge_batch = real_merge

        self.assertEqual(len(captured), 1)
        # Replaying the very same pending entries into existing layers must not inflate count.
        h, w, c = real_merge(captured, {}, {}, {})
        h, w, c = real_merge(captured, h, w, c)
        key = make_key(e())
        self.assertEqual(h[key].count, 1)
        self.assertEqual(sorted(h[key].sources), ["trace-abc"])

    def test_full_scan_falls_back_to_filename_stem(self):
        """Empty trace_id falls back to the trace filename stem as source."""
        import json
        import tempfile
        import success_pattern_mine as spm

        with tempfile.TemporaryDirectory() as tmpdir:
            audit_dir = Path(tmpdir) / "audit-results"
            audit_dir.mkdir()
            (audit_dir / "gcl-trace-20260102T000000.json").write_text(
                json.dumps(self._trace(trace_id="")), encoding="utf-8"
            )
            old_root = spm.ROOT
            spm.ROOT = Path(tmpdir)
            try:
                h, _, _ = spm.full_scan()
            finally:
                spm.ROOT = old_root

        key = make_key(e())
        self.assertEqual(sorted(h[key].sources), ["gcl-trace-20260102T000000"])


class TestWritePending(unittest.TestCase):

    def test_write_and_load_roundtrip(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            p = Path(tmpdir) / "pending.jsonl"
            entry = {
                "skill": "cvm", "operation": "Run",
                "command": "tccli cvm RunInstances",
                "iter": 1, "scores": {}, "timestamp": f"{_TODAY}T00:00:00",
            }
            write_pending_with_lock(p, entry)
            loaded = load_pending(p)
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0]["skill"], "cvm")


if __name__ == "__main__":
    unittest.main(verbosity=2)
