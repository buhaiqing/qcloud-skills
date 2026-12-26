#!/usr/bin/env python3
"""Unit tests for scripts/check_deprecated_selection.py."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "check_deprecated_selection.py"


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def run_gate(root: Path) -> subprocess.CompletedProcess[str]:
    """Run the gate against a throwaway root and capture its exit code."""
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root)],
        capture_output=True,
        text=True,
        check=False,
    )


class DeprecatedSelectionTests(unittest.TestCase):
    def test_clean_doc_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(
                root / "qcloud-x-ops" / "SKILL.md",
                "```bash\ntccli cvm DescribeInstances --InstanceId ins-1\n```\n",
            )
            result = run_gate(root)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("OK", result.stdout)

    def test_deprecated_selection_in_bash_fence_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(
                root / "qcloud-x-ops" / "SKILL.md",
                "```bash\ntccli tke CreateCluster --ContainerRuntime=docker\n```\n",
            )
            result = run_gate(root)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("tke-container-runtime-docker", result.stdout + result.stderr)
            self.assertIn("ContainerRuntime=containerd", result.stdout + result.stderr)

    def test_teaching_marker_excuses_the_line(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(
                root / "qcloud-x-ops" / "SKILL.md",
                "```bash\n# ❌ ContainerRuntime=docker — docker is deprecated on TKE\n```\n",
            )
            result = run_gate(root)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_pattern_outside_a_shell_fence_is_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(
                root / "qcloud-x-ops" / "references" / "rubric.md",
                "Use ContainerRuntime=docker only in historical notes.\n",
            )
            result = run_gate(root)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_indented_bash_fence_is_scanned(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(
                root / "qcloud-x-ops" / "SKILL.md",
                "1. Step:\n\n   ```bash\n   tccli tke CreateCluster --ContainerRuntime=docker\n   ```\n",
            )
            result = run_gate(root)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def test_unterminated_fence_does_not_swallow_prose(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(
                root / "qcloud-x-ops" / "SKILL.md",
                "```bash\ntccli cvm DescribeInstances --region ap-guangzhou\n\n"
                "Prose mentions ContainerRuntime=docker outside any fence.\n",
            )
            result = run_gate(root)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_lowercase_not_does_not_excuse_a_line(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(
                root / "qcloud-x-ops" / "SKILL.md",
                "```bash\ntccli tke CreateCluster --ContainerRuntime=docker # not checked\n```\n",
            )
            result = run_gate(root)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def test_agsx_references_are_still_scanned(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(
                root / "qcloud-agsx-ops" / "references" / "prompt-templates.md",
                "```bash\ntccli tke CreateCluster --ContainerRuntime=docker\n```\n",
            )
            result = run_gate(root)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("qcloud-agsx-ops/references/prompt-templates.md", result.stdout)


if __name__ == "__main__":
    unittest.main()
