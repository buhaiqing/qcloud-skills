#!/usr/bin/env python3
"""Run the local validation suite that mirrors the CI quality gates."""

from __future__ import annotations

import argparse
import contextlib
import glob
import json
import os
import shlex
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Step:
    name: str
    argv: tuple[str, ...]
    # Steps that shell out to `tccli` need a stub on PATH; gcl_runner refuses to
    # execute anything else, so a plain `echo ...` command can no longer be used.
    needs_tccli_stub: bool = False
    # pytest steps must not inherit the developer's autoloaded plugins (the same
    # hermetic env scripts/check_test_collection.py uses).
    hermetic_pytest: bool = False


TCCLI_STUB_BODY = '#!/bin/sh\necho \'{"Response":{"RequestId":"ci-smoke"}}\'\n'


@contextlib.contextmanager
def tccli_stub_env() -> Iterator[dict[str, str]]:
    """Yield an environment whose PATH front-loads a fake `tccli`."""
    with tempfile.TemporaryDirectory(prefix="validate-local-tccli-") as tmp:
        stub = Path(tmp) / "tccli"
        stub.write_text(TCCLI_STUB_BODY, encoding="utf-8")
        stub.chmod(0o755)
        yield {**os.environ, "PATH": f"{tmp}{os.pathsep}{os.environ.get('PATH', '')}"}


def _compute_quality_score(report: dict[str, Any]) -> float:
    """Compute overall quality score (0-100) from skill report."""
    by_skill = report.get("by_skill", {})
    if not by_skill:
        return 100.0

    total_execs = report.get("total_executions", 0)
    if total_execs == 0:
        return 100.0

    total_passed = sum(s.get("pass", 0) for s in by_skill.values())
    pass_rate = total_passed / total_execs if total_execs > 0 else 1.0

    all_dims: dict[str, list[float]] = {}
    for skill_stats in by_skill.values():
        dims = skill_stats.get("dimensions_avg", {})
        for dim, val in dims.items():
            all_dims.setdefault(dim, []).append(val)

    dim_avg = sum(sum(v) / len(v) for v in all_dims.values()) / len(all_dims) if all_dims else 1.0

    score = (pass_rate * 0.6 + dim_avg * 0.4) * 100
    return round(score, 2)


def _determine_upgrade_signal(report: dict[str, Any]) -> str:
    """Determine upgrade signal severity from report."""
    upgrade_list = report.get("upgrade_signal", [])
    by_skill = report.get("by_skill", {})

    if not upgrade_list:
        return "none"

    total_skills = len(by_skill)
    upgrade_count = len(upgrade_list)

    if total_skills == 0:
        return "none"

    upgrade_ratio = upgrade_count / total_skills

    if upgrade_ratio >= 0.5:
        return "critical"
    if upgrade_ratio >= 0.25:
        return "major"
    return "minor"


def _generate_recommendations(report: dict[str, Any]) -> list[str]:
    """Generate recommendations based on quality report."""
    recommendations: list[str] = []
    by_skill = report.get("by_skill", {})
    upgrade_list = report.get("upgrade_signal", [])

    for skill in upgrade_list:
        stats = by_skill.get(skill, {})
        pass_rate = stats.get("pass_rate", 0.0)
        dims = stats.get("dimensions_avg", {})

        if pass_rate < 0.9:
            recommendations.append(f"{skill}: improve pass rate ({pass_rate:.0%} < 90%)")

        low_dims = [d for d, v in dims.items() if v < 0.8]
        if low_dims:
            recommendations.append(f"{skill}: strengthen dimensions: {', '.join(low_dims)}")

    return recommendations


def run_quality_score(root: Path, python: str = sys.executable) -> dict[str, Any]:
    """Run skill_quality_score.py; returns neutral result if script is absent."""
    script = root / "scripts" / "skill_quality_score.py"
    if not script.exists():
        print(f"$ scripts/skill_quality_score.py — SKIPPED (not found at {script})")
        return {
            "quality_score": 0.0,
            "upgrade_signal": "none",
            "recommendations": ["skill_quality_score.py not present — step skipped"],
        }

    argv = (python, "scripts/skill_quality_score.py", "score", "--json")
    print(f"$ {shlex.join(argv)}")

    result = subprocess.run(argv, cwd=root, capture_output=True, text=True, check=False)

    if result.returncode != 0:
        return {
            "quality_score": 0.0,
            "upgrade_signal": "critical",
            "recommendations": ["Failed to run quality score check"],
            "raw_error": result.stderr,
        }

    try:
        report = json.loads(result.stdout)
    except (json.JSONDecodeError, TypeError, ValueError):
        return {
            "quality_score": 0.0,
            "upgrade_signal": "critical",
            "recommendations": ["Failed to parse quality score output"],
        }

    return {
        "quality_score": _compute_quality_score(report),
        "upgrade_signal": _determine_upgrade_signal(report),
        "recommendations": _generate_recommendations(report),
        "_raw_report": report,
    }


def build_steps(python: str = sys.executable, github_output: bool = False) -> list[Step]:
    ruff_args = ("ruff", "check", ".")
    if github_output:
        ruff_args = ("ruff", "check", "--output-format=github", ".")

    return [
        Step("Ruff Python lint", ruff_args),
        Step(
            "Validate SKILL.md version bumps (diff scope)",
            (python, "scripts/validate_skills_frontmatter.py", "--git-diff", "HEAD"),
        ),
        # Every plain gate comes from assets/shared/validation_commands.yaml, the
        # same manifest CI and `make gates` consume. Adding a gate is one edit to
        # that file; it cannot be added to one surface and forgotten in another.
        Step(
            "Manifest gates",
            (python, "scripts/run_gates.py", "--set", "local"),
        ),
        Step(
            "GCL runner smoke test",
            (
                python,
                "scripts/gcl_runner.py",
                "run",
                "--skill",
                "qcloud-well-architected-review",
                "--request",
                "CI smoke test",
                "--command",
                "tccli cvm DescribeInstances --Limit 1",
                "--max-iter",
                "1",
                "--structural-critic-only",
            ),
            needs_tccli_stub=True,
        ),
        Step("GCL trace aggregate", (python, "scripts/gcl_trace_aggregate.py", "--since-hours", "168")),
        Step(
            "Script unit tests (pytest — collects both naming conventions)",
            (python, "-m", "pytest", "scripts", "-q"),
            hermetic_pytest=True,
        ),
    ]


def run_step(root: Path, step: Step) -> int:
    print(f"\n==> {step.name}")
    print("$ " + shlex.join(step.argv))

    def _run(env: dict[str, str] | None) -> int:
        if step.hermetic_pytest:
            env = dict(env or os.environ)
            env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
            env.pop("PYTEST_PLUGINS", None)
        return subprocess.run(step.argv, cwd=root, env=env, check=False).returncode

    if not step.needs_tccli_stub:
        return _run(None)
    with tccli_stub_env() as stub_env:
        return _run(stub_env)


def run_eval_queries(root: Path, python: str = sys.executable) -> int:
    """Validate eval_queries.json coverage; skip gracefully if script absent (L10)."""
    script = root / "scripts" / "validate_eval_queries.py"
    if not script.exists():
        print(f"$ scripts/validate_eval_queries.py — SKIPPED (not found yet at {script})")
        return 0
    argv = (python, "scripts/validate_eval_queries.py")
    print(f"$ {shlex.join(argv)}")
    return subprocess.run(argv, cwd=root, check=False).returncode


def run_affected_skills(root: Path, python: str = sys.executable) -> None:
    """Informational: print qcloud-*-ops skill names touched by the current diff.

    Runs ci_affected_skills.py in its git-diff aware mode (--from-git). It is a
    signal, not a hard gate — failures are reported but never fail the suite.
    """
    script = root / "scripts" / "ci_affected_skills.py"
    if not script.exists():
        print(f"$ scripts/ci_affected_skills.py — SKIPPED (not found at {script})")
        return
    argv = (python, "scripts/ci_affected_skills.py", "--from-git")
    print(f"$ {shlex.join(argv)}")
    result = subprocess.run(argv, cwd=root, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        print(
            "note: ci_affected_skills.py failed — informational, not a gate",
            file=sys.stderr,
        )
        return
    affected = result.stdout.strip()
    if affected:
        print("affected qcloud-*-ops skills in diff:")
        for line in affected.splitlines():
            print(f"  - {line}")
    else:
        print("no qcloud-*-ops skills affected in diff (informational)")


DOCS_URL = "https://github.com/buhaiqing/qcloud-skills"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=(
            f"Docs: {DOCS_URL} (see README.md and docs/gcl-spec.md for the "
            "gate contract)"
        ),
    )
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--list", action="store_true", help="Print commands without running them")
    parser.add_argument(
        "--github-output",
        action="store_true",
        help="Use GitHub annotation output for Ruff, matching CI output formatting",
    )
    return parser


def _print_quality_summary(result: dict[str, Any]) -> None:
    """Print quality score summary in a readable format."""
    print("\n==> Skill Quality Score")
    print(f"quality_score: {result['quality_score']}")
    print(f"upgrade_signal: {result['upgrade_signal']}")
    if result["recommendations"]:
        print("recommendations:")
        for rec in result["recommendations"]:
            print(f"  - {rec}")
    else:
        print("recommendations: []")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = args.root.resolve()
    steps = build_steps(github_output=args.github_output)

    if args.list:
        for step in steps:
            print(f"{step.name}: {shlex.join(step.argv)}")
        return 0

    for step in steps:
        rc = run_step(root, step)
        if rc != 0:
            print(f"\nFAILED: {step.name} exited with {rc}", file=sys.stderr)
            return rc

    rc = run_eval_queries(root)
    if rc != 0:
        print(f"\nFAILED: eval_queries coverage exited with {rc}", file=sys.stderr)
        return rc
    run_affected_skills(root)

    quality_result = run_quality_score(root)
    _print_quality_summary(quality_result)

    if quality_result["upgrade_signal"] == "critical":
        # Warn-only, matching CI: the workflow's "Skill quality score" step is
        # `continue-on-error: true` and documents itself as "signal only". This
        # step derives from machine-local audit-results/ traces, so on a fresh
        # clone (3 committed gcl-trace files, 1 skill, 1 upgrade signal) the ratio
        # is 1.0 → "critical" → the whole suite exited 1 for every developer while
        # CI stayed green. A gate that can never pass is a false guarantee; the
        # signal is still printed, and it no longer pretends to be a gate.
        print(
            "\nWARNING: Critical upgrade signal detected (informational, mirrors CI)",
            file=sys.stderr,
        )

    # FinOps cost gate (warn-only v1): surface GCL budget breaches without
    # blocking local validation. Only runs when traces exist; missing
    # dashboard or zero traces skips silently.
    dashboard = root / "scripts" / "cost_dashboard.py"
    if dashboard.exists() and list(root.glob("audit-results/gcl-trace-*.json")):
        try:
            cost_rc = subprocess.run(
                [sys.executable, str(dashboard), "--strict"],
                cwd=root, capture_output=True, text=True, check=False, timeout=120,
            ).returncode
            if cost_rc != 0:
                print("\nWARNING: GCL cost budget exceeded (warn-only; see cost_dashboard --strict)", file=sys.stderr)
        except Exception as e:  # noqa: BLE001 — cost gate must never block validation
            print(f"\nWARNING: cost gate skipped ({e})", file=sys.stderr)

    # Harness Evidence gates (additive — does not alter existing gates)
    ev_files = sorted(set(glob.glob(str(root / "audit-results" / "evidence-*.json"))) | set(glob.glob(str(root / "audit-results" / "evidence-*.jsonl"))))
    if ev_files:
        rc = subprocess.run(
            [sys.executable, str(root / "scripts" / "aggregate_kpi.py"), *ev_files],
            capture_output=True, text=True,
        check=False).returncode
        if rc != 0:
            print("FAIL: KPI targets unmet (see aggregate_kpi output)", file=sys.stderr)
            return 1

        # Evidence freshness + record floor gate. Thresholds come from the shared
        # thresholds file; the rule itself stays in the single authoritative
        # validator (validate_evidence_schema.py) rather than being re-implemented.
        # The thresholds file is repo policy, so it is resolved from the tree
        # being validated first and falls back to this script's own repo (a
        # temp-root run that stages no policy file still grades against the
        # shipped policy instead of silently skipping the gate).
        thresholds_path = root / "assets" / "shared" / "thresholds.json"
        if not thresholds_path.is_file():
            thresholds_path = (
                Path(__file__).resolve().parents[1] / "assets" / "shared" / "thresholds.json"
            )
        if not thresholds_path.is_file():
            print(
                "FAIL: missing thresholds file (looked for "
                f"{root / 'assets' / 'shared' / 'thresholds.json'})",
                file=sys.stderr,
            )
            return 1
        try:
            thresholds = json.loads(thresholds_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            print(f"FAIL: unreadable thresholds file {thresholds_path}: {exc}", file=sys.stderr)
            return 1
        missing = [k for k in ("evidence_min_records", "evidence_max_age_days") if k not in thresholds]
        if missing:
            print(
                f"FAIL: thresholds file {thresholds_path} is missing {', '.join(missing)}",
                file=sys.stderr,
            )
            return 1
        min_records = thresholds["evidence_min_records"]
        max_age_days = thresholds["evidence_max_age_days"]
        ev_argv = [
            sys.executable,
            str(root / "scripts" / "validate_evidence_schema.py"),
            "--min-records",
            str(min_records),
            "--max-age-days",
            str(max_age_days),
            *ev_files,
        ]
        result = subprocess.run(ev_argv, capture_output=True, text=True, check=False)
        if result.returncode != 0:
            print(result.stdout, end="")
            print(result.stderr, end="", file=sys.stderr)
            print(
                "FAIL: evidence freshness/floor gate failed "
                f"(min-records={min_records}, max-age-days={max_age_days})",
                file=sys.stderr,
            )
            return result.returncode
        print(
            f"PASS: evidence freshness/floor gate — {result.stdout.strip()}"
        )
    else:
        print("$ evidence freshness/floor gate — SKIPPED (no audit-results/evidence-*.json* files)")

    print("\nOK: local validation suite passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())