# KPI#7 Failure Runbook — router confusion matrix (propensity / selection-rate gate)

The router `top1_accuracy` is this repo's propensity metric (non-named request →
owning skill selection rate). This gate is wired as a blocking CI step
(`.github/workflows/validate-skills.yml`, job `kpi-gates`), so a drop below the
ratchet fails the build instead of only landing in a dashboard.

## Symptom

`make kpi-gates` shows:

```
❌ fail | KPI#7 router confusion matrix | missing skill-registry.json; run build_skill_registry --emit first
❌ fail | KPI#7 router confusion matrix | no skill produced a confusion matrix (missing eval_queries.json everywhere)
❌ fail | KPI#7 router confusion matrix | 16/33 skills scored; avg top1=48.10% avg misdelegation=5.11%; unmeasured: … — below ratchet 60.00%
❌ fail | KPI#7 router confusion matrix | 33/33 skills scored; avg top1=74.49% avg misdelegation=9.00%; unmeasured: none — above misdelegation ceiling 9.00%
❌ fail | KPI#7 router confusion matrix | only 12/33 skills are scoreable (need >= half); unmeasured: qcloud-agsx-ops, …
❌ fail | KPI#7 router confusion matrix | registry has 32 skill(s), below the recorded floor of 33; …
```

Or — when KPI#7 passes but the avg `top1_accuracy` drops sharply vs
`audit-results/router-confusion.json` history — the gate is thresholded
(`assets/shared/thresholds.json`: ratchet 0.93, misdelegation ceiling 0.05,
target 0.70) and **blocks CI**, so a drop below the ratchet fails the build
while a drop that stays above it is only visible in the detail string and the
trend.

The router scores the registry's metadata-only `routing_signals` (backtick API
names) plus frontmatter `trigger_phrases`, never the `intent` labels harvested
from `eval_queries.json`: that file IS the graded corpus, so a router that read
it would be marking its own answer sheet. The legacy `intent_keywords` field
still carries those labels for `SkillRegistry.route()` (the runtime router, whose
zero-code contract the M3 stub test pins), but the measured router prefers
`routing_signals`.

Both arms are averaged over **scoreable** skills — those with a confusion
matrix *and* which the router can actually return
(`harness_router.routable_skill_names`: a unique intent keyword, a frontmatter
`trigger_phrase`, or a unique product alias). A skill the router structurally
cannot return scores a 0.0 on both arms, so it is excluded and named in
`unmeasured:`. With frontmatter `trigger_phrases` wired in, 33 of 33 registry
skills are routable (`unmeasured: none`), so nothing is diluted. If `unmeasured:`
grows past half the registry the gate fails outright rather than report a green
average over a minority. The registry itself is floored too
(`router_min_registry_skills` = 33): deleting a skill the router cannot route
would otherwise raise both averages, so a shrunken registry fails.

The ratchet is set by the Round 4 measurement (12-skill trigger vocabulary
on top of the Round 3 vendor filter + label fix): 0.93 stays 1.2498pp under
the current measured 94.2498% avg top1 (Round 7 suppressed the generic `"api"`
match in `_trigger_score` while keeping phrase denominators — 3 fixed / 0 broke;
Round 5 added `snapshot backup` on CVM and a narrow whole-token guard for
`MySQL`/`PostgreSQL` — CVM 76.92% -> 88.46%, 4 fixed / 0 broke; bare `SSD`,
`disk size` and `attach ssd` were rejected because held-out probes showed they
steal standalone CBS SSD/disk queries). Because
reverting only Round 5 lands at 93.17% (still >= 0.93), the ratchet alone cannot
catch a Round 5 revert; the two pin test methods in `harness_router_test.py`
are the guard. The misdelegation ceiling 0.05 stays
1.8687pp above the measured 3.1313%. (Round 3 was 0.84 on 84.4461% / 3.1313%;
Round 2 0.77 on 77.3457% / 3.4343%; Round 1 0.74 on 74.4949% / 5.1108%.) The
smallest skill has 3 positives and 3
negatives, so one flipped query moves the 33-skill average by `1 / (3 × 33)` =
1.0101pp — on either arm. The H-53 buffer zone (1.5pp noise band + 2.5pp
meaningful-regression band, effective floor 0.89) absorbs a single flip on the
top1 arm, and the ceiling's 1.8687pp headroom absorbs it on the misdelegation
arm, so a one-query edit does not trip the build on either.
A first-time KPI#7 failure below the 0.89 effective floor is still worth reading
as "something larger than a single query moved" — read the diff before touching
`thresholds.json`, and remember that lowering a ratchet without a runbook note is
a KPI weakening, not a fix.

## First diagnosis

```bash
ls qcloud-*-ops/assets/eval_queries.json | wc -l   # expect 33
ls audit-results/router-confusion.json              # expect exists after first run
```

## Root cause variants

**V1: eval_queries.json missing for some skill.** `check_kpi_gates.py`
records `{"skipped": "no eval_queries.json"}` for any skill without the
file. Bootstrap:

```bash
cp qcloud-cvm-ops/assets/eval_queries.json qcloud-XXX-ops/assets/
# then edit intent/query pairs to match this skill's domain
```

**V2: skill-registry.json missing.** `kpi7_router_confusion` runs
`build_skill_registry.py --emit` itself; if that fails (e.g.
SKILL.md frontmatter unparseable), the registry is never written.
Fix: read the `build_skill_registry --emit` stderr first.

**V3: Intent keywords too narrow** *(historical — largely resolved by
frontmatter `trigger_phrases`).* Before trigger phrases were wired into the
router, avg top1_accuracy < 0.5 meant `intent_keywords` were too sparse to
disambiguate because the router matched only CamelCase API names. The current
signal source is the trigger clause the author already writes in the SKILL.md
frontmatter `description` — `User mentions …`, `Triggers on keywords: …` or
`Activates on keywords: …` — plus a top-level `keywords:` list where present
(parsed by `scripts/skill_registry.py::_frontmatter_triggers`; the measured
router also scores metadata-only `routing_signals`, i.e. the description's
backtick API names):

```yaml
# qcloud-XXX-ops/SKILL.md frontmatter
description: ... User mentions <product>, <中文关键词>, <query phrases>, or describes ...
keywords: [<optional extra phrases>]   # top-level list also honoured
```

**V4: skill-registry.json stale.** A new skill was added but `make
registry` was not re-run. Add `registry` to the `all` target's
dependencies — actually, `check_kpi_gates.py` already calls
`--emit` inline; this is rare.

The registry artifact `audit-results/skill-registry.json` is **gitignored**, so
a stale local copy (emitted before `trigger_phrases` or `routing_signals`
existed) is a normal state. The gate detects it (`registry_lacks_router_keys`:
any skill entry missing `trigger_phrases` OR `routing_signals`) and auto-rebuilds
it via `build_skill_registry.py --emit` before scoring, so the measurement
always uses the current router definition.

**V5: too few skills are scoreable** *(resolved for the current fleet: 33/33
routable via trigger phrases).* The detail reads `only N/33 skills are
scoreable (need >= half)` and names them. A skill becomes unscoreable when its
`eval_queries.json` is missing *or* the router cannot return it
(`harness_router.routable_skill_names` — no unique intent keyword, no frontmatter
`trigger_phrase`, no unique product alias), so it measures nothing.

```bash
# who is unmeasured, and why?
# a skill is unroutable when it has no routing_signals / intent_keywords and no
# trigger_phrases AND (no product_name, or that alias is shared by >1 skill) —
# mirror harness_router.routable_skill_names. The shared-alias arm needs the
# registry's other rows, so do it in python:
#   python3 -c "import sys,json;sys.path.insert(0,'scripts');import harness_router as h;
#   r=json.load(open('audit-results/skill-registry.json'));
#   print(sorted(s['name'] for s in r['skills'] if s['name'] not in h.routable_skill_names(r)))"
jq -r '.skills[] | select((((.routing_signals // .intent_keywords // []) | length)==0) and ((.trigger_phrases // []) | length)==0) | .name' audit-results/skill-registry.json
```

Fix: add the description trigger clause (`User mentions …` / `Triggers on
keywords: …` / `Activates on keywords: …`) or a top-level `keywords:` list to
that skill's SKILL.md frontmatter — the same edit that fixes V3. The gate does not let you fix it by deleting eval_queries.json.

**V6: the registry shrank.** The detail reads `registry has N skill(s), below the
recorded floor of 33`. Both KPI#7 guards are relative to the fleet, so deleting a
skill the router cannot route raises both averages — that is not a routing
improvement, it is a deleted measurement.

```bash
ls -d qcloud-*-ops | wc -l    # expect 33
```

Fix: restore the deleted skill directory (and make it routable — V3/V5), or, if
the removal is deliberate, lower `router_min_registry_skills` in
`assets/shared/thresholds.json` **in the same commit** and say so in the runbook
note. Never lower it to turn this row green on its own.

## Fix command

```bash
# Standard recovery
make registry          # refresh audit-results/skill-registry.json
make kpi-gates         # re-run gate
```

## Verification

```bash
make kpi-gates | grep KPI#7
# expect: ✅ pass — "<N>/33 skills scored; avg top1=X.XX% avg misdelegation=Y.YY%; unmeasured: …"
#         plus "(BELOW TARGET 70.00% — …)" only while the router is below target
diff <(jq -S . audit-results/router-confusion.json) /tmp/last-known.json
# expect: small delta, not a cliff
```

See also: [kpi-pattern.md § Case study](../kpi-pattern.md#case-study-scoring-qcloud-skills-kpis-against-the-8-attributes) for what
counts as a healthy baseline. Today (measured against owning-skill ground truth,
not the phantom `intent` key, over all 33 routable skills): avg top1=94.25%,
misdelegation=3.13% over 33/33 scoreable skills; 4.14% of queries route
nowhere (`fallback` in `audit-results/router-confusion.json`). The ratchet is
0.93, the misdelegation ceiling 0.05, the target 0.70 (now above target, so the
BELOW TARGET gap line no longer prints).
