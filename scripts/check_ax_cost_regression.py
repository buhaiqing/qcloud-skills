#!/usr/bin/env python3
"""Cost + quality regression gate over recorded dynamic AX measurements.

Two failure kinds, both blocking (K4.1 cost regression gate, M5.2 quality gate):

  quality : an arm's mean graded quality dropped below the frozen baseline by
            more than `ax_quality_regression_tolerance` (absolute, on the
            matched-criteria count), or success rate dropped by more than
            `ax_success_regression_tolerance`.
  cost    : an arm's mean total tokens (in + out + cache) grew above the
            frozen baseline by more than `ax_cost_regression_tolerance_ratio`.

Also enforces the two K4 sub-contracts on the measurement itself:
  - K4.2 minimal viable model/harness: an arm using the cheaper model exists
    and meets the same quality bar (the cheapest passing configuration is
    named, not "always use the largest model");
  - K4.3 composition tax: an arm that bundles two extensions exists, so the
    per-extension delta is not the only number reported.

Reads recorded arms.json (deterministic, no live agent runs — the CI gate
grades data already on disk; a fresh measurement is taken by
`python3 scripts/ax_dynamic_eval.py`).

Usage:
  python3 scripts/check_ax_cost_regression.py
  python3 scripts/check_ax_cost_regression.py --arms <arms.json> --baseline <baseline.json>
  python3 scripts/check_ax_cost_regression.py --self-test

Exit: 0 clean, 1 regression detected, 2 missing/malformed input or thresholds.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs/superpowers/audits/2026-12-27-ax-dynamic"
THRESHOLDS = ROOT / "assets/shared/thresholds.json"

QUALITY_TOLERANCE_KEY = "ax_quality_regression_tolerance"
SUCCESS_TOLERANCE_KEY = "ax_success_regression_tolerance"
COST_RATIO_KEY = "ax_cost_regression_tolerance_ratio"
MINIMAL_MODEL_ARM = "M-minimal"
COMPOSITION_ARM = "C-combo"


class InputError(RuntimeError):
    """Missing or malformed input: exit code 2, not a regression verdict."""


def load_json(path: Path, what: str) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise InputError(f"{what} not found: {path}") from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise InputError(f"{what} unreadable/malformed: {path}: {exc}") from exc


# Defaults used when a thresholds.json predates these keys (this gate is the
# only consumer, so it must not force every other gate's fixtures to carry them).
DEFAULTS = {"quality": 0.1, "success": 0.1, "cost_ratio": 0.25}


def load_thresholds(path: Path = THRESHOLDS) -> dict[str, float]:
    cfg = load_json(path, "thresholds")
    out = dict(DEFAULTS)
    for key, name in ((QUALITY_TOLERANCE_KEY, "quality"),
                      (SUCCESS_TOLERANCE_KEY, "success"),
                      (COST_RATIO_KEY, "cost_ratio")):
        value = cfg.get(key)
        if value is None:
            continue
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise InputError(f"{path}: {key} must be a number, got {type(value).__name__}")
        out[name] = float(value)
    return out


def _arms_by_name(doc: dict[str, Any]) -> dict[str, dict[str, Any]]:
    arms = doc.get("arms")
    if not isinstance(arms, list):
        raise InputError("arms.json: 'arms' list missing")
    out: dict[str, dict[str, Any]] = {}
    for arm in arms:
        name = arm.get("name")
        summary = arm.get("summary")
        if not name or not isinstance(summary, dict):
            raise InputError("arms.json: arm entry needs 'name' and 'summary'")
        out[name] = summary
    return out


def _mean_total_tokens(summary: dict[str, Any]) -> float | None:
    parts = [
        (summary.get(field) or {}).get("mean")
        for field in ("tokens_in", "tokens_out", "tokens_cache")
    ]
    if any(p is None for p in parts):
        return None
    return float(sum(parts))


def evaluate(candidate: dict[str, Any], baseline: dict[str, Any],
             tol: dict[str, float]) -> list[str]:
    """Return a list of blocking findings (empty = pass)."""
    cand = _arms_by_name(candidate)
    base = _arms_by_name(baseline)
    findings: list[str] = []

    for name, base_summary in base.items():
        if name not in cand:
            findings.append(f"{name}: arm missing from the candidate measurement")
            continue
        cur = cand[name]

        base_q = base_summary.get("quality_mean")
        cur_q = cur.get("quality_mean")
        if cur_q is not None and base_q is not None and cur_q < base_q - tol["quality"]:
            findings.append(
                f"{name}: quality regressed {base_q} -> {cur_q} "
                f"(tolerance {tol['quality']})"
            )

        base_s = base_summary.get("success_rate")
        cur_s = cur.get("success_rate")
        if cur_s is not None and base_s is not None and cur_s < base_s - tol["success"]:
            findings.append(
                f"{name}: success rate regressed {base_s} -> {cur_s} "
                f"(tolerance {tol['success']})"
            )

        base_cost = _mean_total_tokens(base_summary)
        cur_cost = _mean_total_tokens(cur)
        if base_cost is not None and cur_cost is not None and base_cost > 0:
            ratio = cur_cost / base_cost
            if ratio > 1 + tol["cost_ratio"]:
                findings.append(
                    f"{name}: mean tokens grew {ratio:.2f}x "
                    f"({base_cost:.0f} -> {cur_cost:.0f}, "
                    f"tolerance +{tol['cost_ratio']:.0%})"
                )

    # K4.2: a cheaper model/harness arm must exist and be viable.
    minimal = cand.get(MINIMAL_MODEL_ARM)
    if minimal is None:
        findings.append(f"K4.2: minimal viable arm {MINIMAL_MODEL_ARM!r} missing")
    else:
        base_q = (base.get(MINIMAL_MODEL_ARM) or {}).get("quality_mean")
        cur_q = minimal.get("quality_mean") or 0.0
        if base_q is not None and cur_q < base_q - tol["quality"]:
            findings.append(
                f"K4.2: minimal arm {MINIMAL_MODEL_ARM} no longer viable "
                f"({base_q} -> {cur_q})"
            )

    # K4.3: composition (two extensions together) must be measured.
    if COMPOSITION_ARM not in cand:
        findings.append(f"K4.3: composition arm {COMPOSITION_ARM!r} missing")
    return findings


def _self_test() -> int:
    """Prove the gate has teeth: baseline passes, mutations fail."""
    tol = {"quality": 0.1, "success": 0.1, "cost_ratio": 0.25}
    base = {"arms": [
        {"name": "A-skill", "summary": {
            "quality_mean": 5.0, "success_rate": 1.0,
            "tokens_in": {"mean": 100}, "tokens_out": {"mean": 50},
            "tokens_cache": {"mean": 1000}}},
        {"name": "C-combo", "summary": {
            "quality_mean": 4.0, "success_rate": 0.9,
            "tokens_in": {"mean": 120}, "tokens_out": {"mean": 60},
            "tokens_cache": {"mean": 1100}}},
    ]}
    base["arms"].append({"name": MINIMAL_MODEL_ARM, "summary": {
        "quality_mean": 4.5, "success_rate": 0.8,
        "tokens_in": {"mean": 90}, "tokens_out": {"mean": 40},
        "tokens_cache": {"mean": 800}}})
    if evaluate(base, base, tol):
        print("ERROR: baseline failed against itself")
        return 1

    import copy
    cost_bad = copy.deepcopy(base)
    cost_bad["arms"][0]["summary"]["tokens_in"]["mean"] = 400
    if not any("mean tokens grew" in f for f in evaluate(cost_bad, base, tol)):
        print("ERROR: cost regression not detected")
        return 1

    quality_bad = copy.deepcopy(base)
    quality_bad["arms"][0]["summary"]["quality_mean"] = 3.0
    if not any("quality regressed" in f for f in evaluate(quality_bad, base, tol)):
        print("ERROR: quality regression not detected")
        return 1

    missing_combo = copy.deepcopy(base)
    missing_combo["arms"] = [a for a in missing_combo["arms"]
                             if a["name"] != COMPOSITION_ARM]
    if not any("K4.3" in f for f in evaluate(missing_combo, base, tol)):
        print("ERROR: missing composition arm not detected")
        return 1

    print("OK: self-test passed (baseline clean; cost/quality/composition regressions detected)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arms", type=Path, default=DEFAULT_DIR / "arms.json")
    parser.add_argument("--baseline", type=Path, default=DEFAULT_DIR / "baseline.json")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)

    if args.self_test:
        return _self_test()

    try:
        tol = load_thresholds()
        candidate = load_json(args.arms, "arms")
        baseline = load_json(args.baseline, "baseline")
    except InputError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    findings = evaluate(candidate, baseline, tol)
    if findings:
        print(f"FAIL: {len(findings)} regression finding(s)")
        for line in findings:
            print(f"  - {line}")
        return 1
    print(f"OK: {len(baseline['arms'])} arms within tolerance (quality, success, cost, "
          f"minimal-viable, composition)")
    return 0


if __name__ == "__main__":
    sys.exit(main())