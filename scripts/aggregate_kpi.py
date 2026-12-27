#!/usr/bin/env python3
"""Aggregate harness evidence KPIs and gate against targets.

Loads one or more evidence JSON files, aggregates KPIs, prints a JSON report
to stdout, and exits 1 if any target is unmet (0 otherwise). No argv -> usage
to stderr, exit 2.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

TARGETS = {"leak": 0, "destructive_coverage": 1.0, "provenance": 1.0, "mixing": 0.0}


def _p95(values: list[float]) -> float | None:
    """p95 of a non-empty list, or None when there is nothing to measure."""
    if not values:
        return None
    return sorted(values)[max(0, int(0.95 * len(values)) - 1)]


def _task_cost(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Task-cost 4-tuple: tokens / requests / wall_clock_ms / human_interventions.

    Only real fields are aggregated — a missing field stays ``null`` instead of
    being fabricated as 0, so "not measured" never reads as "free". Each sum
    carries the record count it covered (``*_records``) so a partial sum over a
    mixed-vintage set is never mistaken for a total.
    """
    def _num(value: Any) -> float | None:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        return value

    buckets: dict[str, list[float]] = {
        "tokens": [], "requests": [], "wall_clock_ms": [], "human_interventions": [],
    }
    total = 0
    for r in records:
        if not isinstance(r, dict):
            continue
        total += 1
        cost = r.get("cost")
        if not isinstance(cost, dict):
            continue
        for key, bucket in buckets.items():
            value = _num(cost.get(key))
            if value is not None:
                bucket.append(value)
    return {
        "records": total,
        "tokens": sum(buckets["tokens"]) if buckets["tokens"] else None,
        "requests": sum(buckets["requests"]) if buckets["requests"] else None,
        "wall_clock_ms": sum(buckets["wall_clock_ms"]) if buckets["wall_clock_ms"] else None,
        "wall_clock_ms_p95": _p95(buckets["wall_clock_ms"]),
        "human_interventions": (
            sum(buckets["human_interventions"]) if buckets["human_interventions"] else None
        ),
        "requests_records": len(buckets["requests"]),
        "wall_clock_ms_records": len(buckets["wall_clock_ms"]),
        "human_interventions_records": len(buckets["human_interventions"]),
    }


def aggregate(records: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(records)
    if n == 0:
        return {
            "kpi": {
                "leak": 0,
                "destructive_coverage": 1.0,
                "provenance": 1.0,
                "mixing": 0.0,
                "p95_ms": 0,
            },
            "records": 0,
            "task_cost": _task_cost(records),
        }
    # Malformed records (missing required keys) must not crash the whole gate,
    # but they must still FAIL it — count them as leakers with no provenance.
    KNOWN_SOURCES = {"gcl_runner", "sandbox_e2e", "ci"}
    leak = 0
    dest = []
    prov_hits = 0
    mixing = 0
    wall = []
    for r in records:
        if not isinstance(r, dict):
            leak += 1
            continue
        safety = r.get("safety") or {}
        if not safety.get("leak_checked", False):
            leak += 1
        if safety.get("destructive"):
            dest.append(r)
        prov = r.get("provenance")
        if isinstance(prov, dict) and prov.get("source") in KNOWN_SOURCES:
            prov_hits += 1
        if r.get("phase") == "self-test" and isinstance(prov, dict) and prov.get("source") == "production":
            mixing += 1
        budgets = r.get("budgets") or {}
        if isinstance(budgets.get("wall_clock_ms"), (int, float)):
            wall.append(budgets["wall_clock_ms"])
    dest_cov = (sum(1 for r in dest if (r.get("safety") or {}).get("token_bound")) / len(dest)) if dest else 1.0
    prov = prov_hits / n
    p95 = sorted(wall)[max(0, int(0.95 * len(wall)) - 1)] if wall else 0
    return {
        "kpi": {
            "leak": leak,
            "destructive_coverage": dest_cov,
            "provenance": prov,
            "mixing": mixing,
            "p95_ms": p95,
        },
        "records": n,
        "task_cost": _task_cost(records),
    }


def _load_records(paths: list[str]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for p in paths:
        path = Path(p)
        text = path.read_text(encoding="utf-8")
        # JSONL: one record per line (evidence_kernel stream). Also accept a
        # .jsonl path whose content is a single JSON value as a defensive case.
        if path.suffix == ".jsonl" or path.name.endswith(".jsonl"):
            for lineno, line in enumerate(text.splitlines(), 1):
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError as exc:
                    # Fall back to whole-file JSON for a single-value .jsonl edge case.
                    if lineno == 1:
                        try:
                            obj = json.loads(text)
                        except json.JSONDecodeError:
                            raise ValueError(f"{path}:{lineno}: cannot parse JSONL ({exc})") from exc
                        if isinstance(obj, list):
                            records.extend(obj)
                        else:
                            records.append(obj)
                        break
                    raise ValueError(f"{path}:{lineno}: cannot parse JSONL ({exc})") from exc
                if isinstance(obj, list):
                    records.extend(obj)
                else:
                    records.append(obj)
            continue
        data = json.loads(text)
        if isinstance(data, list):
            records.extend(data)
        else:
            records.append(data)
    return records


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if not args:
        print("usage: aggregate_kpi.py <evidence.json|evidence.jsonl> [...]", file=sys.stderr)
        return 2

    records = _load_records(args)
    if not records:
        print("FAIL: no evidence records loaded (empty evidence is a gap, not a pass)", file=sys.stderr)
        return 1
    report = aggregate(records)
    print(json.dumps(report, indent=2))

    k = report["kpi"]
    if (
        k["leak"] > TARGETS["leak"]
        or k["destructive_coverage"] < TARGETS["destructive_coverage"]
        or k["provenance"] < TARGETS["provenance"]
        or k["mixing"] > TARGETS["mixing"]
    ):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
