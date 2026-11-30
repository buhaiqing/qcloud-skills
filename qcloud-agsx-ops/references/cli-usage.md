# AGSX CLI Usage (tccli ags)

## Overview

`tccli ags` provides the CLI execution path for Agent Sandbox (AGS/AGSX) operations. CLI output is JSON by default. Use the Python SDK as fallback when `tccli` is unavailable, too old to support `ags`, or when an edge-case parameter is not exposed by CLI.

## Prerequisites

- `tccli` installed and configured (`tccli configure`)
- Credentials: `TENCENTCLOUD_SECRET_ID`, `TENCENTCLOUD_SECRET_KEY`
- Region: `TENCENTCLOUD_REGION` (default `ap-guangzhou`)

## tccli Version Compatibility and Auto-Upgrade

AGSX support in `tccli` is verified with **tccli 3.1.100.1** (`tccli ags help` returns AGS action list, API version `2025-09-20`).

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
tccli ags DescribeSandboxToolList --Region ap-guangzhou --Limit 20 --Offset 0

# Credentials from env vars: TENCENTCLOUD_SECRET_ID, TENCENTCLOUD_SECRET_KEY
# Region via --Region
# JSON output by default; parse with jq
```

## Verified CLI Operations

| Action | Command Pattern | Risk | Notes |
|--------|-----------------|------|-------|
| DescribeSandboxToolList | `tccli ags DescribeSandboxToolList --Region {{region}} --Limit 20 --Offset 0` | None | List tools |
| CreateSandboxTool | `tccli ags CreateSandboxTool --Region {{region}} --ToolName "{{name}}" --ToolType CodeSandbox --DefaultTimeout 3600` | Low | Returns ToolId |
| UpdateSandboxTool | `tccli ags UpdateSandboxTool --Region {{region}} --ToolId "{{tool_id}}" --Description "{{desc}}"` | Medium | Confirm field changes |
| DeleteSandboxTool | `tccli ags DeleteSandboxTool --Region {{region}} --ToolId "{{tool_id}}"` | **High** | Safety gate; check active instances first |
| StartSandboxInstance | `tccli ags StartSandboxInstance --Region {{region}} --ToolId "{{tool_id}}" --ToolName "{{name}}" --Timeout 3600` | Low | Returns InstanceId |
| DescribeSandboxInstanceList | `tccli ags DescribeSandboxInstanceList --Region {{region}} --Limit 20 --Offset 0` | None | Filter by InstanceIds/ToolId |
| StopSandboxInstance | `tccli ags StopSandboxInstance --Region {{region}} --InstanceId "{{instance_id}}"` | **High** | Safety gate; irreversible for instance |
| UpdateSandboxInstance | `tccli ags UpdateSandboxInstance --Region {{region}} --InstanceId "{{instance_id}}" --Timeout 3600` | Medium | Confirm changed fields |
| PauseSandboxInstance | `tccli ags PauseSandboxInstance --Region {{region}} --InstanceId "{{instance_id}}"` | Low | Status -> PAUSED |
| ResumeSandboxInstance | `tccli ags ResumeSandboxInstance --Region {{region}} --InstanceId "{{instance_id}}"` | Low | Status -> RUNNING |
| AcquireSandboxInstanceToken | `tccli ags AcquireSandboxInstanceToken --Region {{region}} --InstanceId "{{instance_id}}"` | Low | Returns access token; mask in logs |
| CreateAPIKey | `tccli ags CreateAPIKey --Region {{region}} --Name "{{name}}"` | Low | Secret shown once; mask immediately |
| DeleteAPIKey | `tccli ags DeleteAPIKey --Region {{region}} --KeyId "{{key_id}}"` | **High** | Safety gate; breaks active sessions |
| DescribeAPIKeyList | `tccli ags DescribeAPIKeyList --Region {{region}}` | None | List keys (masked) |
| CreatePreCacheImageTask | `tccli ags CreatePreCacheImageTask --Region {{region}} --Image "{{image}}" --ImageRegistryType DockerHub` | Low | Reduces cold start |
| DescribePreCacheImageTask | `tccli ags DescribePreCacheImageTask --Region {{region}} --Image "{{user.precache_image}}" --ImageDigest "{{user.image_digest}}" --ImageRegistryType DockerHub` | None | Query pre-cache task status |

> **Parameter names are case-sensitive as exposed by tccli.** Use `tccli ags <Action> --help` or `--generate-cli-skeleton` to confirm exact params before execution.

## JSON Output Parsing

```bash
# Extract ToolId
TOOL_ID=$(tccli ags CreateSandboxTool --Region ap-guangzhou \
  --ToolName "my-tool" --ToolType CodeSandbox --DefaultTimeout 3600 \
  | jq -r '.Response.ToolId')

# List tool IDs and statuses
tccli ags DescribeSandboxToolList --Region ap-guangzhou --Limit 20 \
  | jq -r '.Response.ToolSet[] | "\(.ToolId) \(.Status) \(.ToolName)"'

# Extract InstanceId
INSTANCE_ID=$(tccli ags StartSandboxInstance --Region ap-guangzhou \
  --ToolId "$TOOL_ID" --ToolName "my-tool" --Timeout 3600 \
  | jq -r '.Response.InstanceId')

# Poll instance status
tccli ags DescribeSandboxInstanceList --Region ap-guangzhou \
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
tccli ags DescribeSandboxToolList --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} --Limit 1
```

## SDK Fallback

If CLI is unavailable or incompatible, use Python SDK (`tencentcloud-sdk-python >= 3.0.1300`, module `tencentcloud.ags.v20250920`). See [api-sdk-usage.md](api-sdk-usage.md) and [sdk-code-examples.md](sdk-code-examples.md).
