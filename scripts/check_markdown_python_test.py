#!/usr/bin/env python3
"""Unit tests for check_markdown_python's os.environ import guard (AX C2)."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "check_markdown_python.py"


def _run(root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root)],
        capture_output=True, text=True, check=False,
    )


class OsImportGuardTests(unittest.TestCase):
    def _root_with(self, body: str) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "qcloud-x-ops").mkdir(parents=True)
        (root / "qcloud-x-ops" / "references").mkdir()
        (root / "qcloud-x-ops" / "references" / "api-sdk-usage.md").write_text(
            f"# x\n\n```python\n{body}\n```\n", encoding="utf-8"
        )
        return root

    def test_os_environ_without_import_is_flagged(self) -> None:
        root = self._root_with('cred = os.environ.get("TENCENTCLOUD_SECRET_ID")')
        result = _run(root)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("import os", result.stdout)

    def test_os_environ_with_import_passes(self) -> None:
        root = self._root_with('import os\ncred = os.environ.get("TENCENTCLOUD_SECRET_ID")')
        result = _run(root)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()