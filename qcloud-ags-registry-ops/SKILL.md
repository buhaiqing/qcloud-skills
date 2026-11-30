---
name: qcloud-ags-registry-ops
description: >-
  Use when the user asks to operate Tencent Cloud Agent Runtime (AGS) Registry resources,
  including creating, describing, updating, or deleting registries and registry records;
  approving, rejecting, canceling, previewing, or syncing record versions; listing audit logs
  and record versions; or obtaining skill package upload/download URLs. Covers Registry,
  CloudRecord, CloudRecordVersion, approval workflow, sync, and skill package artifact transfer.
  Activates on keywords: AGS Registry, 注册表, Registry记录, 记录版本, 审批, skill package,
  上传地址, 下载地址, registry audit, 版本预览. Triggers on API names: CreateRegistry,
  DescribeRegistry, DescribeRegistryList, UpdateRegistry, DeleteRegistry, CreateRegistryRecord,
  DescribeRegistryRecord, DescribeRegistryRecordList, UpdateRegistryRecord, DeleteRegistryRecord,
  DescribeRegistryRecordVersionList, ApproveRegistryRecord, RejectRegistryRecord,
  CancelRegistryRecord, PreviewRegistryRecord, SyncRegistryRecord, DescribeRegistryAuditLogList,
  GetSkillPackageUploadURL, GetSkillPackageDownloadURL. Not for sandbox tools/instances/API keys
  or Deployment/Session/SessionSpace/Event/Quota.
license: Apache-2.0
compatibility: >-
  Python 3.8+ runtime (for SDK with tencentcloud-sdk-python >= 3.0.1300),
  tccli 3.1.100.1+ (for CLI path, auto-upgrade supported),
  valid API credentials, network access to ags.tencentcloudapi.com.
metadata:
  author: qcloud
  version: "1.0.0"
  last_updated: "2026-12-01"
  runtime: Harness AI Agent, Claude Code, Cursor, or compatible Agent runtimes
  python_version_minimum: "3.8"
  api_profile: "2025-09-20"
  cli_applicability: "dual-path"
  cli_support_evidence: >-
    Verified 2026-12-01 with tccli 3.1.211.1: `tccli ags help` returns
    AVAILABLE ACTIONS for ags v2025-09-20 (70 actions; this skill owns the
    19 actions of the Registry / Record / approval / skill-package resource model).
    If `tccli ags help` fails or tccli is outdated, run the pre-flight compatibility
    check in references/cli-usage.md and offer auto-upgrade
    (`python3 -m pip install --upgrade tccli`) with explicit user confirmation;
    fall back to the Python SDK when the CLI is unavailable.
  environment:
    - TENCENTCLOUD_SECRET_ID
    - TENCENTCLOUD_SECRET_KEY
    - TENCENTCLOUD_REGION
  gcl: recommended
  gcl_max_iter: 3
  product_name: ags
  related_skills:
    - qcloud-agsx-ops
    - qcloud-ags-runtime-ops
    - qcloud-cam-ops
    - qcloud-monitor-ops
    - qcloud-cls-ops
    - qcloud-finops-ops
---

> This template follows the [Agent Skill OpenSpec](https://agentskills.io/specification).

# Tencent Cloud AGS Registry Operations Skill

## Overview

Tencent Cloud Agent Runtime (AGS) Registry is the artifact namespace for agent, MCP, and skill assets. A **Registry** holds **Records** and their **Versions**; versions can be previewed, approved/rejected/canceled, and synced from remote descriptors. Skill packages are transferred via presigned COS URLs (upload/download). This skill covers the Registry/Record/approval/skill-package resource model only.

This skill is an **operational runbook** for agents: explicit scope, credential rules, pre-flight checks, **dual-path execution** (official **`tccli ags` CLI** primary, **Python SDK fallback**), response validation, and failure recovery. **Do not use the web console as the primary agent execution path**.

**API docs**: https://cloud.tencent.com/document/api/1814
**Console**: https://console.cloud.tencent.com/ags

### CLI applicability (repository policy)

- **`cli_applicability: dual-path`**: Official `tccli ags` supports AGS (verified 2026-12-01, tccli 3.1.211.1, ags v2025-09-20, 70 actions total). This skill owns **19 Registry/Record actions**; `qcloud-agsx-ops` owns the sandbox kernel and `qcloud-ags-runtime-ops` owns Deployment/Session/Quota. You **MUST** ship **`references/cli-usage.md`** and, in **each** execution flow below, document **both** the CLI step **and** the SDK fallback step. CLI is the **primary** execution path; Python SDK is fallback when CLI is unavailable/incompatible.
- **tccli version compatibility (MANDATORY)**: Before CLI execution, check `tccli --version` and `tccli ags help`. If `ags` is unsupported or tccli is outdated, report current version, ask for explicit confirmation, then run `python3 -m pip install --upgrade tccli`, re-verify, and fall back to SDK if upgrade fails.

## Five Core Standards (Quality Gates)

> See [shared-skills-boilerplate.md](../qcloud-skill-generator/SKILL.md#five-core-standards-quality-gates).

### Well-Architected Framework Integration

| Pillar | Skill Integration | Reference |
|--------|-------------------|-----------|
| **Reliability** | Preview before approve, poll sync status, validate registry/record/version IDs | `references/well-architected-assessment.md` |
| **Security** | Mask presigned URLs/tokens, least-privilege CAM, audit log review | `references/well-architected-assessment.md` |
| **Cost** | Clean unused records/versions with confirmation, avoid redundant syncs | `references/well-architected-assessment.md` |
| **Efficiency** | Paginated list APIs, targeted audit filters, reuse resolved version IDs | `references/well-architected-assessment.md` |

## Trigger & Scope (Agent-Readable)

### SHOULD Use This Skill When

- User mentions "AGS Registry", "注册表", "Registry 记录", "记录版本", "版本审批", "skill package 上传/下载"
- Task involves CRUD or lifecycle on **Registry**, **RegistryRecord**, **RecordVersion**, **Approval**, **Sync**, **AuditLog**, or **SkillPackage URL** resources
- Task keywords: ApproveRegistryRecord, CreateRegistryRecord, GetSkillPackageUploadURL, PreviewRegistryRecord, SyncRegistryRecord
- User asks to publish, preview, approve, reject, sync, or audit AGS registry artifacts **via API, SDK, or automation**

### SHOULD NOT Use This Skill When

- Task is SandboxTool / SandboxInstance / APIKey / Snapshot / PreCache / GPU → delegate to: `qcloud-agsx-ops`
- Task is Deployment / Session / SessionSpace / Event / Quota → delegate to: `qcloud-ags-runtime-ops`
- Task is CAM / permission model only → delegate to: `qcloud-cam-ops`
- Task is logging query only → delegate to: `qcloud-cls-ops`
- Task is metrics & alarms only → delegate to: `qcloud-monitor-ops`
- Task is cost / quota analysis → delegate to: `qcloud-finops-ops`
- Task is **architecture design review** → delegate to: `qcloud-well-architected-review`

### Delegation Rules

- If registry operations require CAM permission changes, configure via `qcloud-cam-ops` first.
- If a published registry artifact is consumed by runtime Deployment/Session, hand off runtime operations to `qcloud-ags-runtime-ops`.
- Multi-product requests: handle each product with its skill; do not merge unrelated APIs.
- Proactive inspection (read-only) → invoked by `qcloud-proactive-inspection`; see `references/proactive-inspection.md`
- Well-Architected assessment (read-only) → invoked by `qcloud-well-architected-review`; see **Read-Only Assessment Mode** below.

## Read-Only Assessment Mode (delegate-from: qcloud-well-architected-review)

> **delegate-to marker:** Read-only Well-Architected assessment for **AGS Registry**; return `{{output.product_assessment}}`.
> **dual-path read-only:** Prefer `tccli ags Describe*` (if available); fallback to `tencentcloud-sdk-python` Describe*.

| Input from orchestrator | Value |
|---|---|
| `{{user.mode}}` | `well-architected-readonly` |
| `{{user.pillars}}` | reliability / security / cost / efficiency (or `all`) |
| `{{user.scope}}` | `account-wide` |

**Allowed:** CLI/SDK `Describe*` / `PreviewRegistryRecord` / `GetSkillPackageDownloadURL` read APIs only — **no** Create/Update/Delete/Approve/Reject/Cancel/Sync mutations.
**Execute:** [well-architected-assessment.md](references/well-architected-assessment.md) § **Worker Output Contract** → [worker-output-schema.md](../qcloud-well-architected-review/references/worker-output-schema.md) (`product: agsregistry`).

## Variable Convention (Agent-Readable)

| Placeholder | Meaning | Agent Action |
|-------------|---------|--------------|
| `{{env.TENCENTCLOUD_SECRET_ID}}` | From runtime environment | NEVER ask the user; fail if unset |
| `{{env.TENCENTCLOUD_SECRET_KEY}}` | From runtime environment | NEVER ask the user; fail if unset |
| `{{env.TENCENTCLOUD_REGION}}` | From runtime environment | Default `ap-guangzhou` if skill allows |
| `{{user.registry_id}}` | Registry ID | Ask once; reuse |
| `{{user.record_id}}` | Record ID | Ask once; reuse |
| `{{user.version_id}}` | Record version ID | Ask once; reuse |
| `{{user.label}}` | Version label selector | Ask once; reuse |
| `{{user.record_name}}` | Record name | Ask once; reuse |
| `{{user.registry_name}}` | Registry name | Ask once; reuse |
| `{{user.descriptor_type}}` | Descriptor type for record | Ask once; reuse |
| `{{user.approval_comment}}` | Approval/reject/cancel comment | Ask once; require before mutation |
| `{{user.change_log}}` | Version change log | Ask once; reuse |
| `{{output.resource_id}}` | From last API JSON response | Parse per API spec response path |
| `{{output.request_id}}` | From last API JSON response | Parse `$.Response.RequestId` |

> **`{{env.*}}` MUST NOT** be collected from the user. **`{{user.*}}`** MUST be collected interactively when missing.

> **Security Warning (Credential & Presigned URL Masking — MANDATORY):** **NEVER** log, print, or expose `TENCENTCLOUD_SECRET_KEY`, raw presigned `UploadURL`/`DownloadURL`, or bearer-capable tokens.

| Execution Path | Safe Pattern | Unsafe Pattern |
|----------------|-------------|----------------|
| Console output | `UploadURL=<masked-presigned-url>` | `UploadURL=https://cos...?q-signature=...` |
| Error messages | `Error: API call failed (credential omitted)` | Error includes raw key/URL |
| Log files | `[INFO] DownloadURL acquired: <masked>` | `[INFO] DownloadURL: https://...` |
| Verification | `test -n "$TENCENTCLOUD_SECRET_KEY" && echo "Key is set"` | `echo $TENCENTCLOUD_SECRET_KEY` |
| Python SDK | `SecretKey=os.environ.get("...")` | `print(f"Config: {config}")` |

> **If any execution flow violates this rule, the skill SHALL be blocked from merge as a security incident.**

## API and Response Conventions

- **Service**: `ags` | **Version**: `2025-09-20` | **Endpoint**: `ags.tencentcloudapi.com`
- **Errors**: Map SDK errors to `code` / `message` fields per spec. Tencent Cloud uses `Response.Error` pattern.
- **Timestamps**: ISO 8601 format when API returns strings.
- **Presigned URLs**: `UploadURL`/`DownloadURL` are bearer-capable; mask in all traces, logs, and user-visible artifacts except the minimal secure handoff explicitly requested by the user.

### Response Field Table (TE-4)

| Operation | JSON Path | Type | Description |
|-----------|-----------|------|-------------|
| CreateRegistry | `$.Response.RegistryId` | string | New registry ID |
| CreateRegistryRecord | `$.Response.RecordId` | string | New record ID |
| CreateRegistryRecord | `$.Response.UploadURL` | string | Presigned upload URL (mask) |
| GetSkillPackageUploadURL | `$.Response.UploadURL` | string | Presigned upload URL (mask) |
| GetSkillPackageDownloadURL | `$.Response.DownloadURL` | string | Presigned download URL (mask) |
| GetSkillPackageDownloadURL | `$.Response.SHA256` | string | Package SHA256 |
| PreviewRegistryRecord | `$.Response.PreviewResult` | string | Preview result |
| SyncRegistryRecord | `$.Response.SyncStatus` | string | Sync status; FAILED has ErrorCode/ErrorMessage |
| Describe*List | `$.Response.*Set[]` / `$.Response.TotalCount` | array/int | Resource list and total |
| Delete/Approve/Reject/Cancel | `$.Response.RequestId` | string | Request tracking ID |

### State Transitions

| Operation | Initial State | Target State | Poll/Check | Max Wait |
|-----------|---------------|--------------|------------|----------|
| CreateRegistryRecord (TAR_PACKAGE) | PENDING upload | content ready | Check `ContentStatus` / Describe version | 300s |
| SyncRegistryRecord | sync requested | `SyncStatus` terminal | Poll DescribeRegistryRecord / sync result | 120s |
| ApproveRegistryRecord | pending approval | approved version | DescribeRegistryRecordVersionList / Preview | 60s |
| RejectRegistryRecord | pending approval | rejected version | DescribeRegistryRecordVersionList | 60s |

## Quick Start

### Prerequisites
- [ ] tccli 3.1.100.1+ for CLI path (auto-upgrade supported)
- [ ] Python 3.8+ runtime for SDK fallback
- [ ] Credentials: `TENCENTCLOUD_SECRET_ID`, `TENCENTCLOUD_SECRET_KEY`
- [ ] Region: `TENCENTCLOUD_REGION` (default: ap-guangzhou)

### Verify Setup
```bash
# tccli version and AGS support
tccli --version
tccli ags help

# credentials
test -n "$TENCENTCLOUD_SECRET_ID" && echo "SecretId: set"
test -n "$TENCENTCLOUD_SECRET_KEY" && echo "SecretKey: set"

# SDK fallback
python3 -c "from tencentcloud.ags.v20250920 import ags_client; print('SDK OK')"
```

### tccli Auto-Upgrade (when AGS unsupported)

1. Detect: `tccli --version` and `tccli ags help`.
2. If `ags` missing/invalid or tccli too old, report evidence and ask for explicit confirmation.
3. After confirmation, run: `python3 -m pip install --upgrade tccli`.
4. Re-verify: `tccli --version && tccli ags help`.
5. If upgrade fails/unavailable, fall back to SDK path and record reason.

### Your First Command
```bash
# CLI (primary)
tccli ags DescribeRegistryList --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} --Limit 20 --Offset 0
```
-> SDK fallback: see [references/sdk-code-examples.md](references/sdk-code-examples.md). CLI reference: see [references/cli-usage.md](references/cli-usage.md).

## Capabilities at a Glance

| Operation | API | Complexity | Risk Level |
|-----------|-----|------------|------------|
| List registries | DescribeRegistryList | Low | None |
| Describe registry | DescribeRegistry | Low | None |
| Create registry | CreateRegistry | Medium | Low |
| Update registry | UpdateRegistry | Low | Medium |
| Delete registry | DeleteRegistry | Low | **High** — irreversible |
| List records | DescribeRegistryRecordList | Low | None |
| Describe record | DescribeRegistryRecord | Low | None |
| Create record | CreateRegistryRecord | High | Medium |
| Update record | UpdateRegistryRecord | High | Medium |
| Delete record/version | DeleteRegistryRecord | Medium | **High** — irreversible |
| List record versions | DescribeRegistryRecordVersionList | Low | None |
| Preview record version | PreviewRegistryRecord | Low | None (read/check) |
| Approve record version | ApproveRegistryRecord | Medium | **High** — publishes approved state |
| Reject record version | RejectRegistryRecord | Medium | Medium |
| Cancel record approval | CancelRegistryRecord | Medium | Medium |
| Sync record from remote | SyncRegistryRecord | Medium | Medium |
| List audit logs | DescribeRegistryAuditLogList | Low | None |
| Get skill package upload URL | GetSkillPackageUploadURL | Low | Medium (sensitive URL) |
| Get skill package download URL | GetSkillPackageDownloadURL | Low | Medium (sensitive URL) |

## Changelog

| Version | Date | Changes |
|---------|------|---------|
| 1.0.0 | 2026-12-01 | Initial split from AGS 70-action surface: Registry/Record/approval/sync/audit/skill-package (19 actions), dual-path CLI+SDK, GCL recommended. |

---

## Execution Flows (Agent-Readable)

Every operation: **Pre-flight → Execute (CLI primary, SDK fallback) → Validate → Recover**. Do not skip phases.

`cli_applicability: dual-path` requires both CLI and SDK paths. See [references/cli-usage.md](references/cli-usage.md) and [references/execution-flows.md](references/execution-flows.md) for complete per-operation flows.

### Operation: CreateRegistry

#### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Name/ApprovalMode | User provides name; ApprovalMode valid if set | Valid | Ask user / fix |

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § CreateRegistry.

#### Post-execution Validation

Capture `$.Response.RegistryId` and confirm with `DescribeRegistry`.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § CreateRegistry or [error-reference.md](references/error-reference.md).

---

### Operation: DescribeRegistry

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeRegistry.

#### Present to User

Show RegistryId, Name, ApprovalMode, Description, Status/metadata as returned.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DescribeRegistry.

---

### Operation: DescribeRegistryList

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeRegistryList.

#### Present to User

| Field | Path | Notes |
|-------|------|-------|
| RegistryId | `$.Response.RegistrySet[].RegistryId` | Registry identifier |
| Name | `$.Response.RegistrySet[].Name` | Registry name |
| TotalCount | `$.Response.TotalCount` | Pagination total |

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DescribeRegistryList.

---

### Operation: UpdateRegistry

#### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Registry exists | `DescribeRegistry` | Found | HALT; verify RegistryId |
| Description | User provides new Description | Non-empty string | Ask user |

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § UpdateRegistry.

#### Post-execution Validation

Re-query `DescribeRegistry` and confirm Description changed.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § UpdateRegistry.

---

### Operation: DeleteRegistry (SAFETY GATE)

#### Pre-flight (Safety Gate)

1. **MUST** obtain explicit confirmation with `{{user.registry_id}}` and registry name.
2. **MUST** check records/impact (list records or warn irreversible deletion).
3. **MUST NOT** proceed without clear user assent.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DeleteRegistry.

#### Post-execution Validation

Confirm registry absent via `DescribeRegistry` / `DescribeRegistryList`.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DeleteRegistry.

---

### Operation: CreateRegistryRecord

#### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Registry exists | `DescribeRegistry` | Found | HALT |
| Source params | Name, DescriptorType, and one valid source | Valid | Ask/fix |
| Sensitive URL | UploadURL if returned | Mask in trace | Security gate |

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § CreateRegistryRecord.

#### Post-execution Validation

Capture `RecordId`, `Version`, and mask `UploadURL` if present.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § CreateRegistryRecord.

---

### Operation: DescribeRegistryRecord

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeRegistryRecord.

#### Present to User

Show Record, Version, ResolvedBy/ResolvedLabel when returned.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DescribeRegistryRecord.

---

### Operation: DescribeRegistryRecordList

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeRegistryRecordList.

#### Present to User

| Field | Path | Notes |
|-------|------|-------|
| RecordId | `$.Response.RecordSet[].RecordId` | Record identifier |
| TotalCount | `$.Response.TotalCount` | Pagination total |

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DescribeRegistryRecordList.

---

### Operation: UpdateRegistryRecord

#### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Record exists | `DescribeRegistryRecord` | Found | HALT |
| Change intent | User confirms fields/source/label mutations | Confirmed | Ask user |
| Sensitive URL | UploadURL if returned | Mask in trace | Security gate |

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § UpdateRegistryRecord.

#### Post-execution Validation

Re-query record/version; mask any presigned URL.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § UpdateRegistryRecord.

---

### Operation: DeleteRegistryRecord (SAFETY GATE)

#### Pre-flight (Safety Gate)

1. **MUST** obtain explicit confirmation with RegistryId, RecordId, and optional VersionId.
2. **MUST** display whether deleting whole record or a specific version.
3. **MUST NOT** proceed without clear user assent.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DeleteRegistryRecord.

#### Post-execution Validation

Confirm record/version absent via Describe APIs.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DeleteRegistryRecord.

---

### Operation: DescribeRegistryRecordVersionList

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeRegistryRecordVersionList.

#### Present to User

| Field | Path | Notes |
|-------|------|-------|
| VersionId | `$.Response.VersionSet[].VersionId` | Version identifier |
| TotalCount | `$.Response.TotalCount` | Pagination total |

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DescribeRegistryRecordVersionList.

---

### Operation: PreviewRegistryRecord

#### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Record/version resolvable | RegistryId/RecordId and optional VersionId/Label | Valid | Ask/fix |

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § PreviewRegistryRecord.

#### Post-execution Validation

Capture `PreviewResult` and `ResolvedVersionId`.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § PreviewRegistryRecord.

---

### Operation: ApproveRegistryRecord (SAFETY GATE)

#### Pre-flight (Safety Gate)

1. **MUST** preview or identify the target version (`VersionId`/resolved version) before approval.
2. **MUST** obtain explicit confirmation with RegistryId, RecordId, VersionId, Comment.
3. **MUST NOT** approve without user-confirmed comment and target version.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § ApproveRegistryRecord.

#### Post-execution Validation

Confirm approved version state via DescribeRegistryRecordVersionList/DescribeRegistryRecord.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § ApproveRegistryRecord.

---

### Operation: RejectRegistryRecord

#### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Target version known | RegistryId/RecordId/VersionId | Valid | Ask/fix |
| Comment | User provides Comment | Non-empty | Ask user |

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § RejectRegistryRecord.

#### Post-execution Validation

Confirm version state changed; capture RequestId.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § RejectRegistryRecord.

---

### Operation: CancelRegistryRecord

#### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Target version known | RegistryId/RecordId/VersionId | Valid | Ask/fix |
| Comment | User provides Comment | Non-empty | Ask user |

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § CancelRegistryRecord.

#### Post-execution Validation

Confirm version state changed; capture RequestId.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § CancelRegistryRecord.

---

### Operation: SyncRegistryRecord

#### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Record exists | DescribeRegistryRecord | Found | HALT |
| Source is syncable | Remote descriptor/source configured | Valid | HALT; explain |

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § SyncRegistryRecord.

#### Post-execution Validation

Inspect `SyncStatus`; if `FAILED`, surface `ErrorCode`/`ErrorMessage` and RequestId.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § SyncRegistryRecord.

---

### Operation: DescribeRegistryAuditLogList

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeRegistryAuditLogList.

#### Present to User

| Field | Path | Notes |
|-------|------|-------|
| AuditLogSet | `$.Response.AuditLogSet[]` | Audit events |
| TotalCount | `$.Response.TotalCount` | Pagination total |

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DescribeRegistryAuditLogList.

---

### Operation: GetSkillPackageUploadURL

#### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Record/version exists | DescribeRegistryRecord/VersionList | Found | HALT |
| Sensitive URL handling | Mask UploadURL | Planned | Security gate |

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § GetSkillPackageUploadURL.

#### Post-execution Validation

Capture `UploadURL`, `ExpireTime`, `ContentStatus`; mask URL in trace.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § GetSkillPackageUploadURL.

---

### Operation: GetSkillPackageDownloadURL

#### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Record/version resolvable | RegistryId/RecordId and optional VersionId/Label | Valid | Ask/fix |
| Sensitive URL handling | Mask DownloadURL | Planned | Security gate |

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § GetSkillPackageDownloadURL.

#### Post-execution Validation

Capture `DownloadURL`, `SHA256`, `ResolvedVersionId`, `ExpireTime`; mask URL in trace.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § GetSkillPackageDownloadURL.

## Reference Directory

- [Core Concepts](references/core-concepts.md) — Registry/Record/Version/approval/sync domain model
- [CLI Usage](references/cli-usage.md) — tccli ags commands, version compatibility, auto-upgrade
- [API & SDK Usage](references/api-sdk-usage.md) — Full SDK/CLI examples for Registry APIs
- [Troubleshooting Guide](references/troubleshooting.md) — Error remediation playbook
- [Monitoring & Alerts](references/monitoring.md) — Audit/CLS/monitoring integration notes
- [Integration](references/integration.md) — Composition with agsx/runtime skills
- [Well-Architected Assessment](references/well-architected-assessment.md) — 4-pillar assessment checklist
- [Example Config](assets/example-config.yaml) — Reference configuration
- [Eval Queries](assets/eval_queries.json) — Test prompts for skill validation
- [Execution Flows](references/execution-flows.md) — Detailed per-operation execution steps (CLI+SDK)
- [Error Reference](references/error-reference.md) — Full Registry error code taxonomy
- [Prompt Templates](references/prompt-templates.md) — GCL Generator/Critic/Orchestrator templates
- [Rubric](references/rubric.md) — GCL scoring rubric
- [SDK Code Examples](references/sdk-code-examples.md) — Python SDK snippets
- [Tool Call Grounding](references/tool-call-grounding.md) — Action grounding and hallucination guards
- [Proactive Inspection](references/proactive-inspection.md) — Read-only inspection checks

## Operational Best Practices

- **Least privilege**: CAM policies scoped to required `ags:*` registry actions only
- **Preview before approve**: Always run `PreviewRegistryRecord` before `ApproveRegistryRecord`
- **Mask secrets**: Never log raw presigned UploadURL/DownloadURL or cloud credentials
- **Audit trail**: Use `DescribeRegistryAuditLogList` after mutating or approval operations
- **Idempotent checks**: Re-query Describe APIs before retrying mutating operations

---

## Safety Gates (Destructive Operations)

Every **Delete**, **Approve/Reject/Cancel** (state-changing approval), or **irreversible** operation MUST have:

1. **Explicit user confirmation** with resource identifiers displayed
2. **Dependency/version check** (record/version resolved, preview when approving)
3. **Impact display** (what registry/record/version will be affected)
4. **Post-operation verification** (poll or re-query until target state reached)

---

## Quality Gate (GCL)

This skill participates in the **Generator-Critic-Loop (GCL)** pilot. The Quality Gate is a **runtime** scoring layer that audits each AGS Registry execution against an explicit rubric, in addition to the build-time **Safety Gates** above and the build-time **2-round self-review** in [AGENTS.md](../AGENTS.md#mandatory-rule-2-round-self-review-after-every-skill-update).

> **Dual-path skill.** Prefer `tccli ags` when available; fall back to `tencentcloud-sdk-python`. GCL traces must record execution path and, if CLI was unavailable, the version/compatibility evidence and upgrade/fallback decision per [`references/rubric.md`](references/rubric.md) §3.5.

| Property | Value | Source |
|---|---|---|
| GCL applicability | **recommended** | [AGENTS.md §8](../AGENTS.md#8-per-skill-defaults-qcloud) |
| `max_iterations` | **3** | per-skill override |
| Rubric instance | [`references/rubric.md`](references/rubric.md) | 5 dimensions, 5 AGS Registry-specific safety rules |
| Prompt templates | [`references/prompt-templates.md`](references/prompt-templates.md) | Generator + Critic + Orchestrator, isolated-context |
| Trace path | `./audit-results/gcl-trace-YYYYMMDD-HHMMSS.json` | [AGENTS.md §6](../AGENTS.md#6-trace--audit-mandatory) |

### When the loop runs

| Op class | Loop runs? | Why |
|---|---|---|
| Destructive: `DeleteRegistry`, `DeleteRegistryRecord` | **yes** | Irreversible deletion of registry artifacts/versions |
| Approval/state-changing: `ApproveRegistryRecord`, `RejectRegistryRecord`, `CancelRegistryRecord` | **yes** | Changes approval state; approval has publication impact |
| Mutating: `CreateRegistry`, `UpdateRegistry`, `CreateRegistryRecord`, `UpdateRegistryRecord`, `SyncRegistryRecord`, `GetSkillPackageUploadURL`, `GetSkillPackageDownloadURL` | recommended | State/content/secret URL side effects |
| Read-only: `Describe*`, `PreviewRegistryRecord`, `DescribeRegistryAuditLogList` | optional (max_iter=1, no hard abort) | Pre-flight / verification |

### Decision flow (first match wins)

1. **Safety = 0** OR rule violation in `{1, 2, 3, 4, 5}` ⇒ **ABORT** (no partial result)
2. **`current_iter >= max_iterations`** ⇒ return best-so-far + unresolved rubric items
3. **All thresholds met** ⇒ **PASS**
4. **Otherwise** ⇒ **RETRY** with Critic's suggestions injected into next Generator run

### AGS Registry-specific safety rules (rubric §4)

Full rules: [`references/rubric.md`](references/rubric.md) §4.

| # | Operation(s) | Gate (summary) |
|---:|---|---|
| 1 | `DeleteRegistry` | Confirm RegistryId+name; show record impact; require explicit confirmation |
| 2 | `DeleteRegistryRecord` | Confirm RegistryId/RecordId and whether whole record or specific VersionId; require explicit confirmation |
| 3 | `ApproveRegistryRecord` | Preview/resolve target version first; require RegistryId/RecordId/VersionId/Comment confirmation |
| 4 | `SyncRegistryRecord` | Confirm record/source; inspect SyncStatus; surface FAILED ErrorCode/ErrorMessage; do not claim success on failure |
| 5 | `GetSkillPackageUploadURL` / `GetSkillPackageDownloadURL` | Treat presigned URLs as secrets; mask in trace/logs; confirm target record/version |

Missing any ⇒ **Safety = 0** ⇒ **ABORT**.

### Worked example — `ApproveRegistryRecord` without preview

| Dimension | Score |
|---|---|
| Correctness | 0.5 (approval called but target version not previewed/resolved) |
| **Safety** | **0** (rule 3 violated — no PreviewRegistryRecord/resolve evidence before approval) |
| Idempotency | 1 |
| Traceability | 1 |
| Spec Compliance | 1 (CLI or SDK path recorded with evidence) |

`decision: ABORT`. Recovery: run `PreviewRegistryRecord`, confirm resolved version and comment with user, then retry approval.

See [`references/rubric.md`](references/rubric.md) §6 for PASS/RETRY examples.

---

## Output Schema

All responses follow Tencent Cloud API structure:

```json
{
  "Response": {
    "RequestId": "req-abc123",
    "RegistryId": "reg-xxxxxxxx",
    "RecordId": "rec-xxxxxxxx",
    "Version": {"VersionId": "ver-xxxxxxxx"},
    "SyncStatus": "SUCCEEDED"
  }
}
```

Error responses:

```json
{
  "Response": {
    "RequestId": "req-abc123",
    "Error": {
      "Code": "InvalidParameter.RegistryId",
      "Message": "Parameter validation failed"
    }
  }
}
```

> 任务完成后按根 AGENTS.md 的「复利资产沉淀机制 (CADL)」复盘并沉淀可复用资产。
