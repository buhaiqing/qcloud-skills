# Tool-Call Grounding — AGSX Skill Integration

> **Scope**: `qcloud-agsx-ops` SKILL.md tool-call grounding guidance.
> **Primary path**: `tccli ags` (dual-path, verified tccli 3.1.211.1, ags v2025-09-20, 70 actions total; this skill owns 31).
> **Fallback**: `tencentcloud-sdk-python` (`tencentcloud.ags.v20250920`).

---

## 1. Execution Path Grounding

| Check | Pass | Fail Action |
|---|---|---|
| `tccli --version` | Version printed | Report missing; offer install/upgrade (confirm) |
| `tccli ags help` | AGS actions listed (70 total) | Ask confirmation, run `python3 -m pip install --upgrade tccli`, re-verify; fallback SDK |
| Credentials | env vars set | HALT (never ask for secret values) |

## 2. AGS Actions → Grounding Map (31 owned)

| Action | Type | Key Params (req marked *) | Key Output | Safety / Guard |
|---|---|---|---|---|
| AcquireSandboxInstanceToken | read/sensitive | InstanceId | Token, ExpiresAt, TrafficToken, RequestId | mask token |
| CreateAPIKey | create | Name | Name, APIKey, KeyId, RequestId | mask secret (shown once) |
| CreatePreCacheImageCleanupPolicy | create | Name*, IdleTTL* | CleanupPolicy, RequestId | validate IdleTTL/filter |
| CreatePreCacheImageTask | create | Image (req), ImageRegistryType (req) | Image, ImageDigest, ImageRegistryType, PreCacheImageId, RequestId | low |
| CreateSandboxSnapshot | create | InstanceId, SnapshotName, Memory(Bool) | Snapshot, RequestId | instance must exist |
| CreateSandboxTool | create | ToolName (req), ToolType (req), NetworkConfiguration (req), DefaultTimeout | ToolId, RequestId | low |
| DeleteAPIKey | delete | KeyId | RequestId | **high** (confirm+impact) |
| DeleteGPUResourceGroup | delete | ResourceGroupId* | RequestId | **high** (empty group only) |
| DeletePreCacheImage | delete | Image/ImageDigest/ImageRegistryType/PreCacheImageId (one identifying field in practice) | RequestId | **high** (confirm+identify) |
| DeletePreCacheImageCleanupPolicy | delete | CleanupPolicyId* | RequestId | **high** (confirm) |
| DeleteSandboxSnapshot | delete | SnapshotId* | RequestId | **high** (irreversible) |
| DeleteSandboxTool | delete | ToolId | RequestId | **high** (confirm+dependency) |
| DescribeAPIKeyList | read | — | APIKeySet, TotalCount, RequestId | none |
| DescribeGPUResourceGroups | read | Filters, Offset, Limit | ResourceGroups, TotalCount | none |
| DescribeGPUResourceSpecs | read | GPUType, CPU, Memory, GPUNum | GPUResourceSpecSet, TotalCount | none |
| DescribeGPUResources | read | ResourceGroupId, ResourceIds, State, AllocationState | Resources, TotalCount | none |
| DescribePreCacheImageCleanupPolicyList | read | CleanupPolicyIds, Filters, Offset, Limit | CleanupPolicySet, TotalCount | none |
| DescribePreCacheImageList | read | Filters, MaxResults, NextToken, NeedTotalCount | PreCacheImageList, NextToken, TotalCount | token pagination |
| DescribePreCacheImageTask | read | Image, ImageDigest, ImageRegistryType | Image, ImageDigest, ImageRegistryType, Status, Message, CreateTime, PreCacheImageId, SourceType, CachedImageSizeBytes, ReadyTime, LastUsedTime, IdleTTL, ExpireTime, RequestId | none |
| DescribeSandboxInstanceList | read | InstanceIds, ToolId, Limit, Offset | InstanceSet | none |
| DescribeSandboxInstances | read | InstanceIds* | InstanceSet, RequestId | none |
| DescribeSandboxSnapshotList | read | SnapshotIds, Filters, Offset, Limit, NextToken, MaxResults | SnapshotSet, NextToken, TotalCount | none |
| DescribeSandboxToolList | read | ToolIds, Offset, Limit, Filters | SandboxToolSet, TotalCount | none |
| ModifyGPUResourceGroup | update | ResourceGroupId*, Name* | RequestId | medium (confirm) |
| PauseSandboxInstance | update | InstanceId | InstanceStatus, RequestId | low |
| ResumeSandboxInstance | update | InstanceId | RequestId | low |
| StartSandboxInstance | create | ToolId, ToolName, Timeout (string duration) | Instance, RequestId | low |
| StopSandboxInstance | stop | InstanceId | RequestId | **high** |
| UpdatePreCacheImageCleanupPolicy | update | CleanupPolicyId*, Name, RegistryHost, RepoPattern, IdleTTL, Enabled | CleanupPolicy, RequestId | medium (diff) |
| UpdateSandboxInstance | update | InstanceId (req), Timeout (string duration), Metadata | RequestId | medium |
| UpdateSandboxTool | update | ToolId (req), Description, NetworkConfiguration, Tags, CustomConfiguration, ComputerConfiguration, StorageMounts | RequestId | medium (diff) |

## 3. State Dependencies

```
CreateSandboxTool (ToolId)
  ├─ StartSandboxInstance (InstanceId)
  │   ├─ AcquireSandboxInstanceToken
  │   ├─ PauseSandboxInstance / ResumeSandboxInstance
  │   ├─ UpdateSandboxInstance
  │   ├─ CreateSandboxSnapshot -> DescribeSandboxSnapshotList -> DeleteSandboxSnapshot
  │   └─ StopSandboxInstance
  └─ DeleteSandboxTool (requires no active instances)

CreateAPIKey (KeyId, APIKey once) -> DescribeAPIKeyList -> DeleteAPIKey

CreatePreCacheImageTask -> DescribePreCacheImageTask
CreatePreCacheImageCleanupPolicy -> DescribePreCacheImageCleanupPolicyList
  -> UpdatePreCacheImageCleanupPolicy / DeletePreCacheImageCleanupPolicy
DescribePreCacheImageList -> DeletePreCacheImage (identify by one field in practice)

DescribeGPUResourceSpecs / DescribeGPUResourceGroups / DescribeGPUResources
ModifyGPUResourceGroup (rename) / DeleteGPUResourceGroup (empty group only)
```

## 4. Hallucination Guards

- **Wrong product/CLI**: never claim `tccli agsx`; use `tccli ags` only with compatibility evidence and SDK fallback on failure.
- **Wrong skill boundary**: Deployment/Session/SessionSpace/Event/Quota -> `qcloud-ags-runtime-ops`; Registry/Record/approval/skill package -> `qcloud-ags-registry-ops`.
- **Param hallucination**: validate param names via `tccli ags <Action> --help` / `--generate-cli-skeleton` or SDK model fields; do not invent params.
- **State hallucination**: never Stop/Delete before confirming resource exists and dependency checks pass. DeleteGPUResourceGroup requires empty-group pre-check. DeletePreCacheImage requires at least one identifying field in practice (all optional in API schema).
- **Secret leakage**: never log raw `ApiKey`, `E2B_API_KEY`, or instance token; mask as `ak-****<last4>` or `<masked>`.

## 5. Trace Fields (minimum)

Record: execution path (CLI/SDK), tccli version, `tccli ags help` evidence when relevant, command/request (masked), response RequestId/resource IDs, polling tail, dependency-check evidence for destructive ops, and fallback reason.
