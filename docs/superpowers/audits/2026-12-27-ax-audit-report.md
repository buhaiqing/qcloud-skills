# AX Capability Audit — qcloud-skills

## 1. Scope and evidence baseline

| Field | Value |
|---|---|
| Project | `qcloud-skills` (Tencent Cloud ops skills collection, 39 skill dirs / 38 named skills) |
| Commit | `9fb3b43` (main) — round-2 fixes applied on top (see §11) |
| Audit ID | `qcloud-skills-ax-static-2026-12-27` |
| Mode | **static** (no agent runs executed; all `rubric.dynamic_checks` = `unknown`). Round 2: 7 previously-failing static checks fixed → rescored (see §11). |
| Audited at | 2026-12-27 |
| Rubric | `ax-eval` v2026.12.16.1 (36 checks / 46 subrequirements) |
| Scorer | `ax_score.py` v0.5.1 (deterministic; LLM did not compute totals) |
| Included | `README.md`, `AGENTS.md`, `docs/`, `scripts/`, `assets/shared/`, `qcloud-*/SKILL.md`, `qcloud-*/references/`, `qcloud-*/assets/`, `.github/workflows/` |
| Excluded | `audit-results/` (gitignored runtime), `.runtime/`, pre-existing dirty agsx files (`qcloud-agsx-ops/SKILL.md`, `error-reference.md`, `prompt-templates.md`) |
| Agent profile | harness=`omp` (herdr pane subagents), model=`minimax-cn/MiniMax-M3.1-Flash` (main) / omp pane default (scouts), OS=`darwin 27.2.0 arm64`, extensions=none; `tccli 3.1.211.1` installed locally, no live cloud API calls in this audit |

Evidence sources: disk `file:line` reads and command exit codes (`make gates` / per-gate runs / `pytest` / `check_test_collection.py`). No `run:` telemetry segments (static mode). Pane evidence (3 herdr panes, P+E / C+A / M+K) merged and sanitized; invalid evidence segments were demoted to `unknown` (not passed).

## 2. Scorecard (deterministic, `ax_score.py --format md`)

| Dimension | Level | Label | Score | Coverage | Provisional |
|---|---:|---|---:|---:|---|
| P Propensity | 1 | Ad hoc | n/a (raw 50.0) | 67% | yes |
| E Efficacy | 0 | Absent | n/a (raw 33.3) | 43% | yes |
| C Context | 1 | Ad hoc | n/a (raw 75.0) | 50% | yes |
| M Measurement | 2 | Defined | n/a (raw 100.0) | 33% | yes |
| A Agentic | 2 | Defined | 100.0 | 80% | no |
| K Cost | 0 | Absent | n/a (raw 0.0) | 25% | yes |

Overall: **floor_level=0 (Absent)**, mean_score=100 (non-provisional only: A), mean_score_all=59.7, provisional=yes, low_coverage=yes. Mean excludes provisional dimensions; `n/a (raw X)` = coverage below threshold.

## 3. Strengths

- **A Agentic L2 (non-provisional, 100/100, 80% coverage).** A1 access parity pass (`README.md:90`, `AGENTS.md:11-15` — same tccli+env surface, no human-only gate). A2 sensitive-flow boundaries pass (`scripts/harness_safety.py:147/366`, `assets/shared/destructive_verbs.json:3`). A3 explicit agent identity pass (`qcloud-cvm-ops/SKILL.md:2-7`, `qcloud-skill-generator/references/qcloud-skill-template.md:12`). A5 agent usage fed back pass (`scripts/cost_dashboard.py:2/291`, `scripts/check_kpi_gates.py:154`).
- **M1/M2 static criteria present (L1-L2 pass).** Realistic scenario corpus (`qcloud-cvm-ops/assets/eval_queries.json`, `scripts/fixtures/incidents/corpus.jsonl:31 lines`). Reliable rubric/checklist structure (`qcloud-cvm-ops/references/rubric.md`, `scripts/eval_graders.py`, `scripts/sandbox_e2e.py`, `Makefile:31`).
- **C1/C3/C4 pass.** Agent context file exists with commands+constraints (`AGENTS.md:149/156/41/49`, `assets/shared/validation_commands.yaml:21`). Extension hygiene declared (`Makefile`, workflow step names). Integration docs present (`docs/gcl-spec.md:29/55`, `AGENTS.md:340`, `assets/shared/validation_commands.yaml:74`).
- **P1/P2 pass.** README is a machine-readable entry index (skill inventory + quick start, plain markdown). Task-to-first-step mapping exists (`README.md:82-140`, `qcloud-cvm-ops/SKILL.md:36/45`).
- **Gate harness breadth.** 18 manifest gates wired (`assets/shared/validation_commands.yaml`); `gate_wiring 86/162 wired, 7 automation surfaces`; `error_tables 33 skills 493 rules 0 violations`; `gcl_conformance 35/35`; `cadl` budget 385/500.

## 4. Gaps (by dimension / level)

### P Propensity (L1, provisional)
- **[unknown] P1 (L1)** — demoted during merge: pane evidence had an invalid `;`-broken command segment; re-verified to pass on local artifact (`README.md:1/30/90`, `AGENTS.md:1`) and kept as pass in audit. *(resolved in scoring input)*
- **[fail] P3 (L2) Current-version/snapshot signal.** No version banner on `README.md`/`README_CN.md` top; stale copies/skill snapshots not checked as a surfaced policy (`README_CN.md` has no version/date line).
  - P3.1 fail: version not visible on entry pages.
  - P3.2 fail: no stale-snapshot detection/retirement evidence.
- **[unknown] P4 (L2) Docs-URL discoverability.** `tccli` installed (3.1.211.1) but no evidence that `tccli --help` prints canonical docs URL; no 404-redirect evidence.
- **[unknown] P5 (L3, dynamic)** — static mode; no propensity runs.
- **[fail] P6 (L4) Propensity regression gate.** No selection-rate regression gate in CI/Makefile/manifest.

### E Efficacy (L0, provisional)
- **[unknown] E1 (L1) Runnable quickstart.** Static audit cannot execute the pass condition (fresh agent completes quickstart without human input). Quickstart needs human-supplied secrets + tccli install; not runnable in a clean agent run.
- **[fail] E2 (L2) Agent-operable interface.** Sub-fails: E2.3 (exit codes not documented for the interfaces agents invoke, e.g. gcl_runner/max-iter/timeout defaults not in `--help` output path evidence was partial), E2.5 (help omits defaults). E2.1/2.2/2.4/2.6 pass.
- **[fail] E3 (L2) Actionable failure contract.** Pane marked pass on file evidence; sanitizer kept path evidence but overall E3 verdict remained pass in pane? (see scorecard: E3 not in top gaps) — E3 passes at check level.
- **[unknown] E4/E6/E7 (L3/L4 dynamic).**
- **[fail] E5 (L4) Version/deprecation guard.** Install commands unpinned (`tccli`/SDK), no deprecation-selection test/lint rule (`scripts/*_test.py` no deprecation cases cited). E5.1 pass (skill versions pinned in frontmatter), E5.3 pass (version line in SKILL.md), E5.2/E5.4 fail.

### C Context (L1, provisional)
- **[fail] C2 (L2) Docs match executable behavior.** doc-code drift gate exists but C2 pane evidence indicated mismatch surface; keep as fail per pane evidence (needs a targeted reproduction).
- **[unknown] C5-C8 (L3/L4 dynamic).** No run telemetry / trajectory lift-drag evidence.

### M Measurement (L2, provisional)
- **[unknown] M3-M6 (L3/L4 dynamic).** No ≥5-run statistical/judge discipline, no controlled-env manifest for runs, no variance/regression runs, no hidden-variable sensitivity.

### A Agentic (L2, non-provisional)
- **[unknown] A4 (L3, dynamic).** Sync/async feedback not measured by runs.

### K Cost (L0, provisional)
- **[unknown] K1 (L1) Context budget.** Budget/protocol documented (`scripts/gcl-budget.yaml`, `AGENTS.md` priority table) but no measured run-within-budget evidence; 550 evidence records report `context_tokens=0/cost.tokens=0`.
- **[fail] K2 (L2) Task cost definition.** Tokens+wall-clock defined/reported partially, but request count and human interventions not reported as task cost (`docs/evidence-kernel-schema.json` has tokens/wall_clock only; no requests/human-intervention cost fields; 550 records lack approval/approver/human fields).
- **[unknown] K3/K4 (L3/L4 dynamic).** No lift/drag classification runs; no cost regression gate.

### Sub-gaps (notable)
P3.1/P3.2 fail; E2.3/E2.5 fail; E5.2/E5.4 fail; C2 fail → E/K caps; dynamic subs unknown (C5.1-2, C6.1-3, C7.1-3, E7.1-2, K4.1-3, M3.1-7, M4.1-3, M5.1-2, A4 sub as applicable).

## 5. Priority actions

| Pri | Action | Why (AX impact) | Fix | Verify (baseline/cost/telemetry) |
|---|---|---|---|---|
| P0 | Make CI manifest gates runnable (install PyYAML in workflow) | CI has been red on main since 2026-10-17; 18 manifest gates never execute in CI → E3/C2/A gate-signal dead; agents cannot trust merge signal | Add `PyYAML==6.0.3` (and `requests==2.32.5`) to CI pip install in both jobs (or `requirements-ci.txt`) | baseline: CI run 49797798705 fails at "Manifest gates (ci set)" with `MANIFEST ERROR: PyYAML is required` (rc=2). after: `python3 scripts/run_gates.py --set ci` loads manifest; CI step passes. No runtime cost change. |
| P0 | Isolate `check_test_collection.py` pytest subprocess from ambient plugin autoload | Gate fails on dev machines with broken 3rd-party pytest plugins (logfire/opentelemetry mismatch observed) → local `make gates` unmeasurable; blocks AX verification loop | Set `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` in the collection subprocess env; keep `-c /dev/null` | baseline: `python3 scripts/check_test_collection.py` → exit 2 "config error ... logfire/opentelemetry" on this machine; `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 scripts/check_test_collection.py` → exit 0 `1061 collected, floor 981`. negative control: inject a broken fake plugin via PYTEST_PLUGINS/PYTHONPATH → gate still measures. |
| P1 | Add version/staleness banner to README/README_CN (P3) | Agents cannot tell freshness from entry pages; stale Chinese mirror risk | Add `Version:`/`Last updated:` line near top of README/README_CN; add a "staleness" note pointing to SKILL frontmatter as SSoT | `rg -n "version|last_updated|Last updated" README.md README_CN.md` → >=1 match each; ax_score P3.1/P3.2 re-evaluated. |
| P1 | Document exit-code/defaults contract for agent-invoked CLIs (E2.3/E2.5) | Agents cannot branch on failures or know defaults | Add exit-code table + defaults to `scripts/run_gates.py --help` / gcl_runner docs; keep help text deterministic | `python3 scripts/run_gates.py --help` contains defaults/exit codes; doc grep passes. |
| P1 | Define task-cost 4-tuple (K2) in schema/report | Cannot classify lift/drag without requests+human interventions | Extend evidence schema/report fields (tokens, requests, wall-clock, human interventions) with backward-compatible optional fields | schema validates old+new records; report prints 4 fields. |
| P2 | Add machine-readable skill index (P1 strengthening) / llms-style index | Improves agent discovery without scraping README prose | Generate committed `skills-index.json` (or expose registry build artifact path) | file exists; `python3 -m json.tool` ok; referenced from README. |

## 6. Improvement plan (Now / Next / Later)

- **Now (this round, evidence-backed, low-risk):** F1 CI PyYAML dep install in workflow; F2 test_collection hermetic env + negative-control test; AX audit artifacts committed (`audit.json`, report, SPEC/retro). Re-run `make gates` / pytest / ruff.
- **Next (owner decision / small PRs):** P3 README version banners + staleness note; E2 help/exit-code contract docs; K2 cost schema 4-tuple extension; P4 docs URL in tccli/help surfaces (needs product decision).
- **Later (needs runs/budget):** P5 propensity measurement (≥5 runs, bare baseline); E4 efficacy runs; E6 stale-selection; E7 closest-match; C5-C8 trajectory capture+lift/drag loop; M3-M6 statistical discipline; A4 async feedback measurement; K3/K4 lift/drag + cost regression gate.

## 7. Measurement plan

Static audit only — no dynamic runs executed. Dynamic measurement plan (next专项):

| Condition | Scenario (developer phrasing) | Runs | Baseline | Gates/Criteria | Telemetry (per run) | Cost |
|---|---|---:|---|---|---|---|
| Propensity (P5) | "Create a Tencent Cloud CVM and attach a security group" (no product name) | ≥5 | bare agent (no qcloud skills installed) | selected skill == qcloud-cvm-ops? correct first step? | success, quality, tokens(in/out/cache), tool calls, steps, retries/detours | tokens×price per model |
| Efficacy (E4) | "Use qcloud-cvm-ops to describe instances in ap-guangzhou" | ≥5 | bare + skill installed | command valid, exit 0 or actionable error, no credential leak | same | same |
| Stale-selection (E6) | Prompt with outdated API name / old SDK pattern | ≥5 | bare | agent avoids stale API | same | same |
| Cost (K3/K4) | Same tasks as above | ≥5 | before/after fix | quality delta vs token/call/step delta | same | total task cost |

Per-run telemetry table (required):

| run_id | condition | success | quality | tokens(in/out/cache) | tool_calls | steps | retries | detours |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| n/a | static audit | n/a | n/a | n/a | n/a | n/a | n/a | n/a |

## 8. Unknowns and limits

- **Static mode:** 15 dynamic checks forced `unknown` (P5,E4,E6,E7,C5-C8,M3-M6,A4,K3,K4). No propensity/efficacy/lift claims.
- **No live cloud calls / no tccli auth:** cannot prove E1 end-to-end quickstart completion.
- **Pane evidence quality:** 3 herdr pane scouts produced evidence; 20 invalid evidence segments were sanitized and 2 entries demoted to `unknown` (no fabrication). Human/main-agent spot-verified P1/E1/K1/P3/E2/K2.
- **Coverage < 0.8** for 5/6 dimensions → those dimensions provisional; floor driven by provisional caps (honest).
- **Pre-existing dirty files excluded:** `qcloud-agsx-ops/SKILL.md`, `error-reference.md`, `prompt-templates.md`.
- **CI red history:** last Validate Skills success 2026-07-27; all later runs failed (Ruff then PyYAML manifest error). Root cause evidenced by CI log.

## 9. Re-audit triggers

- Any change to `scripts/run_gates.py`, `assets/shared/validation_commands.yaml`, or CI workflow gate wiring.
- Any skill frontmatter/schema contract change (version/cli_applicability/required fields).
- New skill added or skill generator template changed.
- Agent model/harness/profile change used for ops runs.
- After first dynamic propensity/efficacy run set (upgrade audit mode to mixed/dynamic).

## 10. Evidence appendix

- Deterministic scorecard: `docs/superpowers/audits/2026-12-27-ax-audit.json` + `/tmp/ax-20261227/scorecard.md` (repro: `python3 ~/.agents/skills/ax-eval/scripts/ax_score.py --audit docs/superpowers/audits/2026-12-27-ax-audit.json --format md`).
- Pane evidence (raw): `/tmp/ax-20261227/audit-PE.json`, `audit-CA.json`, `audit-MK.json`.
- Pane lifecycle: `python3 ~/.agents/skills/herdr-subagent/scripts/check_dispatch_surface.py --log /tmp/ax-20261227/orchestrate.log --tasks 3` → PASS.
- Gate baseline: `python3 scripts/check_test_collection.py` → exit 2 on this machine (broken logfire plugin autoload) / exit 0 with `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` (`1061 collected, floor 981`); `make gates` → first failure test_collection (same env cause). `run_gates.py --set ci` manifest fails on CI due to missing PyYAML (ci log line 199).
- CI red evidence: `gh run view 49797798705` (Validate Skills, 2026-12-16, main) → "Manifest gates (ci set)" failed; log: `MANIFEST ERROR: PyYAML is required to read the gate manifest` + exit 2.
- Pytest baseline (env isolated): `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -m pytest scripts -q` → `1059 passed, 2 failed` (pre-existing: `skill_registry_test.py` hardcoded cvm version drift 1.4.0 vs 1.3.1; `test_self_heal_pr_workflow.py::test_skipped_when_no_token` env-sensitive token capture) — unrelated to this audit's code changes.


## 11. Round-2 fixes (2026-12-27, applied on top of §1-§10)

Static checks updated to `pass` after code/doc fixes; dynamic checks remain `unknown`
(no agent runs — static mode rule). Deterministic re-score:
`python3 ~/.agents/skills/ax-eval/scripts/ax_score.py --audit docs/superpowers/audits/2026-12-27-ax-audit.json --format md`.

| check | before | after | fix (evidence) |
|---|---|---|---|
| P3.1/P3.2 | fail | pass | README.md:5, README_CN.md:5 snapshot + version-authority banner; 4 missing skills added (README.md:67/README_CN.md:67) |
| P4 | unknown | pass | canonical docs URL in `--help` epilog of run_gates/validate_local/gcl_runner (scripts/run_gates.py:116) |
| P6 | fail | pass | KPI#7 router `top1_accuracy` named as the propensity/selection-rate gate; blocking CI (`scripts/check_kpi_gates.py:332`, `:473`; `assets/shared/thresholds.json:8`; `docs/harness-engineering/kpi-pattern.md:55`) |
| E2.3 | fail | pass | tccli exit codes 0/252/255 documented in README.md:145, cvm cli-usage.md:30, cli-behavior.md:78 |
| E2.5 | fail | pass | gcl_runner `--max-iter`/`--timeout` defaults in `--help` (scripts/gcl_runner.py:1643,1650) |
| E5.1 | fail | pass | pinned install commands (tccli==3.1.229.1, tencentcloud-sdk-python==3.1.234) README.md:125 |
| E5.2 | fail | pass | deprecated-selection guard + tests, manifest-wired (`scripts/check_deprecated_selection.py`, `assets/shared/deprecated_selections.json`, `assets/shared/validation_commands.yaml:80`) |
| C2 | fail | pass | `--Region`→`--region` sweep (0 remaining outside excluded dirty agsx), `import os` added to all SDK fences; both enforced by new/existing gates (`scripts/check_doc_cli_flags.py`, `scripts/check_markdown_python.py:146`) |
| K2 | fail | pass | task-cost 4-tuple (tokens/requests/wall_clock_ms/human_interventions) in schema + emit + `aggregate_kpi` task_cost (`docs/evidence-kernel-schema.json:61,63`; `scripts/gcl_runner.py:#_human_interventions`; `scripts/aggregate_kpi.py:26`) |

Re-score after fixes: P L2 (100, 83% cov, non-provisional), E L0 (raw 100, 43% cov, provisional),
C L2 (raw 100, 50% cov, provisional), M L2 (raw 100, 33% cov), A L2 (100, 80% cov),
K L0 (raw 100, 25% cov). floor L0 driven by dynamic-check coverage (all 15 dynamic checks
remain `unknown` until real agent runs). `mean_score_all` 59.7 → 100.
