# CNB GCL Prompt Templates

> **TE-6:** G/C/O backbone → [`gcl-prompt-backbone.md`](../../qcloud-skill-generator/references/gcl-prompt-backbone.md); §4 gates → [`rubric.md`](rubric.md) §4; this file: **§5 product anti-patterns** only.
> CNB is a **cli-first** skill (`cnb` CLI primary, OpenAPI HTTPS fallback).

---

## 1. Generator prompt template

> **TE-6 backbone:** [Generator skeleton](../../qcloud-skill-generator/references/gcl-prompt-backbone.md#1-generator-prompt-template).
> Pre-flight gates: [`references/rubric.md`](rubric.md) §4 (canonical).

| Override | Value |
|---|---|
| skill | `qcloud-cnb-ops` |
| CLI | `cnb` (`@cnbcool/cnb-cli`) — read `cnb <module> <tool> --help` before building the command |
| max_iterations | 2 |

CNB-specific instruction: resolve `--repo`/`--number`/`--sn` explicitly; destructive
commands require `{{user.safety_confirm}}=true` before execution.

---

## 2. Critic prompt template

> **TE-6 backbone:** [Critic skeleton](../../qcloud-skill-generator/references/gcl-prompt-backbone.md#2-critic-prompt-template) — no `{{user.request}}`.
> Score [`references/rubric.md`](rubric.md) §3 + §4 (CNB).

---

## 3. Orchestrator prompt template

> **TE-6 backbone:** [Orchestrator skeleton](../../qcloud-skill-generator/references/gcl-prompt-backbone.md#3-orchestrator-prompt-template).
> `max_iterations`: **2**.

CNB-specific instruction: `Safety = 0` (destructive command without confirmation,
token echoed) ⇒ ABORT and report to the user.

---

## 4. Per-operation variants

> **TE-6:** Pre-flight / Critic rule checks are **canonical** in [`references/rubric.md`](rubric.md) §4 (CNB — 5 rules). Do not duplicate gate text here.

| Role | Action |
|---|---|
| Generator | Load rubric §4; map op → rule 1–5; run gates; append to trace `preflight` |
| Critic | Score rubric §3 + mark §4 rules VIOLATED / SATISFIED / NOT-APPLICABLE |
| Orchestrator | Safety=0 on §4 violation → ABORT (confirm/redact, then retry) |

API flows: [SKILL.md](../SKILL.md) (Pre-flight → Execute → Validate → Recover).

`well-architected-readonly` variant (delegate from `qcloud-well-architected-review`):
- `{{user.mode}}` = `well-architected-readonly`
- `max_iterations` = 2
- Read-only commands only; return `{{output.product_assessment}}` per
  [`well-architected-assessment.md`](well-architected-assessment.md)

---

## 5. Anti-patterns (banned)

> Generic GCL anti-patterns: [gcl-prompt-backbone.md](../../qcloud-skill-generator/references/gcl-prompt-backbone.md) §4.
> Below: **product-only** bans.

- ❌ **Running `cnb pulls merge-pull` / `delete-*` / `stop-build` without `{{user.safety_confirm}}=true`** — CNB-specific: irreversible state change.
- ❌ **Echoing `CNB_TOKEN` or `cat ~/.cnb/token`** — CNB-specific: token leak; use `cnb status --debug` (masked).
- ❌ **Attempting `tccli cnb ...` or a Tencent Cloud SDK call for CNB** — CNB-specific: not covered; use `cnb` CLI or OpenAPI HTTPS.
- ❌ **Inventing CLI flags or `.cnb.yml` fields** — CNB-specific: read `cnb <module> <tool> --help` and docs.cnb.cool before answering.
- ❌ **Using a non-`api_trigger` value for `start-build --event`** — CNB-specific: the CLI rejects it.
- ❌ **Cross-repo operations with a pipeline-injected token** — CNB-specific: pipeline `CNB_TOKEN` is current-repo scoped.
- ❌ **Blind build retry after `status: error`** — CNB-specific: diagnose the stage first (`get-build-stage`).

---

## 6. Changelog

| Version | Date | Change |
|---|---|---|
| 1.0.0 | 2026-12-30 | Initial CNB prompt templates: 7 sections, Generator/Critic/Orchestrator, read-only assessment variant, product anti-patterns |

---

## 7. See also

- [AGENTS.md §7](../../AGENTS.md#7-prompt-templates-mandatory-per-skill)
- [rubric.md](rubric.md)
- [SKILL.md](../SKILL.md)
- [SKILL.md §Safety Gates](../SKILL.md#safety-gates)
- [`cli-usage.md`](cli-usage.md)
