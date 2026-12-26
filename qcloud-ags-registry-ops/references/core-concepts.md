# AGS Registry Core Concepts

## Domain Model

```
Account / Region
  +-- Registry (reg-*) -- artifact namespace
        +-- ApprovalMode (manual approval for record versions)
        +-- Record (rec-*) -- artifact entry
              +-- DescriptorType (MCP / AGENT / SKILL / FILE / CUSTOM)
              +-- Source (MCPSource / AgentSource / SkillSource / FileSource / CustomDescriptors)
              +-- Version (ver-*) -- immutable-ish version snapshot
                    +-- Status / Approval state
                    +-- Labels (mutable pointers)
                    +-- Skill package content (COS presigned upload/download)
                    +-- Audit events
```

## Registry

- **Registry** is a namespace for agent/MCP/skill artifacts.
- Created with `Name`, optional `Description`, optional `ApprovalMode`, optional `Tags`.
- `UpdateRegistry` only changes `Description` (per API spec).
- `DeleteRegistry` is irreversible; confirm impact before deletion.

## Record

A **Record** lives inside a Registry and represents one artifact identity. A record has versions.

- `CreateRegistryRecord` requires `RegistryId`, `Name`, `DescriptorType`.
- Source fields (provide the appropriate one): `MCPSource`, `AgentSource`, `SkillSource`, `FileSource`, `CustomDescriptors`.
- Optional: `Description`, `VersionName`, `SupportedHarnessVersions`, `Metadata`.
- `UpdateRegistryRecord` can update description/version metadata/sources and apply `LabelMutations`, `ChangeLog`, `Metadata`.

### Source Types

| Source | Input Type | Key Fields |
|---|---|---|
| MCPSource | `CloudMCPSourceInput` | `Type` MANUAL/URL_IMPORT; Descriptors JSON text or remote MCP server.json URL |
| AgentSource | `CloudAgentSourceInput` | `Type` MANUAL/URL_IMPORT; Agent Card / AGUI endpoint |
| SkillSource | `CloudSkillSourceInput` | `Type` MANUAL (SKILL.md text) or TAR_PACKAGE (server issues COS presigned PUT URL) |
| FileSource | `CloudFileSourceInput` | File artifact source |
| CustomDescriptors | String | Custom descriptor payload |

## Version & Approval Workflow

- Versions are identified by `VersionId`; some read APIs also resolve by `Label`.
- **Preview**: `PreviewRegistryRecord` resolves a version and returns `PreviewResult` — safe check before approving.
- **Approve**: `ApproveRegistryRecord` requires `RegistryId, RecordId, VersionId, Comment`.
- **Reject**: `RejectRegistryRecord` requires `RegistryId, RecordId, VersionId, Comment`.
- **Cancel**: `CancelRegistryRecord` requires `RegistryId, RecordId, VersionId, Comment`.

Always preview/resolve the target version before approval.

## Sync

`SyncRegistryRecord` pulls a remote descriptor for a record/version context. It returns `SyncStatus`; on failure it carries `ErrorCode` and `ErrorMessage`. A FAILED sync must not be reported as success.

## Skill Package Transfer

- `GetSkillPackageUploadURL` returns presigned `UploadURL`, `ExpireTime`, `ContentStatus`, and `Version`.
- `GetSkillPackageDownloadURL` returns presigned `DownloadURL`, `ExpireTime`, `SHA256`, `ResolvedVersionId`.
- **Security**: presigned URLs are bearer-capable. Mask them in logs/traces; expose only through explicit secure handoff.

## Audit

`DescribeRegistryAuditLogList` provides audit trail for a registry, with optional filters: `RecordId`, `VersionId`, `ActionFilter`, `Actor`, `StartTime`, `EndTime`, `Offset`, `Limit`.

## Region & Endpoint

| Region | API Endpoint |
|---|---|
| ap-guangzhou | ags.tencentcloudapi.com |
| ap-shanghai | ags.tencentcloudapi.com |
| ap-beijing | ags.tencentcloudapi.com |

> AGS is a global-style API endpoint product; region is passed via API `--region` / SDK client region.
