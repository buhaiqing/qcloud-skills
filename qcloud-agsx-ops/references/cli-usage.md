# AGSX CLI Usage (tccli ags)

## Overview

`tccli ags` provides the CLI execution path for Agent Sandbox (AGS/AGSX) operations. CLI output is JSON by default. Use the Python SDK as fallback when `tccli` is unavailable, too old to support `ags`, or when an edge-case parameter is not exposed by CLI.

## Prerequisites

- `tccli` installed and configured (`tccli configure`)
- Credentials: `TENCENTCLOUD_SECRET_ID`, `TENCENTCLOUD_SECRET_KEY`
- Region: `TENCENTCLOUD_REGION` (default `ap-guangzhou`)

## tccli Version Compatibility and Auto-Upgrade

AGSX support in `tccli` is verified with **tccli 3.1.211.1** (`tccli ags help` returns 70 actions for ags v2025-09-20; this skill owns 31 sandbox-kernel actions).

### Pre-flight Compatibility Check

```bash
# 1) Check tccli presence and version
tccli --version

# 2) Check AGS subcommand support
tccli ags help
```

**Expected**: `tccli ags help` shows `AVAILABLE ACTIONS` including `CreateSandboxTool`, `StartSandboxInstance`, etc.

### Auto-Upgrade Flow (with confirmation)

If `tccli` is missing, `ags` is not recognized, or the installed version predates AGS support:

1. **Report current state**: show `tccli --version` output (or "not installed") and the failed `tccli ags help` evidence.
2. **Ask for explicit confirmation** before upgrading. Do not upgrade silently.
3. **Run upgrade** after confirmation:

```bash
python3 -m pip install --upgrade tccli
```

4. **Re-verify**:

```bash
tccli --version
tccli ags help
```

5. **Fallback**: if upgrade fails or environment cannot install packages, fall back to Python SDK path (`tencentcloud-sdk-python`, module `tencentcloud.ags.v20250920`) and record the reason in trace/output.

> **Safety**: package upgrade changes local environment. Always get user confirmation and report before/after version.

## CLI Conventions

```bash
# Format: tccli ags <ActionName> --Param1 value1 --Param2 value2
tccli ags DescribeSandboxToolList --region ap-guangzhou --Limit 20 --Offset 0

# Credentials from env vars: TENCENTCLOUD_SECRET_ID, TENCENTCLOUD_SECRET_KEY
# Region via --region
# JSON output by default; parse with jq
```

## Verified CLI Operations

| Action | Command Pattern | Risk | Notes |
|--------|-----------------|------|-------|
| DescribeSandboxToolList | `tccli ags DescribeSandboxToolList --region {{region}} --Limit 20 --Offset 0` | None | List tools |
| CreateSandboxTool | `tccli ags CreateSandboxTool --region {{region}} --ToolName "{{name}}" --ToolType code-interpreter --NetworkConfiguration '{"InternetAccess":true}' --DefaultTimeout "1h"` | Low | Returns ToolId (requires NetworkConfiguration) |
| UpdateSandboxTool | `tccli ags UpdateSandboxTool --region {{region}} --ToolId "{{tool_id}}" --Description "{{desc}}"` | Medium | Confirm field changes |
| DeleteSandboxTool | `tccli ags DeleteSandboxTool --region {{region}} --ToolId "{{tool_id}}"` | **High** | Safety gate; check active instances first |
| StartSandboxInstance | `tccli ags StartSandboxInstance --region {{region}} --ToolId "{{tool_id}}" --ToolName "{{name}}" --Timeout "1h"` | Low | Returns Instance in response (`Instance.InstanceId`) |
| DescribeSandboxInstanceList | `tccli ags DescribeSandboxInstanceList --region {{region}} --Limit 20 --Offset 0` | None | Filter by InstanceIds/ToolId |
| DescribeSandboxInstances | `tccli ags DescribeSandboxInstances --region {{region}} --InstanceIds '["{{instance_id}}"]'` | None | Batch describe by InstanceIds (required) |
| StopSandboxInstance | `tccli ags StopSandboxInstance --region {{region}} --InstanceId "{{instance_id}}"` | **High** | Safety gate; irreversible for instance |
| UpdateSandboxInstance | `tccli ags UpdateSandboxInstance --region {{region}} --InstanceId "{{instance_id}}" --Timeout "1h"` | Medium | Confirm changed fields |
| PauseSandboxInstance | `tccli ags PauseSandboxInstance --region {{region}} --InstanceId "{{instance_id}}"` | Low | Returns `InstanceStatus` (poll until PAUSED) |
| ResumeSandboxInstance | `tccli ags ResumeSandboxInstance --region {{region}} --InstanceId "{{instance_id}}"` | Low | Status -> RUNNING |
| AcquireSandboxInstanceToken | `tccli ags AcquireSandboxInstanceToken --region {{region}} --InstanceId "{{instance_id}}"` | Low | Returns access token; mask in logs |
| CreateAPIKey | `tccli ags CreateAPIKey --region {{region}} --Name "{{name}}"` | Low | Secret shown once; mask immediately |
| DeleteAPIKey | `tccli ags DeleteAPIKey --region {{region}} --KeyId "{{key_id}}"` | **High** | Safety gate; breaks active sessions |
| DescribeAPIKeyList | `tccli ags DescribeAPIKeyList --region {{region}}` | None | List keys (masked) |
| CreatePreCacheImageTask | `tccli ags CreatePreCacheImageTask --region {{region}} --Image "{{image}}" --ImageRegistryType personal` | Low | Reduces cold start |
| DescribePreCacheImageTask | `tccli ags DescribePreCacheImageTask --region {{region}} --Image "{{image}}" --ImageDigest "{{digest}}" --ImageRegistryType personal` | None | Query pre-cache task status |
| CreateSandboxSnapshot | `tccli ags CreateSandboxSnapshot --region {{region}} --InstanceId "{{instance_id}}" --SnapshotName "{{name}}" --Memory false` | Low | Snapshot sandbox state; Memory boolean |
| DescribeSandboxSnapshotList | `tccli ags DescribeSandboxSnapshotList --region {{region}} --Limit 20 --Offset 0` | None | List snapshots; token/offset pagination |
| DeleteSandboxSnapshot | `tccli ags DeleteSandboxSnapshot --region {{region}} --SnapshotId "{{snapshot_id}}"` | **High** | Safety gate; irreversible |
| CreatePreCacheImageCleanupPolicy | `tccli ags CreatePreCacheImageCleanupPolicy --region {{region}} --Name "{{name}}" --IdleTTL "{{idle_ttl}}"` | Low | Name/IdleTTL required |
| UpdatePreCacheImageCleanupPolicy | `tccli ags UpdatePreCacheImageCleanupPolicy --region {{region}} --CleanupPolicyId "{{cleanup_policy_id}}" --IdleTTL "{{idle_ttl}}"` | Medium | Confirm changes; CleanupPolicyId required |
| DeletePreCacheImageCleanupPolicy | `tccli ags DeletePreCacheImageCleanupPolicy --region {{region}} --CleanupPolicyId "{{cleanup_policy_id}}"` | **High** | Safety gate; irreversible |
| DescribePreCacheImageCleanupPolicyList | `tccli ags DescribePreCacheImageCleanupPolicyList --region {{region}} --Limit 20 --Offset 0` | None | List cleanup policies |
| DescribePreCacheImageList | `tccli ags DescribePreCacheImageList --region {{region}} --MaxResults 20` | None | Token pagination (NextToken) |
| DeletePreCacheImage | `tccli ags DeletePreCacheImage --region {{region}} --PreCacheImageId "{{pre_cache_image_id}}"` | **High** | Safety gate; provide at least one identifying field |
| DescribeGPUResourceGroups | `tccli ags DescribeGPUResourceGroups --region {{region}} --Limit 20 --Offset 0` | None | List GPU groups |
| DescribeGPUResources | `tccli ags DescribeGPUResources --region {{region}} --ResourceGroupId "{{group_id}}" --Limit 20 --Offset 0` | None | List allocated GPU resources |
| DescribeGPUResourceSpecs | `tccli ags DescribeGPUResourceSpecs --region {{region}} --Limit 20 --Offset 0` | None | List purchasable specs/quota |
| ModifyGPUResourceGroup | `tccli ags ModifyGPUResourceGroup --region {{region}} --ResourceGroupId "{{group_id}}" --Name "{{name}}"` | Medium | Rename group; ResourceGroupId+Name required |
| DeleteGPUResourceGroup | `tccli ags DeleteGPUResourceGroup --region {{region}} --ResourceGroupId "{{group_id}}"` | **High** | Safety gate; empty group only (删除空GPU资源组) |

> **Parameter names are case-sensitive as exposed by tccli.** Use `tccli ags <Action> --help` or `--generate-cli-skeleton` to confirm exact params before execution.

## JSON Output Parsing

```bash
# Extract ToolId
TOOL_ID=$(tccli ags CreateSandboxTool --region ap-guangzhou \
  --ToolName "my-tool" --ToolType code-interpreter \
  --NetworkConfiguration '{"InternetAccess":true}' --DefaultTimeout "1h" \
  | jq -r '.Response.ToolId')

# List tool IDs and statuses
tccli ags DescribeSandboxToolList --region ap-guangzhou --Limit 20 \
  | jq -r '.Response.SandboxToolSet[] | "\(.ToolId) \(.Status) \(.ToolName)"'

# Extract InstanceId
INSTANCE_ID=$(tccli ags StartSandboxInstance --region ap-guangzhou \
  --ToolId "$TOOL_ID" --ToolName "my-tool" --Timeout "1h" \
  | jq -r '.Response.Instance.InstanceId')

# Poll instance status
tccli ags DescribeSandboxInstanceList --region ap-guangzhou \
  --InstanceIds "[\"$INSTANCE_ID\"]" \
  | jq -r '.Response.InstanceSet[0].Status'
```

## Safety Gates (CLI)

| Operation | Required Gate |
|-----------|---------------|
| DeleteSandboxTool | Confirm tool ID/name; check `DescribeSandboxInstanceList --ToolId`; verify no active instances |
| StopSandboxInstance | Confirm instance ID; surface TTL/active connections |
| DeleteAPIKey | Confirm key ID; warn active sessions will lose connectivity; suggest replacement key |
| UpdateSandboxTool (timeout/capacity down) | Show before/after diff; warn in-flight sessions may be affected |
| tccli auto-upgrade | Show current/target version; get explicit user confirmation before `pip install --upgrade tccli` |

## Credential Verification

```bash
test -n "$TENCENTCLOUD_SECRET_ID" && echo "SecretId: set"
test -n "$TENCENTCLOUD_SECRET_KEY" && echo "SecretKey: set"
tccli ags DescribeSandboxToolList --region ${TENCENTCLOUD_REGION:-ap-guangzhou} --Limit 1
```

## SDK Fallback

If CLI is unavailable or incompatible, use Python SDK (`tencentcloud-sdk-python >= 3.0.1300`, module `tencentcloud.ags.v20250920`). See [api-sdk-usage.md](api-sdk-usage.md) and [sdk-code-examples.md](sdk-code-examples.md).
