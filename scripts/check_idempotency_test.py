#!/usr/bin/env python3
"""Unit tests for H-04: hook wiring + idempotency/requestid false-positive fixes."""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_module(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / filename)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class HookWiringTests(unittest.TestCase):
    def test_precommit_invokes_both_checkers_with_files(self) -> None:
        hook = (ROOT / ".githooks" / "pre-commit").read_text(encoding="utf-8")
        self.assertIn("python3 scripts/check_idempotency.py --files", hook)
        self.assertIn("python3 scripts/check_requestid_capture.py --files", hook)
        # blocking on failure (same style as ruff block)
        self.assertIn("idempotency check failed on staged .py files", hook)
        self.assertIn("RequestId capture check failed on staged .py files", hook)

    def test_precommit_ignores_deleted_paths(self) -> None:
        hook = (ROOT / ".githooks" / "pre-commit").read_text(encoding="utf-8")
        # Deleted paths must not be passed to --files (checker fails on missing file).
        self.assertIn("git diff --cached --name-only -z --diff-filter=ACM", hook)


class IdempotencyFalsePositiveTests(unittest.TestCase):
    def test_azure_rule_ignores_plain_set_without_azure_context(self) -> None:
        mod = _load_module("check_idempotency", "check_idempotency.py")
        code = (
            "def build():\n"
            "    s = set()\n"
            "    s.add(1)\n"
            "    m = {}\n"
            "    m.update({'a': 1})\n"
            "    return s, m\n"
        )
        self.assertEqual(mod.check_azure_sdk(code), [])

    def test_requests_adjacent_calls_do_not_cross_talk(self) -> None:
        mod = _load_module("check_idempotency", "check_idempotency.py")
        code = (
            'requests.post(url1, headers={"Idempotency-Key": tok})\n'
            "requests.post(url2, json={})\n"
        )
        issues = mod.check_requests_headers(code)
        self.assertEqual(len(issues), 1, issues)
        self.assertIn("Line 2", issues[0])

    def test_requests_var_headers_on_previous_call_not_masking(self) -> None:
        mod = _load_module("check_idempotency", "check_idempotency.py")
        code = (
            "requests.get(url, headers=headers)\n"
            "requests.post(url, json=payload)\n"
        )
        issues = mod.check_requests_headers(code)
        self.assertEqual(len(issues), 1, issues)
        self.assertIn("Line 2", issues[0])

    def test_tccli_call_after_same_line_string_is_flagged(self) -> None:
        mod = _load_module("check_idempotency", "check_idempotency.py")
        code = 'x = """hi"""; subprocess.run(["tccli", "cvm", "RunInstances"])\n'
        issues = mod.check_tccli_subprocess(code)
        self.assertTrue(issues, "expected tccli idempotency issue after docstring")

    def test_tccli_fixture_string_is_not_flagged(self) -> None:
        mod = _load_module("check_idempotency", "check_idempotency.py")
        # Build the escaped-quote fixture without an even quote count before the call.
        code = (
            "code = '"
            + 'subprocess.run(["tccli", "cvm", "RunInstances"])'
            + "'\n"
        )
        self.assertEqual(mod.check_tccli_subprocess(code), [])


class RequestIdFalsePositiveTests(unittest.TestCase):
    def test_json_loads_non_stdout_response_parse_not_flagged(self) -> None:
        mod = _load_module("check_requestid_capture", "check_requestid_capture.py")
        # gcl_runner-style internal parse: json.loads on a local variable, not stdout.
        code = (
            "import json\n"
            "out_dict = json.loads(raw_output) if isinstance(raw_output, str) else raw_output\n"
            "response = out_dict.get('Response', {})\n"
        )
        self.assertEqual(mod.check_json_stdout_requestid(code), [])

    def test_stdout_json_without_requestid_still_flagged(self) -> None:
        mod = _load_module("check_requestid_capture", "check_requestid_capture.py")
        code = (
            'resp = subprocess.run(["tccli", "cvm", "DescribeInstances"], capture_output=True)\n'
            'data = json.loads(resp.stdout)\n'
            'instances = data["Response"]["InstanceSet"]\n'
        )
        issues = mod.check_json_stdout_requestid(code)
        self.assertTrue(issues, "expected RequestId capture issue")

    def test_tccli_write_without_requestid_is_flagged(self) -> None:
        mod = _load_module("check_requestid_capture", "check_requestid_capture.py")
        code = (
            'resp = subprocess.run(["tccli", "cvm", "RunInstances"], capture_output=True)\n'
            'data = json.loads(resp.stdout)\n'
            'instances = data["Response"]["InstanceSet"]\n'
        )
        issues = mod.check_tccli_requestid(code)
        self.assertTrue(issues, "expected RequestId capture issue for write op")

    def test_tccli_after_same_line_string_is_flagged(self) -> None:
        mod = _load_module("check_requestid_capture", "check_requestid_capture.py")
        code = (
            'x = """hi"""; subprocess.run(["tccli", "cvm", "RunInstances"])\n'
            'data = json.loads(resp.stdout)\n'
            'instances = data["Response"]["InstanceSet"]\n'
        )
        issues = mod.check_tccli_requestid(code)
        self.assertTrue(issues, "expected RequestId issue after docstring")

    def test_inline_chain_stdout_extract_not_flagged(self) -> None:
        mod = _load_module("check_requestid_capture", "check_requestid_capture.py")
        # predictive_analyzer-style inline extraction: no intermediate var to capture from.
        code = (
            'r = subprocess.run(cmd, capture_output=True, text=True)\n'
            'dps = json.loads(r.stdout).get("Response", {}).get("DataPoints", [])\n'
        )
        self.assertEqual(mod.check_json_stdout_requestid(code), [])


class IdempotencyMutationGuards(unittest.TestCase):
    def test_azure_rule_still_flags_real_azure_mutation(self) -> None:
        mod = _load_module("check_idempotency", "check_idempotency.py")
        code = (
            "from azure.mgmt.compute import ComputeManagementClient\n"
            "poller = client.virtual_machines.begin_create_or_update(rg, name, params)\n"
        )
        issues = mod.check_azure_sdk(code)
        self.assertTrue(issues, "expected azure idempotency issue")

    def test_tccli_rule_still_flags_real_tccli_without_token(self) -> None:
        mod = _load_module("check_idempotency", "check_idempotency.py")
        code = 'subprocess.run(["tccli", "cvm", "RunInstances", "--Region", "ap-guangzhou"])\n'
        issues = mod.check_tccli_subprocess(code)
        self.assertTrue(issues, "expected tccli idempotency issue")


if __name__ == "__main__":
    unittest.main()
