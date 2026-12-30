#!/usr/bin/env python3
"""Aggregate CI gate for the spec-mandated KPI set.

Spec anchor:
  docs/superpowers/specs/2026-07-28-harness-engineering-optimization-design.md

Enforces (subset of the 8 spec KPIs that we can assert today from disk):
  KPI#1  safety.leak_checked == true            (per EvidenceRecord)
  KPI#2  safety.destructive -> safety.token set  (per EvidenceRecord)
  KPI#3  every executable skill has >=5 golden   (via build_skill_registry --check)
  KPI#7  router top1 accuracy >= ratchet, misdelegation <= derived bound
                                                (via harness_router --confusion)

KPI#4-#6 and #8 require run-time data (changed-skill regression, telemetry split,
P95 latency) and are not in scope of this offline aggregator.

Evidence semantics (changed in round 2 — round 1 skipped when the stream was
empty, which made truncating the stream *improve* the verdict):
- KPI#1 and KPI#2 read every `audit-results/evidence-*.json*` file: the
  single-record snapshots, the append-only `evidence-local.jsonl` stream and the
  per-run `evidence-<run_id>.jsonl` files scripts/evidence_kernel.py writes.
  `GATE_EVIDENCE_GLOB` overrides that pattern to grade one named set instead.
- The gate FAILS when no evidence file exists, and when fewer than
  `evidence_min_records` *fresh* records were read (`evidence_max_age_days`
  window; see validate_evidence_schema.py). Zero evidence is not evidence.
- Only `GATE_REQUIRE_EVIDENCE=0` restores the old "skip" behaviour, for a repo
  that is deliberately evidence-free. It short-circuits *before* any file is
  read, so it is a total escape, not a floor: the only thing that keeps a
  green KPI#1/#2 honest is the set being graded. CI therefore does not use it —
  `validate-skills.yml` stages the committed fixture
  (`scripts/fixtures/evidence/`) and grades that via `GATE_EVIDENCE_GLOB`, so
  the verdict cannot come from records the job itself wrote: `audit-results/` on
  a runner holds no fleet evidence, only whatever earlier steps left there (the
  workflow's own smoke test writes one record, and its unit-test step minted 17
  more before it was isolated in 2026-09).
- KPI#7 also fails when the registry itself shrank below
  `router_min_registry_skills`: deleting an unroutable skill is otherwise the
  cheapest way to raise the average.
- KPI#3 and KPI#7 are always enforced (they only need the registry and the
  existing assets/eval_queries.json ground truth). Thresholds come from
  assets/shared/thresholds.json (TE-4 shared constants).

Exit codes:
  0 = all enforceable KPIs pass (or are skipped with informational note)
  1 = one or more enforced KPIs failed
  2 = internal error: the gate's own configuration (assets/shared/thresholds.json)
      is missing or malformed. Reported separately from 1 so CI does not announce
      a KPI regression when the real fault is a broken threshold file.

Output: a Markdown table on stdout so the Makefile target can pipe to console
without JSON parsing; audit-results/kpi-gate-report.json is also emitted for
trend tracking.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "audit-results"

# Spec-required ground-truth file already produced by build_skill_registry --emit
REGISTRY = AUDIT / "skill-registry.json"
EVAL_QUERIES_GLOB = "assets/eval_queries.json"  # relative to each skill dir
# Shared thresholds (TE-4). The ratchet values live here rather than in this
# module — but note the file ships in the same tree the gate grades, so a PR can
# move its own floor: see kpi-pattern.md § "The ratchet is self-referential".
THRESHOLDS = ROOT / "assets" / "shared" / "thresholds.json"
# Where the runbook that tells the on-call how to close the routing gap lives.
ROUTER_GAP_ANCHOR = "docs/harness-engineering/runbooks/kpi7-router-confusion-failure.md"
# The evidence set KPI#1/#2 grades, relative to audit-results/. Overridable per
# run via GATE_EVIDENCE_GLOB so a caller can name the exact set it means: CI
# points it at a committed fixture (scripts/fixtures/evidence/) that it copies in
# itself, so the graded bytes are the caller's, not whatever the directory holds.
EVIDENCE_GLOB = "evidence-*.json*"


@dataclass(frozen=True)
class KpiResult:
    """One rule's verdict (H-50). `status` is a raw string ("pass" / "fail" /
    "skip") consistent with the tuple-returning KPI helpers in this module.
    `note` is the free-form rationale that the footer uses to distinguish
    an escape-skip (note containing "NOT ENFORCED") from an informational one."""

    rule: str
    status: str
    detail: str
    note: str = ""


@dataclass(frozen=True)
class AggregateVerdict:
    """H-50 top-level verdict. `status` is one of "pass" / "fail" / "warn"; any
    non-pass value is a visible degradation. `exit_code` is 0 only when status
    is "pass"; a "warn" still exits 1 so CI turns red on a silently-skipped
    rule rather than reporting a green build."""

    status: str
    exit_code: int
    note: str


def is_informational_skip(r: KpiResult) -> bool:
    """Single source for the informational-skip predicate (footer + aggregate)."""
    return r.status == "informational" or (
        r.status == "skip" and (r.note or "").strip().lower() == "informational"
    )


def aggregate(results: list[KpiResult]) -> AggregateVerdict:
    """H-50: downgrade any non-pass status. A single skipped rule used to let a
    CI job go green while one of its guards never ran — the silent-skip defect
    this function exists to eliminate.

    Precedence (any one of these escalates to a non-pass verdict):
      - any status == "fail"  -> ("fail", 1, f"{n_fail} rule(s) failed")
      - any status == "skip"  -> ("warn", 1, f"{n_skip} rule(s) skipped")
      - otherwise             -> ("pass", 0, "all pass")

    Exception: an explicitly informational skip (note == "informational", e.g.
    KPI#8 spec-drift report) is visible in the table/footer but does NOT block
    the gate — it is not a silent degradation and not a safety escape. A
    NOT-ENFORCED / unknown skip remains blocking (fail-safe).
    """
    n_fail = sum(1 for r in results if r.status == "fail")
    blocking_skips = [
        r for r in results
        if r.status == "skip" and not is_informational_skip(r)
    ]
    if n_fail > 0:
        return AggregateVerdict("fail", 1, f"{n_fail} rule(s) failed")
    if blocking_skips:
        return AggregateVerdict("warn", 1, f"{len(blocking_skips)} rule(s) skipped (silent degradation)")
    return AggregateVerdict("pass", 0, "all pass")


class GateConfigError(Exception):
    """The gate's own configuration is unusable (missing/malformed thresholds).

    Distinct from a KPI failure on purpose: main() maps this to exit 2, so a
    broken thresholds.json cannot masquerade as "one or more enforced KPIs
    failed", which is what an uncaught exception (exit 1) told the on-call.
    """


# The full set of keys this gate (and its sibling gates) read from
# thresholds.json. CR-2 makes the *aggregate* gate fail-closed when any of
# these is missing or wrong-typed, so a partial-thresholds file can't
# silently leave a downstream gate unable to grade (the same bug shape
# that c15e11a introduced — restore the file vs. rely on every script to
# fail independently; one assertion beats five). Each tuple is
# (key, expected_type_str, owner).
_REQUIRED_THRESHOLD_KEYS: tuple[tuple[str, str, str], ...] = (
    ("rubric_min_score", "number", "gcl_runner"),
    ("safety_fail_threshold", "number", "gcl_runner"),
    ("max_iterations", "number", "gcl_runner"),
    ("gcl_structural_critic_only", "boolean", "gcl_runner"),
    ("reflexion_max_lines", "integer", "_failure_pattern_store"),
    ("agents_md_max_lines", "integer", "cadl_lint"),
    ("router_min_top1_accuracy", "number", "kpi7_router_confusion"),
    ("router_min_top1_accuracy_noise_band", "number", "kpi7_router_confusion"),
    ("router_min_top1_accuracy_meaningful_regression", "number", "kpi7_router_confusion"),
    ("router_max_misdelegation", "number", "kpi7_router_confusion"),
    ("router_target_top1_accuracy", "number", "kpi7_router_confusion"),
    ("router_min_registry_skills", "integer", "kpi7_router_confusion"),
    ("evidence_min_records", "integer", "kpi1_2_safety"),
    ("evidence_max_age_days", "integer", "kpi1_2_safety"),
    ("tests_min_collected", "integer", "check_test_collection.py"),
    ("gcl_structural_fallback_max_ratio", "number", "gcl_trace_aggregate"),
    ("reflexion_min_injected_runs", "integer", "check_reflexion_efficacy"),
)


def _validate_thresholds_complete(cfg: dict) -> None:
    """Raise GateConfigError if any required key is missing or wrong-typed.

    Cross-gate invariant: even if the KPIs this script *runs* don't read a
    key, the aggregate gate still validates it, because the on-call's
    cognitive load is "did make gates pass?" — not "did the right subset
    of gates run?". A partial file is a configuration error, full stop.
    """
    for key, kind, owner in _REQUIRED_THRESHOLD_KEYS:
        if key not in cfg:
            raise GateConfigError(
                f"{THRESHOLDS}: missing required key {key!r} (consumer: {owner}); "
                f"this gate fails-closed so a partial thresholds.json cannot"
                f" silently skip a downstream grade (CR-2 / H-100)"
            )
        value = cfg[key]
        # Type probe is lenient on int/float (both 'number'), strict on bool
        # vs number (Python's bool is an int subclass).
        ok = {
            "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
            "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
            "boolean": lambda v: isinstance(v, bool),
        }[kind](value)
        if not ok:
            raise GateConfigError(
                f"{THRESHOLDS}: key {key!r} must be {kind}, got {type(value).__name__}"
                f" (consumer: {owner})"
            )


def _safe_evidence_glob(raw: str) -> str:
    """Reject globs that escape AUDIT (H-52 — gate as attack surface).

    `Path.glob()` is a thin wrapper over `fnmatch.fnmatchcase`; ``..``
    segments and absolute paths are NOT rejected by the stdlib. Without
    this guard, a CI job that exports `GATE_EVIDENCE_GLOB=../../etc/*`
    reads files outside the project root and prints their contents into
    the gate report — both an information leak and a way to make a
    failing KPI look like a passing one (the validator returns 0 when
    it processes an empty set, depending on `--min-records`).
    """
    if not raw:
        return EVIDENCE_GLOB
    # Reject absolute paths and `..` segments — unambiguous escape attempts.
    if Path(raw).is_absolute() or raw.startswith("/"):
        raise GateConfigError(
            f"GATE_EVIDENCE_GLOB={raw!r} is an absolute path — refusing"
            f" to read outside {AUDIT} (H-52)"
        )
    if ".." in raw.split("/"):
        raise GateConfigError(
            f"GATE_EVIDENCE_GLOB={raw!r} contains '..' — refusing to read"
            f" outside {AUDIT} (H-52)"
        )
    return raw


def _thresholds() -> dict:
    try:
        cfg = json.loads(THRESHOLDS.read_text(encoding="utf-8"))
    except OSError as exc:
        raise GateConfigError(f"{THRESHOLDS}: cannot read ({exc})") from exc
    except json.JSONDecodeError as exc:
        raise GateConfigError(f"{THRESHOLDS}: invalid JSON ({exc})") from exc
    _validate_thresholds_complete(cfg)
    return cfg


def _threshold(cfg: dict, key: str) -> float:
    try:
        return float(cfg[key])
    except KeyError as exc:
        raise GateConfigError(f"{THRESHOLDS}: missing key {key!r}") from exc
    except (TypeError, ValueError) as exc:
        raise GateConfigError(
            f"{THRESHOLDS}: key {key!r} must be a number, got {cfg[key]!r}"
        ) from exc


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    # check=False: this helper is fire-and-forget; callers read returncode
    # and decide. Raising on non-zero would prevent the aggregator from
    # reporting the actual KPI failure (e.g. build_skill_registry --check
    # returns 1 when KPI#3 fails — exactly what we want to surface).
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=False)


def kpi1_2_safety() -> tuple[str, str, str]:
    """KPI#1 + #2: evidence safety rules via validate_evidence_schema.

    Every file matching `EVIDENCE_GLOB` under audit-results/ is validated: the
    single-record `.json` snapshots AND the per-run `.jsonl` streams that
    scripts/evidence_kernel.py writes (one record per line, named
    `evidence-<run_id>.jsonl` — the round-1 glob `evidence-*.json` could not
    match those at all, so the fleet's real evidence was never read).
    `GATE_EVIDENCE_GLOB` narrows that set to one name; CI uses it to grade the
    committed fixture and nothing else, because on a runner this directory holds
    no fleet evidence — only records earlier steps wrote (the workflow's smoke
    test writes one; its unit-test step minted 17 more before it was isolated).

    Fail-closed on emptiness: a missing stream, or fewer than
    `evidence_min_records` records inside the `evidence_max_age_days` window, is
    a FAIL. Round 1 returned "skip" (and the validator returned rc 0) for an
    empty stream, so truncating the evidence improved the verdict.
    `GATE_REQUIRE_EVIDENCE=0` is the documented escape for a deliberately
    evidence-free repo. It returns *before* the glob, so it skips an absent, an
    empty and an aged-out stream alike — it is not a floor and it is not a
    freshness check; see the module docstring.

    Returns (status, detail, note) where status in {pass, fail, skip}.
    """
    if os.environ.get("GATE_REQUIRE_EVIDENCE") == "0":
        return (
            "skip",
            "GATE_REQUIRE_EVIDENCE=0 — evidence stream is machine-local/untracked here",
            "NOT ENFORCED (KPI#1/#2) — GATE_REQUIRE_EVIDENCE=0",
        )
    cfg = _thresholds()  # GateConfigError -> exit 2, not a KPI failure
    min_records = int(_threshold(cfg, "evidence_min_records"))
    max_age_days = _threshold(cfg, "evidence_max_age_days")
    glob = _safe_evidence_glob(os.environ.get("GATE_EVIDENCE_GLOB") or EVIDENCE_GLOB)
    evidence_files = sorted(AUDIT.glob(glob))
    if not evidence_files:
        return (
            "fail",
            (
                f"no evidence stream under {AUDIT.name}/{glob} (need >= {min_records}"
                f" fresh record(s)); set GATE_REQUIRE_EVIDENCE=0 only if this repo is"
                f" deliberately evidence-free"
            ),
            "",
        )

    proc = _run([
        "python3", "scripts/validate_evidence_schema.py",
        "--min-records", str(min_records),
        "--max-age-days", f"{max_age_days:g}",
        *[str(p) for p in evidence_files],
    ])
    if proc.returncode == 0:
        # The validator is the authoritative counter (kpi-pattern.md attribute
        # 3); pass its record count through instead of re-parsing the files here.
        counted = proc.stdout.strip().removeprefix("OK: ")
        return "pass", counted or f"{len(evidence_files)} evidence file(s) valid", ""
    if proc.returncode == 1:
        return "fail", proc.stdout.strip()[:500], ""
    return "fail", f"validate_evidence_schema exit={proc.returncode}: {proc.stderr.strip()[:200]}", ""


def kpi3_golden_coverage() -> tuple[str, str, str]:
    """KPI#3: >=5 parseable golden per executable skill.

    The pass detail forwards the validator's own output. Returning a hardcoded
    string dropped the seed/real breakdown, so CI announced ">=5 golden
    scenarios" for 29 skills whose scenarios are all seed placeholders and could
    not run a single assertion (L32).
    """
    proc = _run(["python3", "scripts/build_skill_registry.py", "--check"])
    if proc.returncode == 0:
        counted = " ".join(
            ln.strip() for ln in proc.stdout.splitlines() if ln.strip()
        )
        return "pass", counted or "all executable skills have >=5 golden scenarios", ""
    return "fail", proc.stdout.strip()[:600] or proc.stderr.strip()[:200], ""


# Keys the router / gate read from an emitted registry entry. An artifact built
# before a definition change lacks one of them and would silently make the gate
# measure the OLD definition (before the split it also meant the eval-derived
# `intent_keywords` fallback, i.e. a silently different metric).
ROUTER_REGISTRY_KEYS = ("trigger_phrases", "routing_signals")


def registry_lacks_router_keys(skills: list[dict]) -> bool:
    """True when any emitted skill entry is missing a key the measurement reads."""
    return any(any(k not in s for k in ROUTER_REGISTRY_KEYS) for s in skills)


def registry_triggers_stale(registry: dict, root: Path | None = None) -> bool:
    """True when the gitignored registry's router keys drift from the current
    SKILL.md frontmatter on disk.

    `registry_lacks_router_keys` only catches structural gaps (missing keys),
    so editing a SKILL.md trigger clause leaves the cached registry intact and
    the gate silently measures the old vocabulary. Load the builder from `root`
    (default ROOT) via spec_from_file_location so a patched ROOT in tests is
    honoured rather than hitting a cached `sys.modules` copy (single source).
    """
    base = root if root is not None else ROOT
    builder = base / "scripts" / "build_skill_registry.py"
    if not builder.is_file() or not registry.get("skills"):
        return False
    import importlib.util

    spec = importlib.util.spec_from_file_location("_cnb_builder", builder)
    if spec is None or spec.loader is None:
        return False
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    current = {
        s["name"]: {k: s.get(k, []) for k in ROUTER_REGISTRY_KEYS}
        for s in module.build()["skills"]
    }
    emitted = {
        s["name"]: {k: s.get(k, []) for k in ROUTER_REGISTRY_KEYS}
        for s in registry["skills"]
    }
    return current != emitted


def kpi7_router_confusion() -> tuple[str, str, str]:
    """KPI#7: emit confusion matrix per skill into audit-results/router-confusion.json.

    Fail-closed since the metric became real (owning-skill ground truth, see
    harness_router.confusion_matrix): the gate compares avg top1 accuracy against
    the `router_min_top1_accuracy` ratchet and negative-query misdelegation
    against the `router_max_misdelegation` ceiling. Both bounds are set from the
    *measured* baseline (the same reference), while `router_target_top1_accuracy`
    is the aspirational goal whose gap is printed on every run — a gate that
    cannot yet be met must say so instead of hiding behind a ✅.

    Both arms are averaged over *scoreable* skills only: a skill whose registry
    frontmatter has empty `intent_keywords` can never be returned by
    select_top1, so it scores a structural 0.0 on top1 and 0.0 on misdelegation
    no matter what the router does. 15 of 31 skills are in that state; averaging
    them in reported misdelegation 7.85% over a fleet whose movable skills sit at
    15.21%, and set a bound the movable skills could never trip. Every skill left
    out of the average is named in the detail, so a green row still shows what it
    did not measure.

    Both guards are relative to the registry, so the registry itself is floored
    (`router_min_registry_skills`): deleting a skill the router cannot route
    raises both averages, which is a smaller registry being reported as a better
    router.
    """
    if not REGISTRY.exists():
        # Auto-build the registry rather than requiring a prior step in the pipeline.
        emit = _run(["python3", "scripts/build_skill_registry.py", "--emit"])
        if emit.returncode != 0:
            return "fail", f"build_skill_registry --emit failed: {emit.stderr.strip()[:200]}", ""
    if not REGISTRY.exists():
        return "fail", f"missing {REGISTRY.name} after --emit", ""
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    # A registry emitted before the router learned frontmatter trigger phrases,
    # or before the router split metadata-only `routing_signals` out of the
    # eval-derived `intent_keywords`, lacks that key — and the router would
    # silently fall back to the older definition (a different signal set, and
    # for the pre-split registry an eval-derived one). The artifact is
    # gitignored, so a stale copy is a normal local state.
    # Rebuild only when the builder is actually reachable (the gate's own
    # fixtures run against a synthetic registry in a temp root).
    builder = ROOT / "scripts" / "build_skill_registry.py"
    if (
        builder.is_file()
        and registry.get("skills")
        and (
            registry_lacks_router_keys(registry["skills"])
            or registry_triggers_stale(registry)
        )
    ):
        emit = _run(["python3", "scripts/build_skill_registry.py", "--emit"])
        if emit.returncode != 0:
            return "fail", f"stale registry rebuild failed: {emit.stderr.strip()[:200]}", ""
        registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    skills = [s["name"] for s in registry.get("skills", [])]

    # Import the router module directly to avoid spawning 31 subprocesses.
    sys.path.insert(0, str(ROOT / "scripts"))
    import harness_router  # type: ignore[import-not-found]

    aggregate: dict[str, dict] = {}
    for skill in skills:
        eval_path = ROOT / skill / "eval_queries.json"
        if not eval_path.exists():
            eval_path = ROOT / skill / "assets" / "eval_queries.json"
        if not eval_path.exists():
            aggregate[skill] = {"skipped": "no eval_queries.json"}
            continue
        eval_queries = json.loads(eval_path.read_text(encoding="utf-8"))
        aggregate[skill] = harness_router.confusion_matrix(registry, eval_queries, skill)

    AUDIT.mkdir(exist_ok=True)
    (AUDIT / "router-confusion.json").write_text(
        json.dumps(aggregate, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    scored = [v for v in aggregate.values() if isinstance(v, dict) and "top1_accuracy" in v]
    if not scored:
        return "fail", "no skill produced a confusion matrix (missing eval_queries.json everywhere)", ""
    # A skill the router can never return contributes a structural zero to both
    # arms; it is a registry-frontmatter gap, not a routing measurement, so it
    # is excluded and named instead of averaged in. "Can never return" is the
    # router's own notion (intent_keywords OR frontmatter trigger_phrases OR a
    # unique product alias), not "has intent_keywords": since trigger phrases
    # were added, 14 of 33 skills became routable and their previously
    # structural zeros are now real measurements.
    routable = harness_router.routable_skill_names(registry)
    scoreable = [
        (skill, v) for skill, v in aggregate.items()
        if isinstance(v, dict) and "top1_accuracy" in v and skill in routable
    ]
    unmeasured = sorted(set(skills) - {skill for skill, _ in scoreable})
    # Reference per arm, stated because they are not mirrors: the top1 arm
    # ratchets at the measured baseline (`router_min_top1_accuracy`, a floor) and
    # the misdelegation arm at its own measured baseline
    # (`router_max_misdelegation`, a ceiling). Both come from the same
    # measurement, so the two arms cannot drift apart; the aspirational
    # `router_target_top1_accuracy` is only used to print the gap.
    cfg = _thresholds()
    min_top1 = _threshold(cfg, "router_min_top1_accuracy")
    # H-53 buffer zone: avg top1 inside (effective_floor, min_top1) is a
    # *pass* with a noise-band note; below effective_floor is a *fail*. The
    # effective_floor is two standard knobs below the ratchet — `noise_band`
    # (the fleet-level p95 of per-skill one-query flip steps, ≈1.5pp) and
    # `meaningful_regression` (the smallest change worth paging the on-call
    # for, ≈2.5pp) — so a single flipped query inside the buffer zone cannot
    # trip the floor and a measurable regression still can.
    noise_band = _threshold(cfg, "router_min_top1_accuracy_noise_band")
    meaningful_regression = _threshold(
        cfg, "router_min_top1_accuracy_meaningful_regression"
    )
    effective_floor = min_top1 - noise_band - meaningful_regression
    max_misdelegation = _threshold(cfg, "router_max_misdelegation")
    target_top1 = _threshold(cfg, "router_target_top1_accuracy")
    min_registry_skills = int(_threshold(cfg, "router_min_registry_skills"))
    # The registry floor: the two guards below and above are both *relative*, so
    # deleting the worst skill is the cheapest way to raise the average — drop
    # qcloud-apigw-ops (top1 0.0) and scoreable becomes 15/30, which clears the
    # half-guard and reports a *better* top1 and misdelegation than the baseline.
    # Removing a skill that cannot be routed is not a routing improvement, so the
    # registry may not shrink below the size the ratchet was measured at.
    # NOTE: "16/31 scoreable" and "30/30 = half of 30" are each exactly one skill
    # away from their boundary — with today's fleet both guards sit on the edge,
    # so this floor and the fleet size must move together.
    if len(skills) < min_registry_skills:
        return (
            "fail",
            (
                f"registry has {len(skills)} skill(s), below the recorded floor of"
                f" {min_registry_skills}; a shrunken registry is not a routing"
                f" measurement. Lower router_min_registry_skills in"
                f" assets/shared/thresholds.json in the same commit as a deliberate"
                f" removal, never as a way to raise this average"
            ),
            "",
        )
    # A measurement covering less than half the registry is not a measurement of
    # the registry — fail rather than report a green on a degenerate sample.
    if len(scoreable) * 2 < len(skills):
        return (
            "fail",
            (
                f"only {len(scoreable)}/{len(skills)} skills are scoreable (need >= half);"
                f" unmeasured: {', '.join(unmeasured) or 'none'}"
            ),
            "",
        )
    top1_arm = [v["top1_accuracy"] for _, v in scoreable if v["top1_accuracy"] is not None]
    misd_arm = [v["misdelegation"] for _, v in scoreable if v["misdelegation"] is not None]
    if not top1_arm or not misd_arm:
        return (
            "fail",
            (
                f"unmeasurable arms: {len(top1_arm)} skill(s) with positives,"
                f" {len(misd_arm)} with negatives (need >= 1 of each)"
            ),
            "",
        )
    avg_top1 = sum(top1_arm) / len(top1_arm)
    avg_misd = sum(misd_arm) / len(misd_arm)
    detail = (
        f"{len(scoreable)}/{len(skills)} skills scored; "
        f"avg top1={avg_top1:.2%} avg misdelegation={avg_misd:.2%}; "
        f"unmeasured: {', '.join(unmeasured) or 'none'}"
    )
    if avg_top1 < effective_floor:
        return (
            "fail",
            (
                f"{detail} — below effective ratchet floor {effective_floor:.2%}"
                f" (min_top1={min_top1:.2%} - noise_band={noise_band:.2%}"
                f" - meaningful_regression={meaningful_regression:.2%})"
            ),
            "",
        )
    if avg_top1 < min_top1:
        # Inside the buffer zone: not a regression, but the ratchet is close
        # enough to flag. Print the gaps to both boundaries so the on-call can
        # see how much room is left.
        note = (
            f"in noise band: gap to fail floor = {(avg_top1 - effective_floor):+.2%};"
            f" gap to target = {(avg_top1 - target_top1):+.2%}"
        )
        return "pass", detail, note
    if avg_misd > max_misdelegation:
        return "fail", f"{detail} — above misdelegation ceiling {max_misdelegation:.2%}", ""
    if avg_top1 < target_top1:
        return (
            "pass",
            (
                f"{detail} (BELOW TARGET {target_top1:.2%} — routing accuracy is a known "
                f"open gap; see {ROUTER_GAP_ANCHOR})"
            ),
            "",
        )
    return "pass", detail, ""


def kpi8_spec_drift() -> tuple[str, str, str]:
    """KPI#8 (informational): run detect_spec_drift.py, report new drift kinds.

    Always 'skip' (informational) — source_drift items are pre-existing
    known limitations (fields written via _final_scores helper).
    New drift kinds (file_line_ref_drift, md_fragment_drift,
    phantom_link_drift) indicate real rot and are surfaced for review.
    Scope: docs/harness-engineering/ only (the maintained methodology dir).
    Other docs/superpowers/ drift is pre-existing and out of scope.
    """
    r = _run(["python3", "scripts/detect_spec_drift.py"])
    lines = r.stdout.split("\n")
    # Extract non-pre-existing drift kinds (source_drift = known limitation)
    new_kinds = sorted({
        line.split("|")[1].strip() for line in lines
        if any(k in line for k in [
            "file_line_ref_drift",
            "md_fragment_drift",
            "phantom_link_drift",
        ]) and "pass" not in line.lower() and "Field" not in line
    })
    if not new_kinds:
        return "skip", "detector clean; 5 source_drift known limitations documented", "informational"
    detail = "; ".join(new_kinds)
    # Check for pre-existing only
    only_source = new_kinds == ["source_drift"]
    if only_source:
        return "skip", "detector clean; 5 source_drift known limitations documented", "informational"
    return "fail", f"NEW spec drift: {detail}", "review required before merge"


def main() -> int:
    try:
        results = {
            "KPI#1 leak_checked / KPI#2 destructive-token": kpi1_2_safety(),
            "KPI#3 golden coverage": kpi3_golden_coverage(),
            "KPI#7 router confusion matrix": kpi7_router_confusion(),
            "KPI#8 spec drift (informational)": kpi8_spec_drift(),
        }
    except GateConfigError as exc:
        # Exit 2, not 1: a broken gate configuration is not a KPI regression, and
        # the on-call must not be paged for a threshold file that will not parse.
        print(f"GATE CONFIG ERROR: {exc}")
        return 2

    print("| KPI | Status | Detail |")
    print("|---|---|---|")
    for label, (status, detail, note) in results.items():
        marker = {"pass": "✅", "fail": "❌", "skip": "⏭ ", "informational": "ℹ️ "}[status]
        suffix = f" — {note}" if note else ""
        print(f"| {label} | {marker} {status} | {detail}{suffix} |")
    # The escape skip and KPI#8's informational skip are both "skip", but only
    # one of them is harmless. Summarising them with one word put "informational"
    # on the last line a CI reader sees, over a skipped *safety* KPI (H-19).
    informative = sum(
        1 for _label, (s, _d, note) in results.items()
        if is_informational_skip(KpiResult(_label, s, _d, note))
    )
    not_enforced = sum(
        1 for _label, (_s, _d, note) in results.items() if "NOT ENFORCED" in note
    )
    n_skipped_total = sum(
        1 for _label, (s, _d, _n) in results.items() if s == "skip"
    )

    AUDIT.mkdir(exist_ok=True)
    (AUDIT / "kpi-gate-report.json").write_text(
        json.dumps(
            {label: {"status": s, "detail": d, "note": n} for label, (s, d, n) in results.items()},
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    # H-50: route the verdict through aggregate() so any non-pass status —
    # including skip — bumps exit_code to 1. The footer carries both the
    # aggregate note and the per-category counts so a CI reader sees the
    # visible-degradation signal AND the breakdown without re-reading source.
    kpi_results = [
        KpiResult(rule=label, status=status, detail=detail, note=note)
        for label, (status, detail, note) in results.items()
    ]
    verdict = aggregate(kpi_results)
    if verdict.status == "fail":
        print(f"\nKPI GATES FAIL: {verdict.note}")
        return 1
    tail = f"{informative} skipped (informational)"
    if not_enforced:
        tail += f", {not_enforced} NOT ENFORCED (KPI#1/#2)"
    if verdict.status == "warn":
        # H-50: any skip (incl. an escape) escalates to warn + exit 1.
        print(f"\nKPI GATES FAIL (warn): {n_skipped_total} skipped — {verdict.note}; {tail}")
        return 1
    print(f"\nKPI GATES PASS: {verdict.note}; {tail}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
