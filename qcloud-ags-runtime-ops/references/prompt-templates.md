# AGS Runtime GCL Prompt Templates

> **TE-6:** G/C/O → [`gcl-prompt-backbone.md`](../../qcloud-skill-generator/references/gcl-prompt-backbone.md); §4 gates → [`rubric.md`](rubric.md) §4; this file: **§5 product anti-patterns** only.

---

## 1. Generator prompt template

> **TE-6 backbone:** [Generator skeleton](../../qcloud-skill-generator/references/gcl-prompt-backbone.md#1-generator-prompt-template).
> Pre-flight gates: [`references/rubric.md`](rubric.md) §4 (canonical).

| Override | Value |
|---|---|
| skill | `qcloud-ags-runtime-ops` |
| CLI | `tccli ags help` / `tccli ags <Action>` |
| max_iterations | 3 |
- **Dual-path** — CLI primary, SDK fallback with compatibility evidence

Load rubric §4 before Execute; append gate results to trace `preflight`.

Template variables: `{{env.TENCENTCLOUD_SECRET_ID}}`, `{{env.TENCENTCLOUD_SECRET_KEY}}`, `{{env.TENCENTCLOUD_REGION}}`, `{{user.*}}`, `{{output.*}}`.

---

## 2. Critic prompt template

> **TE-6 backbone:** [Critic skeleton](../../qcloud-skill-generator/references/gcl-prompt-backbone.md#2-critic-prompt-template) — no `{{user.request}}`.
> Score [`references/rubric.md`](rubric.md) §3 + §4 (AGS Runtime).

Critic receives only `{{output.operation_intent}}`, `{{output.generator_output}}`, `{{output.trace}}`, `{{output.rubric}}`. Critic is read-only and must never mutate resources.

---

## 3. Orchestrator prompt template

> **TE-6 backbone:** [Orchestrator skeleton](../../qcloud-skill-generator/references/gcl-prompt-backbone.md#3-orchestrator-prompt-template).
> `max_iterations`: **3**.

Decision flow (first match wins):
1. Safety = 0 or rule 1-5 violation => **ABORT**
2. `current_iter >= max_iterations` => return best-so-far + unresolved items
3. All thresholds met => **PASS**
4. Otherwise => **RETRY** with Critic suggestions injected

---

## 4. Per-operation variants

> **TE-6:** Pre-flight / Critic rule checks are **canonical** in [`references/rubric.md`](rubric.md) §4. Do not duplicate gate text here.

| Role | Action |
|---|---|
| Generator | Load rubric §4; map op → rule 1–5; run gates; append to trace `preflight` |
| Critic | Score rubric §3 + mark §4 rules VIOLATED / SATISFIED / NOT-APPLICABLE |
| Orchestrator | Safety=0 on §4 violation (destructive/sensitive) → ABORT; read-only: rubric §2 |

| Operation | Rule(s) | Variant note |
|---|---:|---|
| `DeleteDeployment` | 1 | Confirm DeploymentId/name; `DescribeDeployment` pre-check; warn running instances affected |
| `DeleteSessionSpace` | 2 | Confirm SpaceId/name; warn non-empty/protected default; check contents before delete |
| `DeleteSession` | 3 | Confirm SpaceId/UserId/SessionId[/AgentId]; warn irreversible history loss |
| `ModifyDeployment` | 4 | Before/after diff for ScalingConfiguration/LifecycleConfiguration/Tags; warn running instances affected |
| `AcquireDeploymentToken` | 5 | Mask token in trace/output; never persist raw token; record ExpiresAt |
| `AppendEvent` | — | Check EventId uniqueness intent; `InvalidParameter.EventIdDuplicate` is not a blind-retry case |
| `CreateSession` | — | Handle `InvalidParameter.SessionIdDuplicate`; do not blind-retry same SessionId |
| `Describe*` / `DescribeQuotaOverview` | — | Read-only; max_iter=1, no hard abort |

API flows: [SKILL.md](../SKILL.md) (Pre-flight → Execute → Verify → Recover).

---

## 5. Anti-patterns (banned)

> Generic GCL anti-patterns: [../../qcloud-skill-generator/references/gcl-prompt-backbone.md](../../qcloud-skill-generator/references/gcl-prompt-backbone.md) §4.
> Below: **product-only** bans.

- ❌ **CLI fallback without evidence** — If `tccli ags` is unavailable/incompatible, record `tccli --version`, `tccli ags help` result, user-confirmed auto-upgrade attempt, and re-verification/fallback reason. Silent path switching or fabricated CLI evidence => Spec Compliance = 0.
- ❌ **Logging raw deployment token** — `AcquireDeploymentToken` returns a secret token. Echoing it to trace, console, or persistent log is credential exposure. Only `<masked>` or `tok-****<last4>` is acceptable. Raw token in trace => Safety = 0.
- ❌ **Deleting SessionSpace without non-empty/protected check** — `DeleteSessionSpace` on a non-empty space fails with `ResourceInUse.SessionSpaceNotEmpty`; default space may be protected. Skipping pre-check/warning => Safety = 0 (rule 2).
- ❌ **Modifying deployment scaling/lifecycle without diff** — `ModifyDeployment` can change running instance capacity/idle behavior. Missing before/after diff and confirmation => Safety = 0 (rule 4).
- ❌ **Blind retry on EventIdDuplicate** — `AppendEvent` with duplicate `EventId` returns `InvalidParameter.EventIdDuplicate`. Retrying same EventId is not idempotent recovery; inspect intent and use a new EventId only when appropriate.
- ❌ **Blind retry on SessionIdDuplicate** — `CreateSession` with duplicate `SessionId` returns `InvalidParameter.SessionIdDuplicate`. Do not loop with same SessionId; choose explicit reuse or new SessionId.
- ❌ **Credential literal in source** — `SecretId/SecretKey` literals in scripts/commands are secret leaks. Use env vars. Literal credential => Safety = 0.
- ❌ **Swallowing `TencentCloudSDKException` without inspecting `e.code`** — `Code`/`Message`/`RequestId` drive HALT vs retry. Bare `except Exception: pass` => Spec Compliance = 0.
- ❌ **Critic sees raw user request** — Critic sees only `{{output.operation_intent}}`, `{{output.generator_output}}`, `{{output.trace}}`, `{{output.rubric}}`.
- ❌ **Shared G/C context** — Generator and Critic must run in isolated sessions/sub-agents.
- ❌ **Critic mutates resources** — Critic is read-only; no SDK/tccli mutation calls.
- ❌ **Safety=0 downgraded** — Safety=0 or rule 1-5 violation emits ABORT immediately.
- ❌ **Trace not persisted** — Write trace even on ABORT.
- ❌ **Auto-upgrading tccli without explicit confirmation** — Report current version, proposed command, get explicit confirmation, then verify.

---

## 6. Changelog

| Version | Date | Change |
|---|---|---|
| 1.0.0 | 2026-12-01 | Initial AGS Runtime GCL prompt templates: 7 sections, 5 safety rules, dual-path CLI/SDK, runtime-specific anti-patterns for deployment/session-space/session delete, deployment modify diff, token masking, and EventId/SessionId duplicate handling. |

---

## 7. See also

- [AGENTS.md §7 Prompt Templates](../../AGENTS.md#7-prompt-templates-mandatory-per-skill)
- [AGENTS.md §3 Rubric](../../AGENTS.md#3-rubric-mandatory-per-skill)
- [AGENTS.md §5 Termination](../../AGENTS.md#5-termination-first-match-wins)
- [rubric.md](rubric.md)
- [SKILL.md](../SKILL.md)
- [cli-usage.md](cli-usage.md)
- [api-sdk-usage.md](api-sdk-usage.md)
- [`qcloud-agsx-ops/references/prompt-templates.md`](../../qcloud-agsx-ops/references/prompt-templates.md) — sibling sandbox-kernel templates
