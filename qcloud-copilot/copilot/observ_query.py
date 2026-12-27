from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

logger = logging.getLogger(__name__)

METRICS_JSONL = Path.cwd() / ".runtime" / "metrics" / "metrics.jsonl"
LEGACY_HEALTH_JSONL = Path.cwd() / ".runtime" / "health" / "skill-metrics.jsonl"


def _load_records() -> list[dict]:
    """Read structured metric stream, falling back to legacy health jsonl."""
    records: list[dict] = []
    if METRICS_JSONL.exists():
        with METRICS_JSONL.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    records.append(json.loads(line))
    if not records and LEGACY_HEALTH_JSONL.exists():
        with LEGACY_HEALTH_JSONL.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    e = json.loads(line)
                    records.append(
                        {
                            "kind": "span",
                            "run_id": e.get("trace_id"),
                            "step_id": e.get("skill"),
                            "status": "success" if e.get("status") == "ok" else "fail",
                            "duration_ms": e.get("duration_ms", 0),
                            "error_code": e.get("error_code"),
                            "ts": e.get("ts"),
                        }
                    )
    return records


def _within_days(ts: str | None, days: int) -> bool:
    if not ts:
        return True
    try:
        dt = datetime.fromisoformat(ts)
    except ValueError:
        return True
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt >= datetime.now(UTC) - timedelta(days=days)


def skill_success_rate(skill: str, days: int = 7, by_skill: bool = False) -> float:
    """Success rate for a step (per-step_id, default) or the whole copilot skill.

    `by_skill=False` (default) matches on `step_id` for per-step breakdowns —
    this is the primary use case for the query API. `by_skill=True` returns the
    global copilot success ratio (every success belongs to qcloud-copilot per spec).
    """
    spans = [
        r for r in _load_records() if r.get("kind") == "span" and _within_days(r.get("ts"), days)
    ]
    if by_skill:
        if not spans:
            return 0.0
        ok = sum(1 for r in spans if r.get("status") == "success")
        return ok / len(spans)
    matched = [r for r in spans if r.get("step_id") == skill]
    if not matched:
        return 0.0
    ok = sum(1 for r in matched if r.get("status") == "success")
    return ok / len(matched)


def p_latency(op: str, p: int = 99, days: int = 7) -> int:
    durations = [
        int(r["duration_ms"])
        for r in _load_records()
        if r.get("kind") == "span"
        and r.get("step_id") == op
        and r.get("duration_ms")
        and _within_days(r.get("ts"), days)
    ]
    if not durations:
        return 0
    durations.sort()
    # nearest-rank percentile
    rank = max(0, min(len(durations) - 1, (p * len(durations) + 99) // 100 - 1))
    return durations[rank]


def gate_decision_rate(gate: str) -> dict[str, float]:
    gates = [r for r in _load_records() if r.get("kind") == "gate" and r.get("gate") == gate]
    if not gates:
        return {}
    total = len(gates)
    rates: dict[str, float] = {}
    for r in gates:
        decision = r.get("decision", "unknown")
        rates[decision] = rates.get(decision, 0.0) + 1.0 / total
    return rates


def feedback_adoption_rate(days: int = 7) -> dict[str, float]:
    """Adoption/override rate from the EVO-1 user-feedback counters.

    Consumes the ``copilot_user_adopt`` / ``copilot_report_override`` metric
    counters emitted by ``CopilotEngine.record_feedback``, so the evolution loop
    can gauge whether delivered reports are adopted or overridden in practice.
    """
    adopt = override = 0
    for r in _load_records():
        if r.get("kind") != "metric" or not _within_days(r.get("ts"), days):
            continue
        if r.get("name") == "copilot_user_adopt":
            adopt += 1
        elif r.get("name") == "copilot_report_override":
            override += 1
    total = adopt + override
    if total == 0:
        return {"adopt_rate": 0.0, "override_rate": 0.0, "n": 0}
    return {
        "adopt_rate": round(adopt / total, 4),
        "override_rate": round(override / total, 4),
        "n": total,
    }


def top_failed_operations(days: int = 7, limit: int = 10) -> list[tuple[str, int]]:
    counts: dict[str, int] = {}
    for r in _load_records():
        # Only count step-execution failures; gate rejections (source="gate") are
        # copilot-scoped rejections, not per-step failures (Critic A major fix).
        if (
            r.get("kind") == "span"
            and r.get("status") == "fail"
            and r.get("source", "step") == "step"
            and _within_days(r.get("ts"), days)
        ):
            op = r.get("step_id") or "unknown"
            counts[op] = counts.get(op, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return ranked[:limit]



def read_audit_records(
    run_id: str,
    *,
    runtime_root: Path | None = None,
) -> list[dict]:
    """Read audit records for a run_id: current `_index.jsonl` + legacy `step-*.json`.

    Current records live at <runtime_root>/.runtime/gcl/copilot/audit/<run_id>/_index.jsonl
    (one JSON line per step). Legacy per-step files (`step-*.json`) are still read
    for backward compatibility with records written before the JSONL switch.
    Returns list of decoded record dicts in arbitrary order.
    """
    base = (runtime_root or Path.cwd()) / ".runtime" / "gcl" / "copilot" / "audit" / run_id
    if not base.exists():
        return []
    out: list[dict] = []
    index_path = base / "_index.jsonl"
    if index_path.exists():
        for lineno, line in enumerate(index_path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                out.append(json.loads(line))
            except ValueError:
                logger.warning(
                    "skipping malformed audit line run_id=%s line_no=%d", run_id, lineno,
                    exc_info=True,
                )
                continue
    for f in sorted(base.glob("step-*.json")):
        try:
            out.append(json.loads(f.read_text(encoding="utf-8")))
        except Exception:  # noqa: BLE001, S112 - skip malformed step files silently
            continue
    return out
