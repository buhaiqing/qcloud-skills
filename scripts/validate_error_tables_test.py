#!/usr/bin/env python3
"""Unit tests for scripts/validate_error_tables.py (H-03 floor gate)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import validate_error_tables as vet


def _write_skill(root: Path, name: str, skill_md: str, refs: dict[str, str] | None = None) -> Path:
    skill_dir = root / name
    skill_dir.mkdir(parents=True, exist_ok=True)
    (skill_dir / "SKILL.md").write_text(skill_md, encoding="utf-8")
    if refs:
        ref_dir = skill_dir / "references"
        ref_dir.mkdir(parents=True, exist_ok=True)
        for fname, content in refs.items():
            (ref_dir / fname).write_text(content, encoding="utf-8")
    return skill_dir


def _error_table(codes: list[str]) -> str:
    header = (
        "| Error Code | Action | Max Retries | Backoff | Delegate To | Recovery Hint |\n"
        "|------------|--------|-------------|---------|-------------|---------------|\n"
    )
    rows = "".join(
        f"| `{code}` | HALT | 0 | — | — | fix it |\n" for code in codes
    )
    return header + rows


class FloorConstantTests(unittest.TestCase):
    def test_min_rules_is_10(self) -> None:
        self.assertEqual(vet.MIN_RULES, 10)

    def test_test_ops_stub_is_explicitly_exempt(self) -> None:
        self.assertIn("qcloud-test-ops", vet.FLOOR_EXEMPT_SKILLS)
        self.assertEqual(
            vet.FLOOR_EXEMPT_SKILLS["qcloud-test-ops"],
            "M3 acceptance stub, zero-code, no product API",
        )


class ValidateFloorTests(unittest.TestCase):
    def test_fails_at_9_for_non_exempt_skill(self) -> None:
        violations = vet._validate_floor("qcloud-vpn-ops", 9)
        self.assertEqual(len(violations), 1)
        self.assertIn("error-rule floor: 9 < 10", violations[0])
        self.assertIn("qcloud-vpn-ops", violations[0])

    def test_passes_at_10_for_non_exempt_skill(self) -> None:
        self.assertEqual(vet._validate_floor("qcloud-vpn-ops", 10), [])

    def test_old_behavior_zero_rules_now_fails_for_non_exempt_skill(self) -> None:
        # Old behavior: 0 rules => OK. New behavior: floor enforced.
        violations = vet._validate_floor("qcloud-cvm-ops", 0)
        self.assertEqual(len(violations), 1)
        self.assertIn("0 < 10", violations[0])

    def test_stub_exempt_even_at_zero(self) -> None:
        self.assertEqual(vet._validate_floor("qcloud-test-ops", 0), [])


class AggregateCountTests(unittest.TestCase):
    def test_count_aggregates_across_skill_md_and_references(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill_dir = _write_skill(
                root,
                "qcloud-vpn-ops",
                "# Skill\n\n" + _error_table([f"E{i}" for i in range(5)]),
                refs={
                    "execution-flows.md": "# Flows\n\n" + _error_table([f"R{i}" for i in range(4)]),
                    "troubleshooting.md": "# Troubleshooting\n\nNo table here.\n",
                },
            )
            texts = vet._collect_rule_texts(skill_dir)
            # SKILL.md + 2 reference files
            self.assertEqual(len(texts), 3)
            self.assertEqual(vet._count_rules(texts), 9)

    def test_count_skill_md_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill_dir = _write_skill(
                root,
                "qcloud-cvm-ops",
                "# Skill\n\n" + _error_table([f"E{i}" for i in range(10)]),
            )
            self.assertEqual(vet._count_rules(vet._collect_rule_texts(skill_dir)), 10)


class MainIntegrationTests(unittest.TestCase):
    def test_main_fails_when_non_exempt_skill_below_floor(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_skill(
                root,
                "qcloud-vpn-ops",
                "# Skill\n\n" + _error_table([f"E{i}" for i in range(5)]),
                refs={"execution-flows.md": "# Flows\n\n" + _error_table([f"R{i}" for i in range(4)])},
            )
            argv = ["validate_error_tables.py", "--root", str(root), "--skill", "qcloud-vpn-ops"]
            old_argv = sys.argv
            try:
                sys.argv = argv
                rc = vet.main()
            finally:
                sys.argv = old_argv
            self.assertEqual(rc, 1)

    def test_main_passes_when_aggregated_count_meets_floor(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_skill(
                root,
                "qcloud-vpn-ops",
                "# Skill\n\n" + _error_table([f"E{i}" for i in range(5)]),
                refs={"execution-flows.md": "# Flows\n\n" + _error_table([f"R{i}" for i in range(5)])},
            )
            argv = ["validate_error_tables.py", "--root", str(root), "--skill", "qcloud-vpn-ops"]
            old_argv = sys.argv
            try:
                sys.argv = argv
                rc = vet.main()
            finally:
                sys.argv = old_argv
            self.assertEqual(rc, 0)

    def test_main_exempts_stub_skill_with_zero_rules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_skill(root, "qcloud-test-ops", "# Stub\n\nNo error table.\n")
            argv = ["validate_error_tables.py", "--root", str(root), "--skill", "qcloud-test-ops"]
            old_argv = sys.argv
            try:
                sys.argv = argv
                rc = vet.main()
            finally:
                sys.argv = old_argv
            self.assertEqual(rc, 0)

    def test_main_fails_non_exempt_zero_rules_old_behavior_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_skill(root, "qcloud-cvm-ops", "# Skill\n\nNo error table.\n")
            argv = ["validate_error_tables.py", "--root", str(root), "--skill", "qcloud-cvm-ops"]
            old_argv = sys.argv
            try:
                sys.argv = argv
                rc = vet.main()
            finally:
                sys.argv = old_argv
            self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
