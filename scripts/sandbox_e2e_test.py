"""TDD tests for scripts/sandbox_e2e.py.

Validates golden-scenario matching against fixtures via the subprocess CLI,
per lesson L1 (unittest.TestCase discovery) and L5 (assert populated values).

Skip/pass accounting (L32): a ``_seed: true`` scenario asserts nothing, so it is
SKIPped, never counted as verified. A directory that verifies nothing FAILS by
default (exit 2) — "checked nothing" must not read as "green". The scaffolding
workflow opts out with ``--allow-empty``; the retired ``--require-verified`` is
kept as a no-op alias. Passing both flags is a usage error, not a silent win for
either. These tests pin every one of those branches.
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "sandbox_e2e.py"


def _run(skill_dir: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--skill-dir", str(skill_dir), *extra],
        capture_output=True,
        text=True,
        check=False,
    )


def _seed(name: str) -> dict:
    return {
        "_seed": True,
        "_seed_generator": "generate_golden_seeds.py",
        "_seed_skill": "qcloud-test-ops",
        "_seed_action_verb": "describe",
        "intent": name,
        "input": {
            "action": "<REPLACE_WITH_REAL_TCCLI_ACTION_FOR_DESCRIBE>",
            "region": "{{env.TENCENTCLOUD_REGION}}",
        },
        "expected": {"fixture": None, "assertions": [{"path": "$.Response", "op": "exists"}]},
    }


class SandboxE2ETest(TestCase):
    def _write_skill_dir(self, fixture: dict, golden: dict) -> Path:
        tmp = Path(tempfile.mkdtemp(prefix="sandbox_e2e_"))
        fixture_dir = tmp / "fixtures"
        golden_dir = tmp / "golden"
        fixture_dir.mkdir()
        golden_dir.mkdir()
        (fixture_dir / "describe_instances.json").write_text(json.dumps(fixture))
        (golden_dir / "list.json").write_text(json.dumps(golden))
        return tmp

    def test_golden_match_passes(self) -> None:
        fixture = {
            "Response": {"TotalCount": 1, "InstanceSet": [{"InstanceId": "ins-abc123"}]}
        }
        golden = {
            "intent": "list CVM instances",
            "expected": {
                "fixture": "fixtures/describe_instances.json",
                "assertions": [
                    {"path": "$.Response.InstanceSet[0].InstanceId", "op": "exists"}
                ],
            },
        }
        skill_dir = self._write_skill_dir(fixture, golden)
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "sandbox_e2e.py"), "--skill-dir", str(skill_dir)],
            capture_output=True,
            text=True,
        check=False)
        self.assertEqual(result.returncode, 0, msg=result.stderr)

    def test_golden_mismatch_fails(self) -> None:
        fixture = {"Response": {"InstanceSet": []}}
        golden = {
            "intent": "list CVM instances",
            "expected": {
                "fixture": "fixtures/describe_instances.json",
                "assertions": [
                    {"path": "$.Response.InstanceSet[0].InstanceId", "op": "exists"}
                ],
            },
        }
        skill_dir = self._write_skill_dir(fixture, golden)
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "sandbox_e2e.py"), "--skill-dir", str(skill_dir)],
            capture_output=True,
            text=True,
        check=False)
        self.assertNotEqual(result.returncode, 0, msg=result.stderr)

    def test_seed_fixture_null_skips(self) -> None:
        """P1-1: seed files with _seed:true and fixture:null exit 0 (SKIP, not MISMATCH).

        L32 amended the MESSAGE only: a seed-only directory used to print
        ``GOLDEN OK: N scenario(s) passed``, which claimed N passes while zero
        assertions ran. The exit code (P1-1's actual contract) is unchanged; the
        summary now states the two counts separately so the line cannot be read
        as "N scenarios verified".
        """
        golden = {
            "_seed": True,
            "_seed_generator": "generate_golden_seeds.py",
            "_seed_skill": "qcloud-test-ops",
            "_seed_action_verb": "describe",
            "intent": "Describe one resource by id",
            "input": {
                "action": "<REPLACE_WITH_REAL_TCCLI_ACTION_FOR_DESCRIBE>",
                "region": "{{env.TENCENTCLOUD_REGION}}",
            },
            "expected": {
                "fixture": None,
                "assertions": [{"path": "$.Response", "op": "exists"}],
            },
        }
        tmp = Path(tempfile.mkdtemp(prefix="sandbox_seed_"))
        golden_dir = tmp / "golden"
        golden_dir.mkdir()
        (golden_dir / "seed_describe_one.json").write_text(json.dumps(golden))
        # L32/P1-1 resolution: "checked nothing" fails by default, and the
        # scaffolding workflow opts out explicitly instead of the unsafe path
        # being the default.
        strict = _run(tmp)
        self.assertEqual(strict.returncode, 2, msg=strict.stdout + strict.stderr)
        self.assertIn("GOLDEN NO-OP", strict.stderr)
        self.assertIn("0 verified", strict.stderr)
        self.assertNotIn("GOLDEN OK", strict.stdout)

        lenient = _run(tmp, "--allow-empty")
        self.assertEqual(lenient.returncode, 0, msg=lenient.stdout + lenient.stderr)
        self.assertIn("0 verified", lenient.stdout)
        self.assertIn("1 skipped", lenient.stdout)
        self.assertIn("nothing was verified", lenient.stdout)
        self.assertIn("--allow-empty", lenient.stdout)
        self.assertNotIn("GOLDEN MISMATCH", lenient.stdout)

    def test_failed_scenario_is_not_counted_as_verified(self) -> None:
        """Critic round 2 MAJOR-4: `verified` must count passes only.

        A scenario whose assertions ran and failed used to increment `verified`
        as well, so the summary read `verified=1` on an all-red run.
        """
        tmp = Path(tempfile.mkdtemp(prefix="sandbox_failcount_"))
        (tmp / "fixtures").mkdir()
        (tmp / "golden").mkdir()
        (tmp / "fixtures" / "x.json").write_text(json.dumps({"Response": {"TotalCount": 1}}))
        (tmp / "golden" / "bad.json").write_text(
            json.dumps(
                {
                    "intent": "bad",
                    "expected": {
                        "fixture": "fixtures/x.json",
                        "assertions": [{"path": "$.Response.TotalCount", "op": "==", "value": 99}],
                    },
                }
            )
        )
        result = _run(tmp, "--require-verified")
        self.assertEqual(result.returncode, 1, msg=result.stdout + result.stderr)
        self.assertIn("passed=0", result.stderr)
        self.assertIn("failed=1", result.stderr)
        self.assertNotIn("passed=1", result.stderr)

    def test_seed_only_default_is_hard_failure(self) -> None:
        """A seed-only directory exits 2 by default (no opt-in needed)."""
        tmp = Path(tempfile.mkdtemp(prefix="sandbox_seed_req_"))
        golden_dir = tmp / "golden"
        golden_dir.mkdir()
        for i in range(3):
            (golden_dir / f"seed_{i}.json").write_text(json.dumps(_seed(f"s{i}")))
        result = _run(tmp)
        self.assertEqual(result.returncode, 2, msg=result.stdout + result.stderr)
        self.assertIn("GOLDEN NO-OP", result.stderr)
        self.assertIn("0 verified", result.stderr)

    def test_contradictory_flags_are_a_usage_error(self) -> None:
        """--allow-empty + --require-verified must not silently pick one.

        A caller that passes both believes it ran strict; silently honouring
        --allow-empty would hide that the gate did not fail-close.
        """
        tmp = Path(tempfile.mkdtemp(prefix="sandbox_contra_"))
        (tmp / "golden").mkdir()
        (tmp / "golden" / "seed_0.json").write_text(json.dumps(_seed("s0")))
        result = _run(tmp, "--allow-empty", "--require-verified")
        self.assertEqual(result.returncode, 2, msg=result.stdout + result.stderr)
        self.assertIn("contradictory", result.stderr)
        self.assertNotIn("GOLDEN OK", result.stdout)

    def test_legacy_require_verified_flag_still_accepted(self) -> None:
        """The old opt-in flag is a no-op alias, not a usage error."""
        tmp = Path(tempfile.mkdtemp(prefix="sandbox_alias_"))
        (tmp / "golden").mkdir()
        (tmp / "golden" / "seed_0.json").write_text(json.dumps(_seed("s0")))
        result = _run(tmp, "--require-verified")
        self.assertEqual(result.returncode, 2, msg=result.stdout + result.stderr)
        self.assertIn("GOLDEN NO-OP", result.stderr)

    def test_real_plus_seeds_reports_both_counts(self) -> None:
        """A verified pass alongside seeds reports verified and skipped separately."""
        tmp = Path(tempfile.mkdtemp(prefix="sandbox_mixed_"))
        (tmp / "fixtures").mkdir()
        (tmp / "golden").mkdir()
        (tmp / "fixtures" / "ok.json").write_text(json.dumps({"Response": {"TotalCount": 3}}))
        (tmp / "golden" / "real.json").write_text(
            json.dumps(
                {
                    "intent": "real",
                    "expected": {
                        "fixture": "fixtures/ok.json",
                        "assertions": [
                            {"path": "$.Response.TotalCount", "op": "==", "value": 3}
                        ],
                    },
                }
            )
        )
        for i in range(4):
            (tmp / "golden" / f"seed_{i}.json").write_text(json.dumps(_seed(f"s{i}")))
        result = _run(tmp)
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
        self.assertIn("1 verified", result.stdout)
        self.assertIn("4 skipped", result.stdout)

    def test_mismatch_reports_verified_and_skipped_counts(self) -> None:
        """A real mismatch fails AND still reports how many scenarios ran."""
        tmp = Path(tempfile.mkdtemp(prefix="sandbox_mismatch_"))
        (tmp / "fixtures").mkdir()
        (tmp / "golden").mkdir()
        (tmp / "fixtures" / "ok.json").write_text(json.dumps({"Response": {"TotalCount": 3}}))
        (tmp / "golden" / "real.json").write_text(
            json.dumps(
                {
                    "intent": "real",
                    "expected": {
                        "fixture": "fixtures/ok.json",
                        "assertions": [
                            {"path": "$.Response.TotalCount", "op": "==", "value": 99}
                        ],
                    },
                }
            )
        )
        (tmp / "golden" / "seed_0.json").write_text(json.dumps(_seed("s0")))
        result = _run(tmp)
        self.assertEqual(result.returncode, 1, msg=result.stdout + result.stderr)
        self.assertIn("GOLDEN MISMATCH", result.stderr)
        self.assertIn("passed=0", result.stderr)
        self.assertIn("failed=1", result.stderr)
        self.assertIn("skipped=1", result.stderr)

    def test_non_seed_without_fixture_is_authoring_error(self) -> None:
        """Only _seed:true scenarios may skip; a plain scenario without a fixture fails."""
        tmp = Path(tempfile.mkdtemp(prefix="sandbox_nofixture_"))
        (tmp / "golden").mkdir()
        (tmp / "golden" / "broken.json").write_text(
            json.dumps({"intent": "x", "expected": {"fixture": None}})
        )
        result = _run(tmp)
        self.assertEqual(result.returncode, 1, msg=result.stdout + result.stderr)
        self.assertIn("missing 'expected.fixture'", result.stderr)

    def test_fixture_with_zero_assertions_is_authoring_error(self) -> None:
        """Critic M-1: a fixture plus an empty assertions list verifies nothing.

        Counting it as verified would reintroduce the false green one level down,
        so it must fail rather than inflate the verified count.
        """
        tmp = Path(tempfile.mkdtemp(prefix="sandbox_noassert_"))
        (tmp / "fixtures").mkdir()
        (tmp / "golden").mkdir()
        (tmp / "fixtures" / "x.json").write_text(json.dumps({"Response": {}}))
        (tmp / "golden" / "empty.json").write_text(
            json.dumps(
                {"intent": "empty", "expected": {"fixture": "fixtures/x.json", "assertions": []}}
            )
        )
        for extra in ((), ("--allow-empty",)):
            result = _run(tmp, *extra)
            self.assertEqual(result.returncode, 1, msg=result.stdout + result.stderr)
            self.assertIn("no assertions", result.stderr)
            self.assertNotIn("verified", result.stdout)


if __name__ == "__main__":
    from unittest import main

    main()
