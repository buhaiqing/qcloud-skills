#!/usr/bin/env python3
"""Regression tests for scripts/gate_inputs.py — the zero-input fail-closed guard.

Every manifest gate resolves inputs from a root. A wrong root made the scan loop
body never run, so `0 skills scanned: OK` / `0/0 skills conform` / `0 file(s)
with drift` all reported success having checked nothing (L32). These tests pin
the guard's contract, and one end-to-end case pins a real gate's behaviour.
"""

from __future__ import annotations

import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))

from gate_inputs import require_nonempty  # noqa: E402


class RequireNonemptyTest(unittest.TestCase):
    def test_positive_count_passes_silently(self) -> None:
        buf = io.StringIO()
        with redirect_stderr(buf):
            self.assertTrue(require_nonempty(3, "SKILL.md", "/repo"))
        self.assertEqual(buf.getvalue(), "")

    def test_zero_count_fails_and_names_subject(self) -> None:
        buf = io.StringIO()
        with redirect_stderr(buf):
            self.assertFalse(require_nonempty(0, "SKILL.md", "/repo"))
        err = buf.getvalue()
        self.assertIn("SKILL.md", err)
        self.assertIn("nothing found", err)
        self.assertIn("0 inputs is not a pass", err)


class GateFailsOnEmptyRootTest(unittest.TestCase):
    """One representative gate: an empty root must not exit 0."""

    def _run(self, root: Path) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "validate_charter.py"), "--root", str(root)],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_empty_root_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proc = self._run(Path(td))
            self.assertNotEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
            self.assertIn("nothing found", proc.stderr)

    def test_real_root_passes(self) -> None:
        proc = self._run(ROOT)
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)


if __name__ == "__main__":
    from unittest import main

    main()
