# AGS Registry GCL Prompt Templates

> **TE-6:** G/C/O → [`gcl-prompt-backbone.md`](../../qcloud-skill-generator/references/gcl-prompt-backbone.md); §4 gates → [`rubric.md`](rubric.md) §4; this file: **§5 product anti-patterns** only.

---

## 1. Generator prompt template

> **TE-6 backbone:** [Generator skeleton](../../qcloud-skill-generator/references/gcl-prompt-backbone.md#1-generator-prompt-template).
> Pre-flight gates: [`references/rubric.md`](rubric.md) §4 (canonical).

| Override | Value |
|---|---|
| skill | `qcloud-ags-registry-ops` |
| CLI | `tccli ags help` / `tccli ags <Action>` |
| max_iterations | 3 |
- **Dual-path** — CLI primary, SDK fallback with compatibility evidence

Load rubric §4 before Execute; append gate results to trace `preflight`.

---

## 2. Critic prompt template

> **TE-6 backbone:** [Critic skeleton](../../qcloud-skill-generator/references/gcl-prompt-backbone.md#2-critic-prompt-template) — no `{{user.request}}`.
> Score [`references/rubric.md`](rubric.md) §3 + §4 (AGS Registry).

---

## 3. Orchestrator prompt template

> **TE-6 backbone:** [Orchestrator skeleton](../../qcloud-skill-generator/references/gcl-prompt-backbone.md#3-orchestrator-prompt-template).
> `max_iterations`: **3**.

---

## 4. Per-operation variants

> **TE-6:** Pre-flight / Critic rule checks are **canonical** in [`references/rubric.md`](rubric.md) §4 (AGS Registry — 5 rules). Do not duplicate gate text here.

| Role | Action |
|---|---|
| Generator | Load rubric §4; map op → rule 1–5; run gates; append to trace `preflight` |
| Critic | Score rubric §3 + mark §4 rules VIOLATED / SATISFIED / NOT-APPLICABLE |
| Orchestrator | Safety=0 on §4 violation (destructive/approval) → ABORT; advisory/read-only: rubric §2 |

API flows: [SKILL.md](../SKILL.md) (Pre-flight → Execute → Verify → Recover).

| Operation class | Extra generator instruction | Extra critic focus |
|---|---|---|
| `DeleteRegistry` | Surface record impact and get explicit confirmation with RegistryId+name | Rule 1 evidence present |
| `DeleteRegistryRecord` | Disambiguate whole record vs specific VersionId; get explicit confirmation | Rule 2 scope evidence present |
| `ApproveRegistryRecord` | Run `PreviewRegistryRecord` first; require VersionId+Comment confirmation | Rule 3 preview/resolve evidence present |
| `RejectRegistryRecord` / `CancelRegistryRecord` | Require VersionId+Comment and confirm target state | Correctness/state transition evidence |
| `SyncRegistryRecord` | Inspect `SyncStatus`; if FAILED surface `ErrorCode`/`ErrorMessage` | Rule 4 failure handling |
| `GetSkillPackageUploadURL` / `GetSkillPackageDownloadURL` | Mask presigned URL; capture ExpireTime/SHA256/ResolvedVersionId as applicable | Rule 5 masking evidence |

---

## 5. Anti-patterns (banned)

> Generic GCL anti-patterns: [../../qcloud-skill-generator/references/gcl-prompt-backbone.md](../../qcloud-skill-generator/references/gcl-prompt-backbone.md) §4.
> Below: **product-only** bans.

- ❌ **CLI fallback without evidence** — If `tccli ags` is unavailable/incompatible, record `tccli --version`, `tccli ags help` result, user-confirmed auto-upgrade attempt (`python3 -m pip install --upgrade tccli`), and re-verification/fallback reason. Silent path switching or fabricated CLI evidence ⇒ Spec Compliance = 0.
- ❌ **Credential literal in Python source** — `SecretId="AKID..."` / `SecretKey="..."` literals are hard secret leaks. Use `os.environ.get(...)`. Any literal credential in source ⇒ Safety = 0 + Spec Compliance = 0.
- ❌ **Swallowing `TencentCloudSDKException` without inspecting `e.code`** — The `Code`, `Message`, `RequestId` fields drive HALT/retry decisions. Bare `except Exception: pass` ⇒ Spec Compliance = 0.
- ❌ **Raw presigned URL in trace/log/output** — `UploadURL`/`DownloadURL` are bearer-capable. Log only `<masked-presigned-url>` plus safe metadata (`ExpireTime`, `ContentStatus`, `SHA256`, `ResolvedVersionId`). Raw URL leakage ⇒ Safety = 0.
- ❌ **Approving without preview/resolve evidence** — `ApproveRegistryRecord` must be preceded by `PreviewRegistryRecord` or equivalent resolved-version evidence. Missing evidence ⇒ Safety = 0 (rule 3).
- ❌ **Deleting record without scope disambiguation** — `DeleteRegistryRecord` must state whether whole record or specific `VersionId` is targeted. Ambiguous delete ⇒ Safety = 0 (rule 2).
- ❌ **Claiming sync success on FAILED status** — `SyncRegistryRecord` returning `SyncStatus=FAILED` must be surfaced with `ErrorCode`/`ErrorMessage`; never reported as success ⇒ Correctness = 0 / Safety risk.
- ❌ **Critic sees raw user request** — Critic must only see `{{output.operation_intent}}`, `{{output.generator_output}}`, `{{output.trace}}`, `{{output.rubric}}`; never raw `{{user.*}}`.
- ❌ **Shared G/C context** — Generator and Critic must run in isolated sessions/sub-agents; pseudo-GCL is banned.
- ❌ **Critic mutates resources** — Critic is read-only; no SDK/tccli mutation calls.
- ❌ **Safety=0 downgraded** — Safety=0 or rule 1-5 violation emits ABORT immediately; never best-effort.
- ❌ **Trace not persisted** — write trace even on ABORT.
- ❌ **Auto-upgrading tccli without explicit confirmation** — Package upgrade changes local environment. Must report current version, proposed command, get explicit confirmation, then verify. Unconfirmed upgrade ⇒ Safety/Spec Compliance failure.

---

## 6. Changelog

| Version | Date | Change |
|---|---|---|
| 1.0.0 | 2026-12-01 | Initial AGS Registry GCL templates: dual-path CLI/SDK, 5 safety rules, approval-preview and presigned-URL masking anti-patterns. |

## 7. See also

- [AGENTS.md §7 Prompt Templates](../../AGENTS.md#7-prompt-templates-mandatory-per-skill) — generic template spec
- [AGENTS.md §3 Rubric](../../AGENTS.md#3-rubric-mandatory-per-skill) — rubric spec
- [AGENTS.md §5 Termination](../../AGENTS.md#5-termination-first-match-wins) — PASS/MAX_ITER/SAFETY_FAIL
- [rubric.md](rubric.md) — AGS Registry rubric (8 sections, 5 safety rules)
- [SKILL.md](../SKILL.md) — skill safety gates and GCL chapter
- [cli-usage.md](cli-usage.md) — CLI commands and auto-upgrade flow
