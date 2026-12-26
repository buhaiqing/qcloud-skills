#!/usr/bin/env python3
"""Unit tests for scripts/check_doc_cli_flags.py.

Each test builds a throwaway doc tree in a tempdir and drives the CLI as a
subprocess, so the assertions cover the real exit codes and output CI consumes.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_CHECKER = Path(__file__).resolve().parent / "check_doc_cli_flags.py"


def write(path: Path, text: str = "") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


class CheckerTestCase(unittest.TestCase):
    """Base class providing a temp root and a CLI runner."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def run_checker(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(_CHECKER), "--root", str(self.root), *args],
            capture_output=True,
            text=True,
        )


class CleanDocTests(CheckerTestCase):
    def test_lowercase_region_is_clean(self) -> None:
        write(
            self.root / "qcloud-x-ops" / "SKILL.md",
            "# X\n\n```bash\ntccli cvm DescribeInstances --region ap-guangzhou\n```\n",
        )
        result = self.run_checker()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_region_id_warning_is_not_flagged(self) -> None:
        write(
            self.root / "qcloud-x-ops" / "SKILL.md",
            "# X\n\nRegion is passed via --region (not --RegionId (Aliyun)).\n",
        )
        result = self.run_checker()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_getmonitordata_dimensions_is_flagged(self) -> None:
        write(
            self.root / "qcloud-x-ops" / "references" / "monitoring.md",
            "```bash\n"
            "tccli monitor GetMonitorData \\\n"
            "  --Namespace QCE/CVM \\\n"
            "  --MetricName CPUUsage \\\n"
            "  --Dimensions '[{\"Name\":\"InstanceId\",\"Value\":\"ins-1\"}]'\n"
            "```\n",
        )
        result = self.run_checker()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("GetMonitorData requires --Instances", result.stdout)

    def test_getmonitordata_with_instances_passes(self) -> None:
        write(
            self.root / "qcloud-x-ops" / "references" / "monitoring.md",
            "```bash\ntccli monitor GetMonitorData \\\n"
            "  --Namespace QCE/CVM \\\n"
            "  --MetricName CPUUsage \\\n"
            "  --Instances '[{\"Dimensions\":[{\"Name\":\"InstanceId\","
            "\"Value\":\"ins-1\"}]}]'\n```\n",
        )
        result = self.run_checker()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_agsx_dirty_skill_file_is_excluded(self) -> None:
        write(
            self.root / "qcloud-x-ops" / "SKILL.md",
            "# X\n\ntccli cvm DescribeInstances --region ap-guangzhou\n",
        )
        write(
            self.root / "qcloud-agsx-ops" / "SKILL.md",
            "tccli ags DescribeGPUResources --Region ap-guangzhou\n",
        )
        result = self.run_checker()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("--Region", result.stdout)

    def test_agsx_references_are_still_scanned(self) -> None:
        write(
            self.root / "qcloud-x-ops" / "SKILL.md",
            "# X\n\ntccli cvm DescribeInstances --region ap-guangzhou\n",
        )
        write(
            self.root / "qcloud-agsx-ops" / "references" / "cli-usage.md",
            "tccli ags DescribeGPUResources --Region ap-guangzhou\n",
        )
        result = self.run_checker()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("qcloud-agsx-ops/references/cli-usage.md", result.stdout)


class DriftTests(CheckerTestCase):
    def test_uppercase_region_is_reported_with_path_and_line(self) -> None:
        write(
            self.root / "qcloud-x-ops" / "SKILL.md",
            "# X\n\nrun:\n\ntccli cvm DescribeInstances --Region ap-guangzhou\n",
        )
        result = self.run_checker()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("qcloud-x-ops/SKILL.md:5", result.stdout)
        self.assertIn("tccli global option is lowercase --region", result.stdout)

    def test_json_report_lists_findings(self) -> None:
        write(
            self.root / "qcloud-x-ops" / "references" / "cli-usage.md",
            "tccli cvm DescribeInstances --Region ap-guangzhou\n",
        )
        result = self.run_checker("--json")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn('"finding_count": 1', result.stdout)
        self.assertIn("qcloud-x-ops/references/cli-usage.md", result.stdout)


class UsageTests(CheckerTestCase):
    def test_missing_root_exits_two(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                str(_CHECKER),
                "--root",
                str(self.root / "nope"),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)

    def test_root_without_qcloud_dirs_exits_two(self) -> None:
        write(self.root / "README.md", "# X\n")
        result = self.run_checker()
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
