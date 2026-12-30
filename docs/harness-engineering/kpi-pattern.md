# KPI Design Pattern

Every KPI a Harness enforces must clear **8 attributes**. Skip any and you
end up with a KPI that nobody trusts, that fires on false positives, or
that nobody knows what to do when it fails.

## The 8 attributes

| # | Attribute | Definition | Failure if missing |
|---|-----------|------------|--------------------|
| 1 | **Observable** | The KPI can be measured from existing artifacts (traces, files, registry) without inventing instrumentation | KPI is invisible until somebody runs it manually |
| 2 | **Thresholded** | A target value exists and is checked by a script (not by human judgement) | Drift goes unnoticed; "good enough" becomes permanent |
| 3 | **Authoritative source** | One canonical place emits the value; all consumers read from it | Two scripts compute it differently; one becomes truth, the other a lie |
| 4 | **Skip-aware** | Missing data is reported as `skipped`, not `fail` (so pre-evidence repos do not perpetually break) | Empty repo fails CI forever; pre-existing state becomes unfixable debt |
| 5 | **Aggregatable** | A single run yields a row; many runs yield a trend (in `audit-results/`) | One-shot insight with no longitudinal view |
| 6 | **Failure-mode-defined** | For each threshold, the runbook says: who fixes it, what file they touch, what command they run | Alert fires; nobody knows what to do |
| 7 | **CI-hooked** | Wired into `make <target>` so a single command fails the build | KPI exists only as a doc nobody reads |
| 8 | **Drift-detectable** | A change to the producer (spec, generator) is checked against the KPI (e.g. spec says "≥5", code says "≥1") | Spec grows, code shrinks; KPI silently passes forever |

## Template

```yaml
# KPI#N — <one-line statement of what we claim>
observable:    <file path or trace field>
threshold:     <operator><value>           # e.g. ">=5", "==0", "<2%"
source:        <authoritative emitter, single file>
skip_when:     <condition that yields SKIP not FAIL>
aggregation:   <how multiple runs combine>
failure_mode:  <who + where + how to fix>
ci_hook:       <Makefile target + script>
drift_check:   <script that compares spec phrase vs code assertion>
```

## Real examples from `qcloud-skills`

### KPI#3 — Golden coverage per executable skill ≥5

```yaml
observable:    qcloud-*-ops/assets/golden/*.json
threshold:     ">=5"
source:        scripts/build_skill_registry.py --check
skip_when:     never  # always enforceable from registry
aggregation:   audit-results/skill-registry.json (per-skill count)
failure_mode:  Author of the affected skill writes 5 golden JSON
ci_hook:       make kpi-gates
drift_check:   docs/superpowers/specs/2026-07-28-harness-engineering-optimization-design.md
               vs build_skill_registry.py --check implementation
```

**Drift case study (2026-09):** Spec said `>=5`. Code allowed `eval_queries.json`
fallback, so 30/31 skills passed without any golden file. KPI was passing
while being meaningless. Fix landed in commit `490df0a` / `041b601`:
removed fallback, raised threshold.

### KPI#7 — Propensity (router selection rate) / misdelegation / fallback observable

> **Propensity gate**: the router selection rate (`top1_accuracy`) is the
> release-time propensity metric: for a non-named task, how often does the
> router select the owning skill? The gate fails closed when the rate drops
> below the ratchet (`assets/shared/thresholds.json`) or misdelegation rises
> above the ceiling; see `runbooks/kpi7-router-confusion-failure.md`.

```yaml
observable:    audit-results/router-confusion.json (per skill)
threshold:     ">=0.93 ratchet, <=0.05 misdelegation ceiling (target 0.70)"
               # assets/shared/thresholds.json; both arms from the measured baseline
source:        scripts/harness_router.py:confusion_matrix
skip_when:     skill has no assets/eval_queries.json, or the router cannot
               return it (`routable_skill_names`); <= half the registry
               scoreable fails
aggregation:   kpi-gate-report.json (avg across *scoreable* = routable skills;
               the excluded skills are named in the detail string)
failure_mode:  Improve the frontmatter trigger clause (description `User mentions …` /
               `Triggers on keywords:` / `Activates on keywords:`, top-level
               `keywords:`) in qcloud-*-ops/SKILL.md
               (runbook: runbooks/kpi7-router-confusion-failure.md)
ci_hook:       make kpi-gates; blocking `kpi-gates` job in
               .github/workflows/validate-skills.yml (separate job:
               `needs: validate`, `if: always() && needs.validate.result == 'success'`;
               runs only after a green `validate` job — see obs. 7)
drift_check:   none — definition is self-evident
```

**Aggregation basis (2026-12-27).** Both arms are averaged over skills the
router can actually return — `harness_router.routable_skill_names(registry)`: a
skill with a unique intent keyword, a frontmatter `trigger_phrase`, or a unique
product alias. A skill the router structurally cannot return scores a 0.0 on
every positive *and* a 0.0 on misdelegation, so averaging it in dilutes both
arms; such a skill is excluded and named in `unmeasured:`. With frontmatter
trigger phrases wired into the router, **34 of 34** registry skills are
routable, so every skill is scoreable (`unmeasured: none`):

| basis | skills | avg top1 | avg misdelegation | fallback |
|---|---|---|---|---|
| scoreable (routable) — guard + vendor filter + trigger vocabulary + SQL brand token guard + generic `api` suppression + CNB skill + L44 backtick guard | 34 | **94.57%** | **3.04%** | **4.02%** |

The 34 skills carry 416 positives (min 3, max 35). The router now reads the
frontmatter `trigger_phrases` (natural-language phrases the skill author
already writes) in addition to API-name `intent_keywords`, so queries match the
author's domain vocabulary instead of only CamelCase API names. Fallback
(queries matching no skill) is **4.05%** over the 33 skills — down from 47.85%
before the trigger-phrase signal (and 51.64% on the earlier 16-scoreable-skill
basis). It moved through four effects: the Round 2 foreign-cloud guard adds
1.34pp (6.52% -> 7.86%: 11 foreign-cloud negatives now correctly route nowhere
instead of leaking into a Tencent skill, misdelegation 5.11% -> 3.43%); the
Round 2 vocabulary cut 0.70pp (7.86% -> 7.15%); the Round 3 vendor-only CJK
filter plus clb/migration/scf/vpc/cvm vocabulary brought it to 6.38%; the
Round 4 trigger vocabulary for 12 low skills brought it to 4.05% (unchanged by Round 5; Round 7 generic `api` suppression -> 4.14%).

**Metric-integrity case study (2026-09):** KPI#7 used to be threshold-less *and*
its metric was a constant. `harness_router.confusion_matrix` decided correctness
by looking up `q["intent"]` in the top-1 skill's `intent_keywords`, but only 7 of
36 `eval_queries.json` files carry an `intent` key — for the other 29 the lookup
compared `None`, so `top1_accuracy` and `misdelegation` were structurally `0.0`.
(Same split on the 31-skill executable registry: 24 of 31 files carry none — the
other 7 do. `29` is the *corpus* numerator and does not pair with the registry
denominator.)
The gate printed `avg top1=14.72%` (a different, phantom quantity) and returned
**PASS** with no threshold to cross. Measured honestly against owning-skill
a 2026-09 measurement scored the same router at **9.87% (46/466 positive queries)** across
the 36 skill directories present in that snapshot, with 27 skills at 0.0. Same lesson as the KPI#3 drift
case study above: *a KPI that passes while measuring nothing is worse than no
KPI* — the anti-pattern below. The metric was rebuilt on owning-skill labels and
ratcheted at the measured baseline, with an explicit 0.70 target whose gap is
printed on every run.

**Second pass (2026-09-19 → 2026-12-27).** Round 1 ratcheted at 0.10 against a
metric whose denominator was still wrong: it averaged in skills the router
cannot return. Even after restricting to scoreable skills (16 back then), the
router matched only API-name `intent_keywords`, so 47.85% of queries routed
nowhere and the fleet sat at avg top1=19.08% / misdelegation=5.25%; the
misdelegation bound was derived from the *aspirational* target (`1 - 0.70 =
30%`), leaving 4× headroom. Wiring frontmatter `trigger_phrases` into the router
and defining scoreable as `routable_skill_names` lifts the same 33-skill
population to **avg top1=74.49%, misdelegation=5.11%, fallback=6.52%** with
**33/33** scored. The measured router scores the registry's metadata-only `routing_signals`
(backtick API names) plus those trigger phrases — never the `intent` labels
harvested from `eval_queries.json`, which is the graded corpus itself (a router
reading it would be marking its own answer sheet).
 Both ratchets are re-baselined on that measurement
(0.74 / 0.07) and sit within a couple of percentage points of it (0.74 vs 74.4949%,
0.07 vs 5.1108%). The smallest skill has 3 positives, so one flipped query
moves the 33-skill average by `1 / (3 × 33)` = **1.0101pp**; the ratchet's
noise band (1.5pp) plus meaningful-regression band (2.5pp) still absorb a
single flip, so the new ratchet does not turn one query edit into a red build
(obs. 8).

**Round 2 (2026-12-27).** Root cause of the leftover low skills (monitor 0.30,
cvm 0.33, tcop 0.44): the router gave a single generic trigger token (`policy`
in CAM's list) the same score (1.0) as a newly added multi-word phrase, so the
alphabetical tie-break kept sending those queries to the wrong skill — the
previous round's vocabulary simulation had shown "no movement" for that reason.
Also, generic words (`cloud`, `instance`) leaked cross-cloud negatives (Alibaba
Cloud / AWS / 阿里云) into Tencent skills. Round 2 therefore adds the omitted
product-concept trigger phrases (monitor: alarm policy, notification template,
metric data; cvm: cloud server, 服务器, 机器; tcop: 架构评估, 架构评审, 成本分析, 闲置,
right-sizing) and a `_FOREIGN_CLOUD_RE` guard in `harness_router.select_top1`
(foreign cloud named, Tencent not named -> `top1_skill=""`). Measured on the same
33 skills: **avg top1=77.3457%, misdelegation=3.4343%, fallback=7.1545%** (was
74.4949% / 5.1108% / 6.5236%); 19 queries fixed, 1 accepted regression
(`Create a Tencent Cloud LB instance`: the new `cloud server` partial score on
cvm edges out clb's tie). Ratchet re-baselined to 0.77 (0.3457pp under measured)
and ceiling 0.05 (1.5657pp above measured; ceiling 0.05 also fails on the old
5.11% baseline); target 0.70 unchanged. One flipped query (1.0101pp) still lands
inside the buffer zone because the effective floor is 0.77 - 0.015 - 0.025 = 0.73.
No scoring-formula change and no eval_queries edits.

**Round 3 (2026-12-27).** Three loose ends from Round 2: (1) the accepted clb
regression (`Create a Tencent Cloud LB instance` was edged out by cvm's
`cloud server` partial score); (2) one label error in cvm's eval corpus
(`Resize the CBS disk attached to ins-xxx` is CBS-owned: cbs triggers include
CBS, 云硬盘, cloud disk) — moved from cvm positives to cbs positives with its
`intent` preserved; (3) low scores migration 0.50, scf 0.50, vpc 0.50, cvm 0.52,
clb 0.87 — root cause partly a vendor prefix: a trigger phrase like
`腾讯云CKafka` earned 3 points when only `腾讯云` matched. Round 3 therefore
adds `_GENERIC_CJK_FRAGMENTS` (`腾讯云`, `阿里云`, `华为云` skipped inside
`_trigger_score`; a vendor name is not a product discriminator) and the omitted
product-concept trigger phrases: clb `LB, health check, listener, traffic
distribution`; migration `迁移`; scf `function`; vpc `子网, 网络, 可用区`; cvm
`terminate, custom image, instance type, cpu memory`. Measured on the same
33 skills: **avg top1=84.4461%, misdelegation=3.1313%, fallback=6.3781%** (was
77.3457% / 3.4343% / 7.1545%); zero broken eval items (Round 2 had 1). Ratchet
re-baselined to 0.84 (0.4461pp under measured); ceiling 0.05 unchanged
(1.8687pp above measured; effective floor = 0.84 - 0.015 - 0.025 = 0.80).
Mutation: reverting the five trigger edits drops top1 to 78.91% and the gate
then **fails** the effective floor (80.00%); removing clb `LB` fails the clb
test (84.24%); removing the vendor filter fails its unit test; reverting the
label move drops to 84.33%.

> ⚠️ **The ratchet is self-referential — know what that buys.** `router_min_top1_accuracy`
> and `router_max_misdelegation` live in `assets/shared/thresholds.json`, which
> ships in the same tree the gate grades: the commit that measures a new value
> can also lower the floor to it. That is *not* a claim that "no KPI number is
> hardcoded" — the number simply moved into a reviewed, single-source file. The
> real protection is the diff review of `thresholds.json` (a ratchet change is a
> visible line in the PR) and the failure-mode runbook; it is not a property of
> the gate. Treat any PR that lowers a ratchet without a matching runbook note as
> a KPI weakening, not a KPI fix.

> ⚠️ **Threshold-less KPIs are settled here: don't ship one.**
> The "observable only" option was the state this KPI shipped in, and the result
> was a ✅ that survived months of telling nobody anything — the *KPI that always
> passes* anti-pattern listed below, reached through the threshold door instead of
> the drift door. A threshold taken from the **measured baseline** (even a bad
> one) is strictly better than no threshold: it makes today's number the floor
> and turns every regression into a failure. If the current value is nowhere near
> a useful target, ratchet at the baseline *and* print the gap against the target
> — see [spec-drift-gate.md](./spec-drift-gate.md) for detecting when an
> "observable only" KPI has silently stopped being useful.

## Anti-patterns

- **KPI with no consumer.** Computing a metric nobody reads. Fix: either
  CI-hook it or remove it.
- **KPI computed in three places.** Whoever owns one of them will be
  wrong. Fix: collapse to one authoritative source.
- **KPI that fails on empty repos.** Every new repo fails CI forever.
  Fix: skip-aware semantics; ensure the gate also fires when data appears.
  Make the skip an explicit opt-out (`GATE_REQUIRE_EVIDENCE=0`), never the
  default reading of an empty file — otherwise deleting the data *is* the fix
  (see observation 4).
- **KPI that "always passes".** Worse than no KPI — gives false confidence.
  Fix: drift_check or remove.
- **KPI with no failure-mode runbook.** Alert fires at 3am; nobody knows
  what to do. Fix: write the failure_mode row.

## Case study: scoring qcloud-skills KPIs against the 8 attributes

The 8 attributes are not a checklist for show. Applied to the four KPIs
that `make kpi-gates` actually enforces today (Sep 2026), the matrix is:

| Attribute | KPI#1 leak | KPI#2 token | KPI#3 golden | KPI#7 router |
|-----------|------------|-------------|--------------|--------------|
| Observable | ✅ | ✅ | ✅ | ✅ |
| Thresholded | ✅ `evidence_min_records` / `evidence_max_age_days` — **runtime-observed 2026-12-27**: aged-out classification fires on real stream (exit 0), floor alarm verified by injecting a floor one above the fresh count (`--min-records N+1` ⇒ exit 1; fresh count grows per pipeline run); natural floor fail = 90d without evidence production (observation closed, obs. 6) | ✅ same | ✅ | ✅ ratchet 0.93 / ceiling 0.05, target 0.70 (above target, gap line no longer prints); plus a registry floor, `router_min_registry_skills` |
| Authoritative source | ✅ | ✅ | ✅ | ✅ |
| Skip-aware | ✅ an absent, short or aged-out stream FAILS — **unless** `GATE_REQUIRE_EVIDENCE=0`, which returns before any file is read and so skips all three; CI never sets it (obs. 4) | ✅ same | ✅ | ⚠️ never skips in practice |
| Aggregatable | ✅ | ✅ | ✅ | ✅ |
| Failure-mode-defined | ✅ [rb1](./runbooks/kpi1-leak-checked-failure.md) | ✅ [rb2](./runbooks/kpi2-destructive-token-plan-hash-failure.md) | ✅ [rb3](./runbooks/kpi3-golden-coverage-failure.md) | ✅ [rb7](./runbooks/kpi7-router-confusion-failure.md) |
| CI-hooked | ✅ `make kpi-gates` locally; the **blocking** `kpi-gates` job in `validate-skills.yml` stages `scripts/fixtures/evidence/` and asserts the clean fixture passes *and* the violating one exits 1 (obs. 7). The fleet stream is never graded in CI — it cannot be. **Conditional:** the job runs only after a green `validate` job (`needs: validate`, `if: always() && needs.validate.result == 'success'`); a red `validate` skips it (obs. 7) | ✅ same job, same condition (obs. 7) | ✅ same job, same condition (obs. 7) | ✅ `make kpi-gates`, **blocking** `kpi-gates` job in `validate-skills.yml`, same condition as the first column (obs. 7) |
| Drift-detectable | ⚠️ | ⚠️ | ✅ | ⚠️ |

**Observations:**

1. **KPI#3 is the strongest.** All 8 attributes are addressed (with
   "generic" failure-mode as the only weakness). That is the level other
   KPIs should aim for.
2. **"Failure-mode-defined" is the universal weak spot.** All four KPIs
   have a generic failure_mode line; none has a one-click runbook that
   tells the on-call engineer exactly which file to open and which
   command to run. Fixing this for KPI#3 alone would halve the time to
   recover from a Golden regression.
   *(Resolved 2026-09: see [./runbooks/](./runbooks/) — each KPI now has
   a concrete runbook with file paths, commands, and verification steps.)*
3. **KPI#7's ⚠️ rows were real, and are now closed.** The missing target was
   not a display problem: with no threshold, nothing forced anyone to notice
   that the metric underneath was a constant (see the metric-integrity case
   study above). It now ratchets at the measured baseline (0.93 / 0.05), which
   is *above* the 0.70 target: the target line ("BELOW TARGET …") no longer
   prints. Do not lower the ratchet back toward it — the ratchet is the
   no-regression floor, the target is the aspiration.
4. **"Skip-aware" was over-applied to KPI#1/#2.** Attribute 4 exists so a *new*
   repo is not red forever; it was implemented as "empty stream → ✅ skip", which
   also meant a *truncated* stream scored better than a full one — zero evidence
   graded as evidence. The attribute is now bounded by a floor: the honest option
   for a repo with no evidence is an explicit `GATE_REQUIRE_EVIDENCE=0` skip that
   says so, not a silent pass. Prefer the escape to a permissive default: an
   opt-out is auditable in the CI file, a default is invisible.
   *Correction (2026-09-20):* that escape is a **total** escape — it returns
   before the glob, so with it set an absent, a present-but-empty and an
   aged-out stream all `skip`, and a safety KPI can never fail the build. It is
   an opt-out for machines that are *deliberately* evidence-free, not a floor
   and not a freshness check; CI no longer sets it (obs. 7).
5. **Drift detection is uneven.** Only KPI#3 has a working
   drift-detector (the threshold-drift case in
   [spec-drift-gate.md](./spec-drift-gate.md)). The other three could
   silently rot.
6. **Evidence thresholds: runtime-observed 2026-12-27 (obs. 6).** On the real
   stream `audit-results/evidence-local.jsonl` (561 records, production
   thresholds 10/90): `OK: 11 record(s) valid, 550 aged-out (>90d)` exit 0 —
   the aged-out classification fired on real data (earlier measurements of 357 /
   550 records had reported 0 aged-out). The floor alarm branch was triggered on
   the real stream by injecting `--min-records 12` →
   `FAIL only N+1 fresh record(s) read; --min-records floor is N+1` exit 1 (injected
   floor relative to the growing stream). The observation item was closed
   2026-12-27: the stream appends one record per pipeline run, so fresh records
   grow with each run (11 -> 21 -> 23 observed) and the floor arm never fires in
   normal operation; it fires only when evidence production stops for a 90-day
   window (all older records age out, fresh=0 < 10) — that is the intended
   "pipeline stalled" signal. Record counts are deliberately not pinned to
   absolute values here (append-only stream: see R-APPEND-ONLY-COUNT-INVARIANT).
   Both branches are also exercised by `scripts/fixtures/evidence/`: 12 fresh
   records (above the floor) and 3 dated 2020 (aged out, reported and not
   counted).
   Bounded multi-generation rotation (5 MB x 3 generations) in `evidence_kernel.post_record` keeps local `audit-results/` evidence bounded; rotated `.jsonl.N` archives are gitignored local-only artifacts, not committed KPI fixtures.
7. **For KPI#1/#2, "CI-hooked" now means a fixture, not the fleet.** Evidence
   records are *output* of the code under review, so no CI job can grade the
   fleet's behaviour offline. What CI can prove — and the blocking "KPI gates"
   step now does — is that the safety **rules** are alive: the committed clean
   fixture must pass and the committed violating fixture must exit 1.
   `GATE_EVIDENCE_GLOB` names the graded set and the step writes that file
   itself, so the verdict cannot come from whatever else sits in
   `audit-results/` on the runner: that directory is machine-local and holds no
   fleet evidence, only the records earlier steps left there (the workflow's own
   smoke test writes one today; the unit-test step minted 17 more until it was
   isolated in 2026-09, which is what the old escape was hiding).
   **The gate is blocking, but its *execution* is conditional — and that gap is
   the whole point.** "KPI gates" runs as the separate `kpi-gates` job
   (`needs: validate`, `if: always() && needs.validate.result == 'success'`),
   not as a step inside `validate`. It executes only after a green `validate`
   job; a red `validate` skips `kpi-gates`, and `ci-complete` (which needs both
   jobs and asserts both succeeded) fails the pipeline. So a red validate run
   reports the validate failure with no KPI verdict from `kpi-gates` — a red run
   is honest, but a *green* `validate` run alone does not prove the KPI gate ran
   or passed. Read job results, not a single job badge. The CI-hooked claim in
   the matrix stays conditional: wired and blocking in its own job, executed
   only when `validate` is green.
8. **KPI#7's ratchet stays at the Round 4 measurement (0.93); Rounds 5–10 did not move the two-decimal floor (2026-12-30).**
   Current measurement is **94.57%** avg top1 / **3.04%** misdelegation over
   34/34 routable skills (Round 7 suppressed the generic `"api"` match in
   `_trigger_score` while keeping phrase denominators: CloudBase/AGSX API-key
   queries stopped routing to apigw, 3 fixed / 0 broke; R8 added `qcloud-cnb-ops`
   as the 34th product skill, 94.25%→94.42%; R9 added CNB-qualified CJK pipeline
   trigger phrases and a stale-registry trigger-drift guard; R10 excluded `Not for ... (use
   qcloud-*-ops)` exclusion references from `_backtick_names` and added a CCN-owned
   `VPC to cloud connect network` trigger, 94.42%→94.57%). The ratchet stays
   **0.93** because the two-decimal floor of 0.942498 is still 0.93 (1.2498pp
   under measured) and the ceiling 0.05
   unchanged (1.96pp above measured — wide enough that one flipped negative in
   a 3-negative skill, a 1.0101pp step, does not trip it). The smallest skill
   has 3 positives, so one flipped query moves the 34-skill average by
   `1 / (3 × 34)` = **0.9804pp**; the largest (`qcloud-finops-ops`, 35 positives)
   moves it 0.0840pp. The H-53 buffer zone (1.5pp noise band + 2.5pp
   meaningful-regression band, effective floor 0.89) absorbs a single query flip
   fleet-wide, so one query edit does not redden the build — a drop below 89%
   fails (reverting the 12 Round 4 trigger edits lands at 84.45% and DOES
   fail). **Disclosed blind spot:** reverting only the Round 5 CVM/SQL-brand fix
   lands at 93.17%, which is still above 0.93 (and far above 0.89), so the gate
   ratchet alone does NOT catch a Round 5 revert — its teeth are the two
   `harness_router_test.py` pin methods and 7 mutation kills. The measured
   baseline (94.57%) is above the 0.70 target, so the
   `BELOW TARGET 70.00%` line no longer prints; the target remains the
   aspiration line the gate measures against. *(Earlier baselines: Round 1
   74.4949% / 5.1108% at 0.74 / 0.07; Round 2 77.3457% / 3.4343% at 0.77 /
   0.05; Round 3 84.4461% / 3.1313% at 0.84 / 0.05; kept in git history.)*



> **H-53 update:** `router_min_top1_accuracy` now has a buffer zone.
> Effective fail floor = `min_top1 - noise_band - meaningful_regression`
> (defaults: 0.015 + 0.025; see `assets/shared/thresholds.json`). Measured
> accuracy in `(effective_floor, min_top1)` reports `pass` with a noise-band
> note; below `effective_floor` reports `fail`. This guards against false
> positives on single-skill flips while still tripping on regressions.
> Per-skill noise bands are recomputed at runtime from query-set size; the
> 1.5pp fleet-level floor is a 95th-percentile worst case, not a guardrail
> for any single skill.

> **H-54 follow-up (intentional mentions):** `GATE_REQUIRE_EVIDENCE` also
> appears in §"Skip-aware" attribute-row (line ~175) and the surrounding
> documentation paragraphs. These describe the escape's *behaviour*, not
> how to use it; the spec §3.1 §DoD allows the inconsistency because
> removing all three would erase the documented *what-does-the-escape-do*
> guidance. The "do not use it in CI" stance lives in the runbook
> (kpi1-leak-checked-failure.md V4 paragraph) and the dedicated
> `test_kpi_gates_job_never_sets_GATE_REQUIRE_EVIDENCE` guardrail.

**Use this template to score your own KPIs.** A KPI with two ⚠️ rows
is acceptable; four is a smell. If a KPI has ⚠️ on Failure-mode-defined
AND Drift-detectable, treat it as a known-loose KPI and schedule a
tightening pass.
