#!/usr/bin/env python3
"""Evidence Kernel: PreFlight gate + PostRecord persistence.

Stdlib-only. Every skill run emits one EvidenceRecord (validated by
validate_evidence_schema.py). This module provides:
  - preflight(): gate before execution (destructive op requires a token)
  - post_record(): persist an EvidenceRecord under audit-results/
  - plan_hash() / is_destructive() / mask_trace(): helpers

Local-path policy (H-11): evidence is written under ``audit-results/`` (gitignored,
machine-local). Reproducibility comes from committed fixtures and schema/gate tests,
not from local evidence files. ``post_record`` applies bounded multi-generation
rotation so local evidence cannot grow without bound.
"""
from __future__ import annotations

import functools
import hashlib
import json
import re
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "audit-results"

# Bounded local evidence rotation (H-11). Rotated `.jsonl.N` archives stay under
# audit-results/ (gitignored) and are not committed KPI fixtures; CI grades
# committed fixtures via GATE_EVIDENCE_GLOB.
EVIDENCE_MAX_BYTES = 5 * 1024 * 1024
EVIDENCE_KEEP_GENERATIONS = 3

# The value is usually separated from the key by quotes, colons, `=` or spaces
# (`--secretKey abc`, `"secretKey": "abc"`); requiring it to be concatenated
# meant those forms were never redacted.
SENSITIVE_KEY_RE = re.compile(
    r'((?:AKID|secretId|secretKey)["\s:=]*)([A-Za-z0-9_\-]{8,})', re.IGNORECASE
)
SECRET_VAL_RE = re.compile(r"(TENCENTCLOUD_SECRET_KEY=)[A-Za-z0-9_-]+")

# Canonical destructive-verb set AND matching rule live in harness_safety
# (Phase 3 owner); reuse both so the two detection paths can never drift.
from harness_safety import VERBS as DESTRUCTIVE_VERBS  # noqa: F401  re-export for callers
from harness_safety import is_destructive as _harness_is_destructive


def plan_hash(plan_text: str) -> str:
    return hashlib.sha256(plan_text.encode()).hexdigest()[:16]


def is_destructive(plan_text: str) -> bool:
    return _harness_is_destructive(plan_text)


def preflight(plan_text: str, human_token: str | None) -> dict:
    destructive = is_destructive(plan_text)
    decision = {"destructive": destructive, "allowed": True, "reason": ""}
    import os as _os
    decision["context_scope"] = {
        "region": _os.environ.get("TENCENTCLOUD_REGION"),
        "tenant": _os.environ.get("QCLOUD_TENANT"),
        "env": _os.environ.get("QCLOUD_ENV", "default"),
    }
    try:
        from hitl_approval import classify_action
        tier = classify_action(plan_text, "high" if destructive else "info")
        decision["approval_tier"] = tier.value
    except Exception:  # noqa: BLE001
        decision["approval_tier"] = "auto"
    if destructive and not human_token:
        decision["allowed"] = False
        decision["reason"] = "destructive op requires human-issued confirmation token"
        if decision.get("approval_tier") == "auto":
            decision["approval_tier"] = "human_review"
    return decision


def mask_trace(trace: dict) -> dict:
    """Redact obvious secret patterns (KPI#1). Returns a sanitized copy."""
    text = json.dumps(trace, ensure_ascii=False)
    text = SENSITIVE_KEY_RE.sub(r"\1<masked>", text)
    text = SECRET_VAL_RE.sub(r"\1<masked>", text)
    return json.loads(text)


def _rotate_evidence(out: Path) -> None:
    """Rotate ``out`` into bounded ``.N`` generations (1 = newest archive).

    Shift order: delete oldest (> ``EVIDENCE_KEEP_GENERATIONS``), then
    ``.N-1 -> .N`` ... ``.1 -> .2``, finally ``base -> .1``. Deterministic and
    never overwrites an existing generation outside retention. OSError is
    allowed to propagate to the caller, which treats rotation as best-effort.
    """
    keep = max(1, int(EVIDENCE_KEEP_GENERATIONS))
    oldest = out.with_name(out.name + f".{keep}")
    if oldest.exists():
        oldest.unlink()
    for n in range(keep - 1, 0, -1):
        src = out.with_name(out.name + f".{n}")
        if src.exists():
            src.replace(out.with_name(out.name + f".{n + 1}"))
    out.replace(out.with_name(out.name + ".1"))


def post_record(record: dict, span_id: str | None = None) -> Path:
    """Persist an EvidenceRecord under audit-results/.

    ``span_id`` is the Phase 1.4 cross-system join key: when supplied it is
    recorded in the Evidence JSON so downstream queries can walk from a
    destructive-op audit back to the TraceSpan that caused it. Optional for
    backward compatibility with existing callers that don't pass it.

    Multiple calls with the same ``run_id`` are appended to the same JSONL file
    (one JSON object per line). This makes the record idempotent for retry
    scenarios where the same run emits evidence multiple times.

    Rotation (local-only, H-11): before appending, if the base file exceeds
    ``EVIDENCE_MAX_BYTES`` it is shifted into bounded ``.N`` generations
    (``EVIDENCE_KEEP_GENERATIONS``). Rotation starts a fresh lineage chain in the
    new base file; rotated archives remain under ``audit-results/`` (gitignored)
    and are not committed KPI fixtures.
    """
    if span_id is not None:
        record = {**record, "span_id": span_id}
    AUDIT.mkdir(parents=True, exist_ok=True)
    out = AUDIT / f"evidence-{record['run_id']}.jsonl"
    # Rotation: keep individual evidence files bounded. Rotate before reading
    # prev_hash so a rotated-away base starts a fresh lineage chain.
    if out.exists():
        try:
            if out.stat().st_size > EVIDENCE_MAX_BYTES:
                _rotate_evidence(out)
        except OSError:
            pass
    # Lineage: chain records via sha256 of the previous line (tamper evidence).
    prev_hash = None
    if out.exists() and out.stat().st_size > 0:
        try:
            with out.open("rb") as f:
                size = f.seek(0, 2) or f.tell()
                chunk_size = min(size, 4096)
                f.seek(size - chunk_size)
                tail = f.read().decode("utf-8", errors="replace")
            lines = [ln for ln in tail.splitlines() if ln.strip()]
            if lines:
                prev_hash = hashlib.sha256(lines[-1].encode("utf-8")).hexdigest()[:16]
        except (OSError, ValueError):
            prev_hash = None
    if prev_hash is not None:
        record = {**record, "prev_hash": prev_hash}
    masked = mask_trace(record)
    with out.open("a", encoding="utf-8") as f:
        f.write(json.dumps(masked, ensure_ascii=False) + "\n")
    return out


def with_timeout(fn, seconds: float):
    """Run an in-process generator fn; raise TimeoutError if it exceeds seconds.

    For GCL subprocess workers use run_command(timeout=...) in gcl_runner.py;
    this helper covers in-process generator functions.
    """
    @functools.wraps(fn)
    def _wrapped():
        result: dict = {}
        def _run():
            try:
                result["v"] = fn()
            except (ImportError, OSError, ValueError, KeyError, AttributeError, TypeError) as e:
                result["exc"] = e
        t = threading.Thread(target=_run)
        t.start()
        t.join(seconds)
        if t.is_alive():
            raise TimeoutError(f"exceeded {seconds}s")
        if "exc" in result:
            raise result["exc"]
        return result.get("v")
    return _wrapped()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(plan_hash(Path(sys.argv[1]).read_text()))
