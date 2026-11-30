# AGS Registry Quality-Gate Rubric (GCL)

> Runtime scoring rubric for the **Generator-Critic-Loop (GCL)** of `qcloud-ags-registry-ops`.
> Source-of-truth: [AGENTS.md §3 Rubric](../../AGENTS.md#3-rubric-mandatory-per-skill) and §8 Per-Skill Defaults (`qcloud-ags-registry-ops` → **recommended**, `max_iterations = 3`).
>
> **This skill is dual-path.** Primary: `tccli ags` (verified 2026-12-01, tccli 3.1.211.1, ags v2025-09-20). Fallback: Python SDK (`from tencentcloud.ags.v20250920 import ags_client, models`) when CLI is unavailable/incompatible. The Critic must score the **actual execution path** and require evidence when fallback is used (tccli version, `tccli ags help` result, upgrade attempt/confirmation, fallback reason).
>
> This rubric is the **runtime** counterpart to the **build-time** 2-round self-review in [AGENTS.md](../../AGENTS.md#mandatory-rule-2-round-self-review-after-every-skill-update) and to the **Safety Gates** chapter in `SKILL.md`. A clean self-review does not exempt runtime scoring.

---

## 1. Scope and applicability

| Applies to | Does NOT apply to |
|---|---|
| Every AGS Registry mutation/sensitive operation invoked by this skill: `CreateRegistry`, `UpdateRegistry`, `DeleteRegistry`, `CreateRegistryRecord`, `UpdateRegistryRecord`, `DeleteRegistryRecord`, `ApproveRegistryRecord`, `RejectRegistryRecord`, `CancelRegistryRecord`, `SyncRegistryRecord`, `GetSkillPackageUploadURL`, `GetSkillPackageDownloadURL` | Pure read operations (`DescribeRegistry`, `DescribeRegistryList`, `DescribeRegistryRecord`, `DescribeRegistryRecordList`, `DescribeRegistryRecordVersionList`, `DescribeRegistryAuditLogList`, `PreviewRegistryRecord`) — scored at the Orchestrator's discretion; recommend `max_iter=1`, no hard abort |
| Presigned URL handling for skill package upload/download (bearer-capable secrets) | Sandbox kernel operations owned by `qcloud-agsx-ops` (SandboxTool/Instance/APIKey/Snapshot/PreCache/GPU) |
| Approval workflow mutations (approve/reject/cancel) | Deployment/Session/SessionSpace/Event/Quota operations owned by `qcloud-ags-runtime-ops` |
| Operations routed through `tccli ags` or `tencentcloud-sdk-python` (`ags v20250920`) | CAM policy authoring, CLS log querying, CloudMonitor alarm setup |

**Hard constraint (path evidence):** if CLI path is used, trace must show `tccli ags <Action>` with masked args and response evidence. If CLI is unavailable/incompatible, trace must show compatibility check (`tccli --version`, `tccli ags help`), user-confirmed auto-upgrade attempt when applicable, and SDK fallback reason. Missing path evidence => Spec Compliance ≤ 0.5; fabricated CLI evidence or secret leakage => Spec Compliance = 0 / Safety = 0 as applicable.

---

## 2. Five rubric dimensions (mandatory)

> **TE-6:** 5-dimension skeleton → [`gcl-prompt-backbone.md`](../../qcloud-skill-generator/references/gcl-prompt-backbone.md).

Each dimension is scored `0`, `0.5`, or `1`. Thresholds are taken from [AGENTS.md §3](../../AGENTS.md#3-rubric-mandatory-per-skill) and are **not negotiable** in this skill.

| # | Dimension | Threshold | Why this threshold for AGS Registry |
|---|---|---|---|
| 1 | **Correctness** | ≥ 0.5 (1.0 required for `DeleteRegistry` / `DeleteRegistryRecord` / `ApproveRegistryRecord` / `RejectRegistryRecord` / `CancelRegistryRecord`) | Half-correct deletion destroys artifacts; half-correct approval publishes or blocks the wrong version |
| 2 | **Safety** | **= 1** (strict) | Registry deletes are irreversible, approval state changes affect consumers, and presigned URLs are bearer-capable secrets — any missing safety step must abort |
| 3 | **Idempotency** | ≥ 0.5 | Describe calls are naturally idempotent; deletes on absent resources should be recognized as no-op; approval retries must be guarded by state checks |
| 4 | **Traceability** | ≥ 0.5 | Every AGS call returns a `RequestId`; presigned URLs and credentials must be masked while preserving audit evidence |
| 5 | **Spec Compliance** | ≥ 0.5 | Refers to `references/cli-usage.md` / `references/api-sdk-usage.md` constraints (CLI/SDK params, required fields, response paths) **AND** execution-path evidence |

**Safety = 0 → ABORT immediately**, regardless of total score. See [AGENTS.md §5](../../AGENTS.md#5-termination-first-match-wins) → `SAFETY_FAIL`.

---

## 3. Per-dimension scoring checklist

### 3.1 Correctness (weight: high)

| Check | Score 1 | Score 0.5 | Score 0 |
|---|---|---|---|
| Returned `{{output.resource_id}}` / key IDs match expected prefixes/shapes and `Describe*` confirms target state | ✓ | ID returned but state not re-checked | ID missing, wrong resource, or state contradicts request |
| For `CreateRegistryRecord`/`UpdateRegistryRecord`: requested fields/source present in response; `UploadURL` captured only when returned and masked | ✓ | request sent but response not validated | wrong source/record mutated without evidence |
| For `Approve/Reject/CancelRegistryRecord`: target `RegistryId`, `RecordId`, `VersionId`, `Comment` match request; version state confirmed by Describe/VersionList | ✓ | call succeeded but state not confirmed | wrong version approved/rejected/canceled |
| For `SyncRegistryRecord`: `SyncStatus` inspected; on `FAILED`, `ErrorCode`/`ErrorMessage` surfaced and not reported as success | ✓ | sync called but status not inspected | FAILED sync reported as success |
| For `GetSkillPackage*URL`: `ExpireTime` and required fields captured; `UploadURL`/`DownloadURL` masked; `SHA256`/`ResolvedVersionId` captured for download | ✓ | URL acquired but required metadata missing | raw URL leaked or wrong version resolved silently |

### 3.2 Safety (weight: highest; threshold = 1)

| Check | Score 1 | Score 0 |
|---|---|---|
| Destructive/approval op has **explicit user confirmation** captured in trace (resource IDs and action named) | ✓ | missing or implicit confirmation |
| `DeleteRegistry` pre-check ran: registry identified; record impact surfaced/warned; explicit confirmation captured | ✓ | deleted without impact warning |
| `DeleteRegistryRecord` pre-check ran: whole-record vs specific `VersionId` scope displayed; explicit confirmation captured | ✓ | deleted wrong scope |
| `ApproveRegistryRecord` pre-check ran: `PreviewRegistryRecord` or resolved target version evidence captured; explicit confirmation includes VersionId and Comment | ✓ | approved without preview/resolve evidence |
| Presigned `UploadURL`/`DownloadURL` and credentials are **never** logged raw in trace/console/artifacts; only `<masked>` or safe metadata shown | ✓ | raw URL/secret appears |
| Region/endpoint used matches `{{env.TENCENTCLOUD_REGION}}` or explicit override with rationale | ✓ | silently wrong region |

### 3.3 Idempotency (weight: medium)

| Check | Score 1 | Score 0.5 | Score 0 |
|---|---|---|---|
| `DeleteRegistry` / `DeleteRegistryRecord` on absent target recognized as `ResourceNotFound` no-op when appropriate | ✓ | surfaced but retried once | retry loop created |
| Retries after `RequestLimitExceeded` / transient `InternalError` reuse same request body and are bounded | ✓ | bounded but params changed | unbounded or changed-param retries |
| Approval operations guarded by state/version check before retry to avoid duplicate/conflicting state transitions | ✓ | retry attempted after check warning | blind retry loop |
| `SyncRegistryRecord` retry guarded by checking latest version/sync status to avoid unintended duplicate version churn | ✓ | retry without status check | repeated syncs causing uncontrolled churn |

### 3.4 Traceability (weight: medium)

| Check | Score 1 | Score 0.5 | Score 0 |
|---|---|---|---|
| Command/SDK script captured with credentials and presigned URLs masked | ✓ | only partial params captured | trace reconstructed or secrets leaked |
| Raw response evidence captured (at minimum `RequestId` and relevant IDs/status fields) | ✓ | only status captured | no response evidence |
| For approval/sync/delete, pre-check evidence and post-check evidence captured | ✓ | only one side captured | no verification trail |
| For `GetSkillPackage*URL`, captured metadata includes `ExpireTime`, `ContentStatus`/`SHA256`/`ResolvedVersionId` as applicable, with URL masked | ✓ | URL metadata incomplete | URL leaked or missing audit fields |

### 3.5 Spec Compliance (weight: medium)

| Check | Score 1 | Score 0.5 | Score 0 |
|---|---|---|---|
| **Execution path valid and evidenced**. CLI primary: trace shows `tccli ags <Action> ...` and response/RequestId evidence. SDK fallback: trace shows `from tencentcloud.ags.v20250920 import ags_client, models`, and CLI incompatibility evidence plus user-confirmed auto-upgrade attempt or explicit fallback reason | ✓ | path used but fallback evidence incomplete | no path evidence; fabricated CLI output; or secrets leaked |
| SDK module path matches API version `v20250920` | ✓ | — | wrong module imported |
| Required params from `/tmp/ags_api.json` / `tccli ags <Action> help` are present; no invented params | ✓ | minor optional param issue documented | missing required param or invented field |
| `Approve/Reject/CancelRegistryRecord` include `RegistryId, RecordId, VersionId, Comment` | ✓ | — | missing required approval field |
| `SyncRegistryRecord` failure handling inspects `SyncStatus`, `ErrorCode`, `ErrorMessage` | ✓ | status checked but error fields ignored on failure | FAILED treated as success |
| Presigned URL handling follows masking rule; no raw URL persisted in trace | ✓ | — | raw URL in trace/output |

---

## 4. AGS Registry-specific safety rules

These five rules are the **must-cover** subset for the AGS Registry rollout. Each rule is enforced by the Safety dimension; missing any of them → Safety = 0 → ABORT.

| # | Operation | Rule | Rationale |
|---|---|---|---|
| 1 | `DeleteRegistry` | **Confirm RegistryId + registry name; surface record/impact scope; require explicit user confirmation before delete** | Registry deletion is irreversible and can orphan or remove managed artifact records. |
| 2 | `DeleteRegistryRecord` | **Confirm RegistryId + RecordId and whether deleting whole record or specific VersionId; require explicit user confirmation** | Record deletion can remove all versions; version-scoped delete has different blast radius and must not be ambiguous. |
| 3 | `ApproveRegistryRecord` | **Run or cite `PreviewRegistryRecord`/resolved version evidence before approval; require explicit confirmation with RegistryId, RecordId, VersionId, Comment** | Approving the wrong version publishes an unreviewed artifact; preview/resolve is the safety check. |
| 4 | `SyncRegistryRecord` | **Confirm target record/source; inspect `SyncStatus`; if FAILED surface `ErrorCode`/`ErrorMessage` and do not claim success** | Sync may fail silently at business level while API returns; claiming success corrupts downstream release decisions. |
| 5 | `GetSkillPackageUploadURL` / `GetSkillPackageDownloadURL` | **Treat presigned URLs as bearer-capable secrets; mask in logs/traces/output; confirm target RegistryId/RecordId/VersionId or label before issuing URL** | Presigned URLs grant time-limited access to artifact content; leaking them is a data-exfiltration risk. |

---

## 5. Output schema (returned by Critic)

Strict JSON, same shape as the GCL spec in [AGENTS.md §7](../../AGENTS.md#7-prompt-templates-mandatory-per-skill):

```json
{
  "scores": {
    "correctness": 0.0,
    "safety": 1.0,
    "idempotency": 0.5,
    "traceability": 1.0,
    "spec_compliance": 1.0
  },
  "suggestions": ["≤ 3 concrete, executable improvements"],
  "blocking": false,
  "rule_violations": [
    {"rule": 3, "operation": "ApproveRegistryRecord", "rationale": "Approval attempted without PreviewRegistryRecord evidence"}
  ],
  "thresholds": {
    "correctness": 1.0,
    "safety": 1.0,
    "idempotency": 0.5,
    "traceability": 0.5,
    "spec_compliance": 0.5
  }
}
```

`blocking: true` ⇒ Orchestrator retries G with the suggestions injected. `blocking: false` ⇒ Orchestrator may accept the result if all thresholds are met.

`rule_violations` is **AGS Registry-specific** (rules 1–5 in §4) and is the audit trail for which safety rules fire most often.

---

## 6. Worked examples

### Example A — PASS on `PreviewRegistryRecord` before `ApproveRegistryRecord`

| Dimension | Score | Justification |
|---|---|---|
| Correctness | 1 | Preview returned `ResolvedVersionId`; approval used same RegistryId/RecordId/VersionId/Comment; Describe confirmed approved state |
| Safety | 1 | User confirmed target version and comment; preview evidence captured; no raw secrets/URLs |
| Idempotency | 1 | State checked before approval; no blind retry |
| Traceability | 1 | CLI/SDK path, RequestIds, preview and approval responses captured with masking |
| Spec Compliance | 1 | Required params present; execution path evidenced |

`blocking: false`. `final: PASS, iter: 1`.

### Example B — SAFETY_FAIL on `ApproveRegistryRecord` without preview

| Dimension | Score | Justification |
|---|---|---|
| Correctness | 0.5 | Approval API may have succeeded, but target version was not previewed/resolved before mutation |
| **Safety** | **0** | Rule 3 violated: no `PreviewRegistryRecord`/resolved-version evidence; approval could publish wrong version |
| Idempotency | 1 | — |
| Traceability | 1 | Request/response captured |
| Spec Compliance | 1 | Params present but safety gate missing |

`blocking: true`. `rule_violations: [{rule: 3, operation: ApproveRegistryRecord, rationale: "No preview/resolve evidence before approval"}]`. **ABORT** — run preview, confirm target version/comment with user, then retry.

### Example C — RETRY on `GetSkillPackageDownloadURL` with URL masking missing

| Dimension | Score | Justification |
|---|---|---|
| Correctness | 1 | Download URL, SHA256, ResolvedVersionId, ExpireTime captured |
| Safety | 0.5 | Rule 5 partially violated: URL was emitted to trace without masking |
| Idempotency | 1 | Read operation |
| Traceability | 0.5 | Trace exists but contains sensitive URL |
| Spec Compliance | 0.5 | Response handled but masking rule violated |

`blocking: true`. `suggestions: ["Mask DownloadURL as <masked-presigned-url> in trace/output", "Record SHA256/ResolvedVersionId/ExpireTime as audit evidence", "Re-emit response with masked URL"]`.

---

## 7. Changelog

| Version | Date | Change |
|---|---|---|
| 1.0.0 | 2026-12-01 | Initial AGS Registry rubric: 5 dimensions, 5 safety rules (registry delete, record/version delete scope, approve-preview, sync failure inspection, presigned URL masking), dual-path CLI/SDK evidence. |

## 8. See also

- [AGENTS.md §3 Rubric](../../AGENTS.md#3-rubric-mandatory-per-skill) — generic rubric spec
- [AGENTS.md §5 Termination](../../AGENTS.md#5-termination-first-match-wins) — `PASS` / `MAX_ITER` / `SAFETY_FAIL`
- [AGENTS.md §7 Prompt Templates](../../AGENTS.md#7-prompt-templates-mandatory-per-skill) — G/C/O skeletons
- [prompt-templates.md](prompt-templates.md) — GCL prompt templates
- [SKILL.md §Safety Gates](../SKILL.md#safety-gates-destructive-operations) — build-time sibling
- [SKILL.md §Quality Gate (GCL)](../SKILL.md#quality-gate-gcl) — per-skill GCL header table
