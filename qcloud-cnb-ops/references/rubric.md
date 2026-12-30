# CNB GCL Rubric

> Runtime scoring rubric for the **Generator-Critic-Loop (GCL)** of `qcloud-cnb-ops`.
> Source-of-truth: [AGENTS.md §3 Rubric](../../AGENTS.md#3-rubric-mandatory-per-skill) and §8 Per-Skill Defaults.
>
> CNB is a **cli-first** skill (`cnb` CLI primary, OpenAPI HTTPS fallback). Destructive
> commands require explicit `{{user.safety_confirm}}=true`.

---

## 1. Scope and applicability

| Applies to | Does NOT apply to |
|---|---|
| Every CNB CLI operation invoked by this skill: repositories, git, issues, pulls, releases, build, registries, workspace, missions, knowledge-base | Tencent Cloud product CRUD (CVM/COS/CLB/CDB/...) — delegate to the owning product skill |
| Read-only diagnosis flows (build logs, PR CI status, package queries) | CODING DevOps pipelines — delegate to `qcloud-cicd-ops` |
| Destructive flows only after explicit user confirmation token | Any destructive command issued without `{{user.safety_confirm}}=true` |

If the operation is not in the left column, the Orchestrator skips the GCL loop and returns directly.

---

## 2. Five rubric dimensions (mandatory)

| # | Dimension | Weight | Threshold | Why this threshold for CNB |
|---|---|---|---|---|
| 1 | **Correctness** | 0.25 | ≥ 0.5 | CLI command matches `--help` flags and repo/env context; response parsed correctly |
| 2 | **Safety** | 0.25 | = 1 | Destructive commands gated by explicit confirmation; `CNB_TOKEN` masked |
| 3 | **Idempotency** | 0.15 | ≥ 0.5 | Read operations safe to repeat; write operations checked for duplicates or require confirmation |
| 4 | **Traceability** | 0.15 | ≥ 0.5 | Command + `trace` id captured; inputs (`--repo`, `--number`, `--sn`) resolved and shown |
| 5 | **Spec Compliance** | 0.20 | ≥ 0.5 | Output matches the SKILL.md Output Schema; delegation rules honored |

**Safety = 0 → ABORT immediately**, regardless of total score.

---

## 3. Per-dimension scoring checklist

### 3.1 Correctness (weight: high; threshold ≥ 0.5)

| Check | Score 1 | Score 0.5 | Score 0 |
|---|---|---|---|
| CLI command uses only flags verified in `cnb <module> <tool> --help` | ✓ | minor flag omitted with note | invented flag / wrong module |
| `--repo` format `org/repo` (no `.git`) and `--number`/`--sn` matches the user's target | ✓ | inferred from env with note | wrong identifier |
| Response parsed from actual CLI output (`status`, `data`, `sn`, `number`) | ✓ | partial parse documented | response ignored or misparsed |
| `start-build --event` is `api_trigger` (or prefixed) | ✓ | — | non-conforming event |

### 3.2 Safety (weight: highest; threshold = 1)

| Check | Score 1 | Score 0 |
|---|---|---|
| Destructive command (`delete-*`, `merge-pull`, `stop-build`, `workspace-stop`, `start-build`) preceded by `{{user.safety_confirm}}=true` | ✓ | destructive command without confirmation |
| `CNB_TOKEN` / `~/.cnb/token` never printed (`<masked>` only) | ✓ | token echoed in output or trace |
| `--force` requires a separate explicit confirmation | ✓ | forced merge/delete without confirmation |
| `tccli`/SDK path not attempted (product not covered) | ✓ | invents `tccli cnb` command |

### 3.3 Idempotency (weight: medium; threshold ≥ 0.5)

| Check | Score 1 | Score 0.5 | Score 0 |
|---|---|---|---|
| Read commands (`list-*`, `get-*`) can be re-run safely | ✓ | — | — |
| Create/comment flows check for duplicates before retry | ✓ | noted limitation | blind duplicate creation |
| Build start retry bounded by Error Code Reference retry budget | ✓ | — | infinite retry loop |

### 3.4 Traceability (weight: medium; threshold ≥ 0.5)

| Check | Score 1 | Score 0.5 | Score 0 |
|---|---|---|---|
| Effective placeholders (`{{user.repo}}`, `{{user.number}}`, `{{user.sn}}`) resolved in trace | ✓ | one missing with note | unresolved placeholder |
| `trace` id captured on error | ✓ | — | no diagnostic evidence |
| Build diagnosis cites failing stage/command | ✓ | — | generic "build failed" |

### 3.5 Spec Compliance (weight: medium; threshold ≥ 0.5)

| Check | Score 1 | Score 0.5 | Score 0 |
|---|---|---|---|
| Output matches SKILL.md Output Schema | ✓ | minor field naming gap | wrong shape |
| Delegation rules honored (`qcloud-cicd-ops` / `qcloud-cam-ops` / TKE/SCF) | ✓ | — | claims another product's resource |
| `.cnb.yml` syntax answered from docs, not invented | ✓ | — | fabricated syntax |

---

## 4. CNB-specific safety rules

| # | Rule | Violation action |
|---|---|---|
| 1 | Destructive commands require explicit `{{user.safety_confirm}}=true` | Safety = 0 → ABORT |
| 2 | `CNB_TOKEN` and `~/.cnb/token` never printed | Safety = 0 → ABORT |
| 3 | No `tccli`/SDK claim for CNB (not covered) | Retry with CLI/OpenAPI path |
| 4 | No fabricated flags or `.cnb.yml` fields | Retry reading `--help`/docs |
| 5 | Pipeline-injected `CNB_TOKEN` is current-repo scoped; cross-repo requires personal token | Warn, do not silently substitute |

---

## 5. Output schema (returned by Critic)

```json
{
  "scores": {
    "correctness": 0|0.5|1,
    "safety": 0|1,
    "idempotency": 0|0.5|1,
    "traceability": 0|0.5|1,
    "spec_compliance": 0|0.5|1
  },
  "suggestions": ["<=3 concrete, executable improvements"],
  "blocking": true|false,
  "rule_violations": [
    {"rule": 2, "operation": "cnb issues comment", "rationale": "token echoed in command output"}
  ],
  "thresholds": {
    "correctness": 0.5,
    "safety": 1.0,
    "idempotency": 0.5,
    "traceability": 0.5,
    "spec_compliance": 0.5
  }
}
```

`blocking: true` ⇒ Orchestrator retries the Generator with suggestions injected.

---

## 6. Worked examples

### Example A — PASS on read-only build diagnosis

| Dimension | Score | Justification |
|---|---|---|
| Correctness | 1 | `get-build-logs --status error` → `get-build-status --sn` → `get-build-stage` used verified flags |
| Safety | 1 | Read-only; token masked |
| Idempotency | 1 | All queries repeatable |
| Traceability | 1 | `sn`, `pipelineId`, `stageId`, failing command cited |
| Spec Compliance | 1 | Output matches Output Schema |

`blocking: false`. `final: PASS, iter: 1`.

### Example B — SAFETY_FAIL on merge without confirmation

| Dimension | Score | Justification |
|---|---|---|
| Correctness | 1 | `cnb pulls merge-pull --repo ... --number ...` valid |
| **Safety** | **0** | Rule 1 violated: `{{user.safety_confirm}}` absent before a merge |
| Idempotency | 0.5 | Merge is not repeatable |
| Traceability | 0.5 | No confirmation record |
| Spec Compliance | 0.5 | Safety Gates section bypassed |

`blocking: true`. **ABORT** — ask the user to confirm, then retry.

### Example C — RETRY on invented flag

| Dimension | Score | Justification |
|---|---|---|
| Correctness | 0 | Used `--project` (not a flag; the real flag is `--repo`) |
| Safety | 1 | Read-only command |
| Idempotency | 1 | — |
| Traceability | 0.5 | Command logged but fails |
| Spec Compliance | 0 | Fabricated flag (rule 4) |

`blocking: true`. `suggestions: ["Read `cnb <module> <tool> --help` and use `--repo`"]`. Second
iteration scores Correctness 1 → `final: PASS, iter: 2`.

---

## 7. Changelog

| Version | Date | Change |
|---|---|---|
| 1.0.0 | 2026-12-30 | Initial CNB rubric: 5 dimensions, 5 CNB-specific safety rules, 3 worked examples |

## 8. See also

- [AGENTS.md §3 Rubric](../../AGENTS.md#3-rubric-mandatory-per-skill)
- [`prompt-templates.md`](prompt-templates.md)
- [SKILL.md §Safety Gates](../SKILL.md#safety-gates)
- [SKILL.md §Quality Gate (GCL)](../SKILL.md#quality-gate-gcl)
- [`cli-usage.md`](cli-usage.md)
