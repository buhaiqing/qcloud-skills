# Tool-Call Grounding — AGS Registry Skill Integration

> **Scope**: `qcloud-ags-registry-ops` tool-call grounding guidance.  
> **Primary path**: `tccli ags` (dual-path, verified tccli 3.1.211.1, ags v2025-09-20).  
> **Fallback**: `tencentcloud-sdk-python` (`tencentcloud.ags.v20250920`).

## 1. Execution Path Grounding

| Check | Pass | Fail Action |
|---|---|---|
| `tccli --version` | Version printed | Report missing; offer install/upgrade (confirm) |
| `tccli ags help` | AGS actions listed | Ask confirmation, run `python3 -m pip install --upgrade tccli`, re-verify; fallback SDK |
| Credentials | env vars set | HALT (never ask for secret values) |

## 2. AGS Registry Actions → Grounding Map

| Action | Type | Required Params | Key Output | Safety |
|---|---|---|---|---|
| CreateRegistry | create | Name | RegistryId, Registry | low |
| DescribeRegistry | read | RegistryId | Registry | none |
| DescribeRegistryList | read | — | RegistrySet, TotalCount | none |
| UpdateRegistry | update | RegistryId, Description | Registry | medium |
| DeleteRegistry | delete | RegistryId | RequestId | **high** |
| CreateRegistryRecord | create | RegistryId, Name, DescriptorType | RecordId, Record, Version, UploadURL? | medium (URL mask) |
| DescribeRegistryRecord | read | RegistryId, RecordId | Record, Version, ResolvedBy | none |
| DescribeRegistryRecordList | read | RegistryId | RecordSet, TotalCount | none |
| UpdateRegistryRecord | update | RegistryId, RecordId | Record, Version, UploadURL? | medium (URL mask) |
| DeleteRegistryRecord | delete | RegistryId, RecordId | RequestId | **high** |
| DescribeRegistryRecordVersionList | read | RegistryId | VersionSet, TotalCount | none |
| PreviewRegistryRecord | read/check | RegistryId, RecordId | PreviewResult, ResolvedVersionId | none |
| ApproveRegistryRecord | approval | RegistryId, RecordId, VersionId, Comment | Version | **high** |
| RejectRegistryRecord | approval | RegistryId, RecordId, VersionId, Comment | Version | medium |
| CancelRegistryRecord | approval | RegistryId, RecordId, VersionId, Comment | Version | medium |
| SyncRegistryRecord | sync | RegistryId, RecordId | SyncStatus, ErrorCode/ErrorMessage | medium |
| DescribeRegistryAuditLogList | read | RegistryId | AuditLogSet, TotalCount | none |
| GetSkillPackageUploadURL | url | RegistryId, RecordId, VersionId | UploadURL, ExpireTime | medium (mask URL) |
| GetSkillPackageDownloadURL | url | RegistryId, RecordId | DownloadURL, SHA256, ResolvedVersionId | medium (mask URL) |

## 3. State Dependencies

```
CreateRegistry (RegistryId)
  +-- CreateRegistryRecord (RecordId, VersionId)
  |     +-- UpdateRegistryRecord (new Version / label mutations)
  |     +-- PreviewRegistryRecord (ResolvedVersionId)
  |     +-- Approve/Reject/CancelRegistryRecord (VersionId, Comment)
  |     +-- SyncRegistryRecord (SyncStatus)
  |     +-- GetSkillPackageUploadURL / GetSkillPackageDownloadURL
  |     +-- DescribeRegistryRecordVersionList
  |     +-- DeleteRegistryRecord (record or specific VersionId)
  +-- DescribeRegistryAuditLogList
  +-- DeleteRegistry
```

## 4. Hallucination Guards

- **Wrong product/CLI**: do not claim `tccli agsx` exists; always use `tccli ags <Action>`.
- **Param hallucination**: validate param names via `tccli ags <Action> --help` or `/tmp/ags_api.json`.
- **State hallucination**: never approve without preview/resolve evidence; never claim sync success when `SyncStatus=FAILED`.
- **Secret leakage**: never log raw `UploadURL`, `DownloadURL`, `TENCENTCLOUD_SECRET_KEY`; mask as `<masked-presigned-url>` / `<masked>`.

## 5. Trace Fields (minimum)

Record: execution path (CLI/SDK), tccli version, `tccli ags help` evidence when relevant, command/request (masked), response RequestId/resource IDs, preview/sync/status evidence, and fallback reason.
