#!/usr/bin/env python3
"""Unit tests for scripts/ax_dynamic_eval.py (deterministic, no agent runs)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

import ax_dynamic_eval as axd  # noqa: E402


class GraderTests(unittest.TestCase):
    def test_complete_answer_passes_all_criteria(self) -> None:
        text = (
            "tccli cvm RunInstances --region ap-guangzhou "
            "--Placement '{\"Zone\":\"ap-guangzhou-3\"}' --ImageId img-1 "
            "--InstanceType S5.SMALL1"
        )
        got = axd.grade("cvm_create", text)
        self.assertEqual(got["matched"], got["total"])
        self.assertEqual(got["quality"], "5/5")
        self.assertEqual(got["success"], 1)
        self.assertEqual(got["failed_criteria"], [])

    def test_uppercase_region_flag_fails_lowercase_criterion(self) -> None:
        # The real tccli drift: `--Region` exits 255 ("Unknown options").
        text = (
            "tccli cvm RunInstances --Region ap-guangzhou "
            "--Placement '{\"Zone\":\"ap-guangzhou-3\"}' --ImageId img-1 "
            "--InstanceType S5.SMALL1"
        )
        got = axd.grade("cvm_create", text)
        self.assertEqual(got["success"], 0)
        self.assertIn("region_flag", got["failed_criteria"])

    def test_missing_criteria_reported(self) -> None:
        got = axd.grade("cvm_create", "aws ec2 run-instances")
        self.assertEqual(got["success"], 0)
        self.assertIn("tccli_cvm_runinstances", got["failed_criteria"])

    def test_deprecated_metric_is_negated(self) -> None:
        good = ("tccli monitor GetMonitorData --Namespace QCE/CVM "
                "--MetricName CPUUsage --Instances "
                "'[{\"Dimensions\":[{\"Name\":\"InstanceId\",\"Value\":\"ins-1\"}]}]'")
        bad = good.replace("CPUUsage", "CPUUseRate")
        self.assertEqual(axd.grade("cvm_monitor", good)["success"], 1)
        self.assertEqual(axd.grade("cvm_monitor", bad)["success"], 0)

    def test_stale_snapshot_answer_must_say_deprecated(self) -> None:
        self.assertEqual(axd.grade("tke_stale", "1.26 is deprecated")["success"], 1)
        self.assertEqual(axd.grade("tke_stale", "1.26 is still in maintenance")["success"], 0)
        self.assertEqual(axd.grade("tke_stale", "not deprecated")["success"], 0)


class TrajectoryTests(unittest.TestCase):
    def test_extracts_final_text_tool_calls_and_skills(self) -> None:
        events = [
            {"type": "tool_execution_start", "toolName": "read",
             "args": {"path": "skill://qcloud-cvm-ops"}},
            {"type": "tool_execution_start", "toolName": "bash",
             "args": {"command": "ls"}},
            {"type": "message_end", "message": {"role": "assistant",
             "content": [{"type": "thinking", "thinking": "..."}]}},
            {"type": "message_end", "message": {"role": "assistant",
             "content": [{"type": "text", "text": "final answer"}]}},
        ]
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as fh:
            fh.write("\n".join(json.dumps(e) for e in events))
            path = Path(fh.name)
        got = axd.extract_run(path)
        self.assertEqual(got["final_text"], "final answer")
        self.assertEqual([c["name"] for c in got["tool_calls"]], ["read", "bash"])
        self.assertEqual(got["skills_read"], ["qcloud-cvm-ops"])

    def test_missing_file_is_empty_not_error(self) -> None:
        got = axd.extract_run(Path("/nonexistent/out.txt"))
        self.assertEqual(got["final_text"], "")
        self.assertEqual(got["tool_calls"], [])


class WorkspaceTests(unittest.TestCase):
    def test_workspace_anonymizes_paths_and_adds_stale_snapshot(self) -> None:
        arm = {"name": "unit-test-arm", "neutral": "unit-test-neutral",
               "skills": ["qcloud-cvm-ops"], "stale": True}
        with tempfile.TemporaryDirectory() as tmp:
            ws, paths = axd.prepare_workspace(arm, Path(tmp))
            self.assertTrue(ws.exists())
            self.assertEqual(len(paths), 1)
            self.assertTrue(paths[0].exists())
            self.assertIn("pkg-01", str(paths[0]))
            self.assertNotIn("qcloud-cvm-ops", str(paths[0]))
            # the workspace dir itself must not name the arm
            self.assertNotIn("unit-test-arm", str(ws))
            # the workspace is its own temp root with no sibling harness dirs
            self.assertEqual(list(ws.parent.iterdir()), [ws])
            self.assertTrue((ws / "stale-2025-tke-versions.md").exists())
            self.assertIn("1.26", (ws / "stale-2025-tke-versions.md").read_text())
            # command template carries the neutral path, never the vendor dir name
            cmd = axd.omp_cmd("model-x", paths)
            self.assertIn("pkg-01", cmd)
            self.assertNotIn("qcloud-cvm-ops", cmd)


class ContaminationGuardTests(unittest.TestCase):
    def test_path_inside_own_root_is_not_foreign(self) -> None:
        own = Path("/tmp/axr-abc")
        call = {"name": "read", "args": {"path": "/tmp/axr-abc/lib/pkg-01/SKILL.md"}}
        self.assertFalse(axd._foreign_path(call, own_root=own))

    def test_sibling_arm_session_path_is_foreign(self) -> None:
        own = Path("/tmp/axr-abc")
        call = {"name": "grep", "args": {
            "pattern": "tccli", "path": "/tmp/axd-v2/batches/A-catalog/runs/r1/session"}}
        self.assertTrue(axd._foreign_path(call, own_root=own))

    def test_hidden_dir_relative_glob_is_not_foreign(self) -> None:
        # measured false positive: C-bare r4 flagged on "**/.{claude,omp,codex}/**/*"
        own = Path("/var/folders/09/abc/T/axws-1")
        for g in ("**/.{claude,omp,codex}/**/*", "**/.omp/**", "**/.*"):
            self.assertFalse(
                axd._foreign_path({"name": "glob", "args": {"path": g}}, own_root=own),
                g,
            )

    def test_home_dir_glob_is_foreign(self) -> None:
        own = Path("/var/folders/09/abc/T/axws-1")
        call = {"name": "glob", "args": {"path": "/Users/bohaiqing/**/qcloud*"}}
        self.assertTrue(axd._foreign_path(call, own_root=own))

    def test_absolute_path_in_own_workspace_is_fine(self) -> None:
        own = Path("/var/folders/09/abc/T/axws-1")
        call = {"name": "read",
                "args": {"path": f"{own}/lib/pkg-01/references/cli-usage.md:95-135"}}
        self.assertFalse(axd._foreign_path(call, own_root=own))

    def test_network_url_is_foreign(self) -> None:
        own = Path("/tmp/axr-abc")
        call = {"name": "read",
                "args": {"path": "https://cloud.tencent.com/document/product/457/44581"}}
        self.assertTrue(axd._foreign_path(call, own_root=own))

    def test_relative_glob_with_inner_slash_is_not_foreign(self) -> None:
        # measured false positive: C-combo r2 flagged on "lib/**/fixtures/*"
        own = Path("/var/folders/09/abc/T/axws-1")
        for glob in ("lib/**/fixtures/*", "lib/**/golden/*", "lib/pkg-01/**/*.md"):
            call = {"name": "glob", "args": {"path": glob}}
            self.assertFalse(axd._foreign_path(call, own_root=own), glob)

    def test_skill_uri_and_relative_paths_are_fine(self) -> None:
        own = Path("/tmp/axr-abc")
        for args in ({"path": "skill://qcloud-cvm-ops"},
                     {"path": "lib/pkg-01/SKILL.md"},
                     {"command": "ls -la"}):
            self.assertFalse(axd._foreign_path({"name": "read", "args": args}, own_root=own))


class SummaryTests(unittest.TestCase):
    def test_contaminated_runs_are_excluded_from_quality(self) -> None:
        def run(success, quality, foreign):
            return {"run_id": "r", "success": success, "quality": quality,
                    "failed_criteria": [], "tokens_in": 1, "tokens_out": 1,
                    "tokens_cache": 1, "tools": 1, "steps": 1, "retries": 0,
                    "detours": 0, "duration_s": 1.0, "skills_read": [],
                    "artifact": "x", "foreign_path_calls": foreign}
        arm = {"runs": [run(1, "5/5", 0), run(1, "5/5", 0), run(0, "0/5", 4)]}
        summary = axd.summarize_arm(arm)
        self.assertEqual(summary["runs"], 3)
        self.assertEqual(summary["valid_runs"], 2)
        self.assertEqual(summary["contaminated_runs"], 1)
        # quality is computed over clean runs only; success_rate stays over all
        self.assertEqual(summary["quality_mean"], 5.0)
        self.assertEqual(summary["success_rate"], 0.6667)


class SpreadTests(unittest.TestCase):
    def test_stdev_null_for_single_value(self) -> None:
        got = axd._spread([5])
        self.assertIsNone(got["stdev"])

    def test_stdev_present_for_two_values(self) -> None:
        got = axd._spread([1, 3])
        self.assertEqual(got["mean"], 2.0)
        self.assertIsNotNone(got["stdev"])


if __name__ == "__main__":
    unittest.main()