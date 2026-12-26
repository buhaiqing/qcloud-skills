# AX Static Audit + Gate Robustness — Design & Plan (2026-12-27)

> Scope: run the first **static AX (Agent Experience) audit** of this repo
> against `skill://ax-eval` (36 checks, 6 dimensions), then fix only the
> evidence-backed, low-risk items — including two manifest gates that are
> red on `main` for reasons unrelated to this round.
> Reference rubric: `~/.agents/skills/ax-eval/references/rubric.json`
> (version 2026.12.16.1). Scoring is deterministic (`ax_score.py`); the LLM
> never computes a total.

## Background

- The repo is a collection of 39 agent-facing skills (38 ops skills +
  `qcloud-skill-generator`) plus a quality-gate harness under `scripts/`.
  It has never been audited against the AX rubric, so every AX dimension is
  currently unmeasured (`unknown`), not "absent".
- `make gates` is **red on `main`** for two manifest gates:
  1. `test_collection` — the gate shells out to `pytest --collect-only`; on a
     machine with a broken third-party pytest plugin the collection subprocess
     dies and the gate exits 2 ("could not measure"). The repo's own suite
     uses no third-party plugin (no `pytest.mark.*` anywhere; only stdlib
     fixtures), so the gate's measurement depends on an unrelated part of the
     developer's environment.
  2. `reflexion_efficacy` — `runs_with_injection=0`, i.e. the corpus it
     grades is empty. Needs root-cause work: is the producer wired into any
     surface, or is the gate un-satisfiable on a clean checkout?
- Dirty-tree files owned by another workstream (do not touch):
  `qcloud-agsx-ops/SKILL.md`, `qcloud-agsx-ops/references/error-reference.md`,
  `qcloud-agsx-ops/references/prompt-templates.md`
  (baseline `3 files changed, 72 insertions(+), 19 deletions(-)`).

## Audit scope (AX S1)

| Field | Value |
|---|---|
| repo | `qcloud-skills` @ `main` (commit `9fb3b43`) |
| included | `README.md`, `AGENTS.md`, `docs/`, `scripts/`, `assets/shared/`, all `qcloud-*/SKILL.md` + `references/` + `assets/` |
| excluded | `audit-results/` (gitignored runtime output), `.runtime/` (local artifacts), the dirty agsx files above |
| mode | `static` — dynamic checks (P5 E4 E6 E7 C5 C6 C7 C8 M3 M4 M5 M6 A4 K3 K4) must be `unknown` |
| agent profile | harness `omp` (herdr panes), model `minimax-cn/MiniMax-M3.1-Flash`, OS darwin 27.2.0 arm64, extensions: none; tccli not installed (no live API evidence) |

## Fix-selection criteria (all must hold)

1. **Evidence** — `file:line` + an exact recompute command, with the
   denominator stated. No claim without a disk artifact.
2. **Playbook anchor** — a chapter/section of the AX Practitioner Playbook
   plus the rubric check id it serves.
3. **Leverage** — affects agent discovery / invocation / application, or gate
   trustworthiness; not cosmetic wording.
4. **Risk** — disjoint files; the dirty agsx files stay untouched; a gate's
   *criterion* is never relaxed to turn red green (a broken gate is fixed at
   the root cause, with a negative control).
5. **Verifiable** — an existing repo validator covers the change, or a
   deterministic check is added with a red-before / green-after pair.

Rejected items are listed in the retro with the reason (no evidence / needs
an owner decision / conflicts with the dirty tree).

## Plan

- [x] Phase 0 Baseline: `make gates` + per-gate run, failure modes recorded
- [x] Phase 1 Evidence: 3 herdr panes (P+E / C+A / M+K), read-only, JSON replies
- [x] Phase 2 Score: merge pane JSON into `audit.json`, `ax_score.py --format md`
- [x] Phase 3 Report: 10-section AX report + scorecard, agent profile stamped
- [x] Phase 4 Fix: F1 gate isolation (+negative control), F2 reflexion gate root cause, F3+ AX-selected fixes
- [x] Phase 5 Review: `ocr delegate` review of the diff; Critical/High fixed same round
- [x] Phase 6 Verify + compound: `make gates` green, pytest green, ruff clean, Principle 0a retro, CADL landing

## Self-check

```python
# AUTHORITATIVE: spec self-check for this audit round (deterministic, repo-local).
# Round 1 ran in static mode; Round 3 upgraded to mixed mode with real dynamic runs.
import json, subprocess, sys

errors = []
audit = json.load(open("docs/superpowers/audits/2026-12-27-ax-audit.json"))
dynamic = {"P5", "E4", "E6", "E7", "C5", "C6", "C7", "C8",
           "M3", "M4", "M5", "M6", "A4", "K3", "K4"}
verdicts = {c["id"]: c["verdict"] for c in audit["checks"]}

# 1. Mode matches the recorded evidence: static => all dynamic unknown;
#    mixed => every dynamic check has a measured verdict and artifact evidence.
if audit["mode"] == "static":
    for cid in dynamic:
        if verdicts.get(cid) != "unknown":
            errors.append(f"{cid}: dynamic check must be unknown in static mode")
elif audit["mode"] == "mixed":
    for cid in dynamic:
        if verdicts.get(cid) not in {"pass", "fail", "skip"}:
            errors.append(f"{cid}: dynamic check lacks a measured verdict")
        elif not next(c.get("evidence", "") for c in audit["checks"] if c["id"] == cid):
            errors.append(f"{cid}: dynamic check lacks evidence")
else:
    errors.append(f"unknown audit mode: {audit['mode']}")

# 2. The audit covers every rubric check exactly once.
rubric = json.load(open(
    "/Users/bohaiqing/.agents/skills/ax-eval/references/rubric.json"))
expected = {c["id"] for d in rubric["dimensions"] for c in d["checks"]}
if set(verdicts) != expected:
    errors.append(f"audit check set mismatch: {set(verdicts) ^ expected}")

# 3. Scoring is reproducible and the tree is green.
scored = subprocess.run(
    [sys.executable, "/Users/bohaiqing/.agents/skills/ax-eval/scripts/ax_score.py",
     "--audit", "docs/superpowers/audits/2026-12-27-ax-audit.json", "--format", "json"],
    capture_output=True, text=True)
if scored.returncode != 0:
    errors.append(f"ax_score failed: {scored.stderr[-400:]}")
else:
    score = json.loads(scored.stdout)
    floor = score.get("overall", {}).get("floor_level")
    if audit["mode"] == "mixed" and floor != 4:
        errors.append(f"mixed-mode audit floor_level={floor}, expected 4")

gates = subprocess.run(["make", "gates"], capture_output=True, text=True)
if gates.returncode != 0:
    errors.append(f"make gates red: {gates.stdout[-400:]}")

assert not errors, errors
```

## Artifacts

| Artifact | Path |
|---|---|
| AX audit input | `docs/superpowers/audits/2026-12-27-ax-audit.json` |
| AX report (10 sections) | `docs/superpowers/audits/2026-12-27-ax-audit-report.md` |
| Principle 0a retro | `docs/superpowers/retros/2026-12-27-ax-audit-retro.md` |

## 2026-12-27 Round-2 (all static AX failures fixed)

- [x] P3.1/P3.2 — README.md/README_CN.md snapshot banner + 4 missing skills (source: code, files, commands, outputs — nothing to fabricate)
- [x] E1 — README quickstart pinned install commands + tccli exit-code contract
- [x] E2.3/E2.5 — tccli exit codes 0/252/255 documented; gcl_runner `--max-iter`/`--timeout` defaults in `--help`
- [x] E5.1/E5.2 — pinned tccli/sdk install commands; deprecated-selection guard gate + tests + manifest wiring
- [x] C2 — `--Region`→`--region` sweep (151 files, 0 remaining non-agsx) + `import os` in 71 SDK fences; gates enforce both (`check_doc_cli_flags.py`, `check_markdown_python.py` check 5)
- [x] K2 — task-cost 4-tuple (tokens/requests/wall_clock_ms/human_interventions) in evidence schema + gcl_runner emit + aggregate_kpi task_cost
- [x] P4 — canonical docs URL in `--help` epilog (run_gates/validate_local/gcl_runner)
- [x] P6 — KPI#7 router top1_accuracy named as propensity/selection-rate gate (kpi-pattern.md + KPI#7 runbook + Makefile comment); no duplicate gate
- [x] Rescore: `ax_score.py --audit docs/superpowers/audits/2026-12-27-ax-audit.json --format md` → P L2, C L2, A L2, E/K raw 100 provisional; floor still L0 from 15 dynamic checks (`unknown`, static mode)
- [x] Verification: `run_gates.py --set make` 20/20 PASS; `ruff check .` PASS; `pytest scripts -q` 1081 passed; new tests: check_deprecated_selection_test (4), check_doc_cli_flags_test (7), check_markdown_python_test (2), gcl_runner_test (+3), evidence_kernel_test (+1), aggregate_kpi_test (+1)

## Round 3 — dynamic measurement closure (2026-12-27)

### Harness (SPEC anchor)
- `scripts/ax_dynamic_eval.py` — 12 arms, real headless `omp --mode json`, frozen regex
  graders (no LLM judge), `run:` telemetry per run, per-arm variance (mean/p50/stdev).
- Criteria frozen at `2026-12-27.3` (after 2 calibration defects were found):
  - `grade()` had used `re.I`, so `--Region` passed the lowercase-flag criterion;
  - the GetMonitorData criterion checked `Dimensions` instead of `--Instances`.
- Isolation (3 contamination classes found and fixed):
  1. arms sharing a workspace by label (rmtree race);
  2. concurrent arms reading each other's sessions/workspaces;
  3. agent reading its own harness metadata/session log.
  Fix: per-arm `mkdtemp` root (ws and batch in separate temp roots), neutral `pkg-NN`
  skill copies, serial default (`--jobs 1`), plus `_foreign_path` guard which flags any
  URL / absolute path outside the arm's workspace and excludes such runs from quality.

### Measurement
- `docs/superpowers/audits/2026-12-27-ax-dynamic-locked/` — 12 arms × 5 runs = 60 runs,
  model `minimax-cn/MiniMax-M3.1-Flash` (minimal arm `opencode-go/deepseek-v4.1-flash`).
- `docs/superpowers/audits/2026-12-27-ax-k1-context.json` — per-turn peak context
  (max 47370, median 31723 vs 80000 budget), 5 runs.
- `scripts/check_ax_cost_regression.py` — blocking cost/quality gate over the recorded
  arms (K4.1, K4.2 minimal model, K4.3 composition), auto-defaults when threshold keys
  are absent (no new required key in thresholds.json).

### Fix loop closed (C8)
- Calibration exposed `GetMonitorData --Dimensions` → tccli rc=252.
- Fixed 53 occurrences in 19 docs to `--Instances '[{"Dimensions":[…]}'`;
  added a gate rule in `check_doc_cli_flags.py` + 2 tests.
- Re-ran monitor arms at criteria v.3: C-bare quality 4.8→6.0/6 (criteria .2), C-skill
  held at 6.0/6; locked matrix C-bare is 6.0/6 in 5/5 runs.

### Verification (after last edit)
- `python3 scripts/run_gates.py --set make` → 21 gates passed; `--set ci` → 18 passed.
- `python3 scripts/validate_local.py` → OK (1099+ tests, quality_score 100).
- `python3 -m ruff check .` → clean.
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -m pytest scripts -q` → 1115 passed.
- `ax_score.py --audit docs/superpowers/audits/2026-12-27-ax-audit.json --format md
  --check-paths` → floor L4 Optimized, mean 100, provisional no.
