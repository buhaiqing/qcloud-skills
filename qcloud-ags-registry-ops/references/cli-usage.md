# AGS Registry CLI Usage (tccli ags)

## Overview

`tccli ags` provides the CLI execution path for AGS Registry / Record / approval / skill-package operations. CLI output is JSON by default. Use the Python SDK as fallback when `tccli` is unavailable, too old to support `ags`, or when an edge-case parameter is not exposed by CLI.

## Prerequisites

- `tccli` installed and configured (`tccli configure`)
- Credentials: `TENCENTCLOUD_SECRET_ID`, `TENCENTCLOUD_SECRET_KEY`
- Region: `TENCENTCLOUD_REGION` (default `ap-guangzhou`)

## tccli Version Compatibility and Auto-Upgrade

AGS support in `tccli` is verified with **tccli 3.1.211.1** (`tccli ags help` returns AGS action list, API version `2025-09-20`, 70 actions). This skill owns 19 Registry/Record actions.

### Pre-flight Compatibility Check

```bash
# 1) Check tccli presence and version
tccli --version

# 2) Check AGS subcommand support
tccli ags help
```

**Expected**: `tccli ags help` shows `AVAILABLE ACTIONS` including `CreateRegistry`, `CreateRegistryRecord`, `ApproveRegistryRecord`, etc.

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
tccli ags DescribeRegistryList --region ap-guangzhou --Limit 20 --Offset 0

# Credentials from env vars: TENCENTCLOUD_SECRET_ID, TENCENTCLOUD_SECRET_KEY
# Region via --region
# JSON output by default; parse with jq
```

## Verified CLI Operations

| Action | Command Pattern | Risk | Notes |
|--------|-----------------|------|-------|
| CreateRegistry | `tccli ags CreateRegistry --region {{region}} --Name "{{name}}" --ApprovalMode MANUAL` | Low | Returns RegistryId |
| DescribeRegistry | `tccli ags DescribeRegistry --region {{region}} --RegistryId "{{registry_id}}"` | None | Read |
| DescribeRegistryList | `tccli ags DescribeRegistryList --region {{region}} --Limit 20 --Offset 0` | None | Paginated |
| UpdateRegistry | `tccli ags UpdateRegistry --region {{region}} --RegistryId "{{registry_id}}" --Description "{{desc}}"` | Medium | Description only |
| DeleteRegistry | `tccli ags DeleteRegistry --region {{region}} --RegistryId "{{registry_id}}"` | **High** | Safety gate; irreversible |
| CreateRegistryRecord | `tccli ags CreateRegistryRecord --region {{region}} --RegistryId "{{registry_id}}" --Name "{{name}}" --DescriptorType "{{type}}"` | Medium | May return UploadURL; mask |
| DescribeRegistryRecord | `tccli ags DescribeRegistryRecord --region {{region}} --RegistryId "{{registry_id}}" --RecordId "{{record_id}}"` | None | Optional VersionId/Label |
| DescribeRegistryRecordList | `tccli ags DescribeRegistryRecordList --region {{region}} --RegistryId "{{registry_id}}" --Limit 20 --Offset 0` | None | Paginated |
| UpdateRegistryRecord | `tccli ags UpdateRegistryRecord --region {{region}} --RegistryId "{{registry_id}}" --RecordId "{{record_id}}"` | Medium | May return UploadURL; mask |
| DeleteRegistryRecord | `tccli ags DeleteRegistryRecord --region {{region}} --RegistryId "{{registry_id}}" --RecordId "{{record_id}}"` | **High** | Safety gate; optional VersionId |
| DescribeRegistryRecordVersionList | `tccli ags DescribeRegistryRecordVersionList --region {{region}} --RegistryId "{{registry_id}}" --Limit 20 --Offset 0` | None | Optional RecordId |
| PreviewRegistryRecord | `tccli ags PreviewRegistryRecord --region {{region}} --RegistryId "{{registry_id}}" --RecordId "{{record_id}}"` | None | Resolve before approve |
| ApproveRegistryRecord | `tccli ags ApproveRegistryRecord --region {{region}} --RegistryId "{{registry_id}}" --RecordId "{{record_id}}" --VersionId "{{version_id}}" --Comment "{{comment}}"` | **High** | Safety gate; preview first |
| RejectRegistryRecord | `tccli ags RejectRegistryRecord --region {{region}} --RegistryId "{{registry_id}}" --RecordId "{{record_id}}" --VersionId "{{version_id}}" --Comment "{{comment}}"` | Medium | Requires comment |
| CancelRegistryRecord | `tccli ags CancelRegistryRecord --region {{region}} --RegistryId "{{registry_id}}" --RecordId "{{record_id}}" --VersionId "{{version_id}}" --Comment "{{comment}}"` | Medium | Requires comment |
| SyncRegistryRecord | `tccli ags SyncRegistryRecord --region {{region}} --RegistryId "{{registry_id}}" --RecordId "{{record_id}}"` | Medium | Inspect SyncStatus/ErrorCode |
| DescribeRegistryAuditLogList | `tccli ags DescribeRegistryAuditLogList --region {{region}} --RegistryId "{{registry_id}}" --Limit 20 --Offset 0` | None | Audit trail |
| GetSkillPackageUploadURL | `tccli ags GetSkillPackageUploadURL --region {{region}} --RegistryId "{{registry_id}}" --RecordId "{{record_id}}" --VersionId "{{version_id}}"` | Medium | Mask UploadURL |
| GetSkillPackageDownloadURL | `tccli ags GetSkillPackageDownloadURL --region {{region}} --RegistryId "{{registry_id}}" --RecordId "{{record_id}}"` | Medium | Mask DownloadURL; capture SHA256 |

> **Parameter names are case-sensitive as exposed by tccli.** Use `tccli ags <Action> --help` or `--generate-cli-skeleton` to confirm exact params before execution.

## JSON Output Parsing

```bash
# Extract RegistryId
REGISTRY_ID=$(tccli ags CreateRegistry --region ap-guangzhou \
  --Name "team-registry" --ApprovalMode MANUAL \
  | jq -r '.Response.RegistryId')

# List registries
tccli ags DescribeRegistryList --region ap-guangzhou --Limit 20 \
  | jq -r '.Response.RegistrySet[] | "\(.RegistryId) \(.Name)"'

# Preview before approval (mask sensitive fields in logs)
tccli ags PreviewRegistryRecord --region ap-guangzhou \
  --RegistryId "$REGISTRY_ID" --RecordId "$RECORD_ID" --VersionId "$VERSION_ID" \
  | jq -r '.Response.ResolvedVersionId'

# Get download URL - MASK in trace
tccli ags GetSkillPackageDownloadURL --region ap-guangzhou \
  --RegistryId "$REGISTRY_ID" --RecordId "$RECORD_ID" --VersionId "$VERSION_ID" \
  | jq '{ResolvedVersionId:.Response.ResolvedVersionId,SHA256:.Response.SHA256,ExpireTime:.Response.ExpireTime,DownloadURL:"<masked-presigned-url>"}'
```

## Safety Gates (CLI)

| Operation | Required Gate |
|-----------|---------------|
| DeleteRegistry | Confirm RegistryId/name; surface impact; explicit confirmation |
| DeleteRegistryRecord | Confirm RegistryId/RecordId and whole-record vs VersionId scope |
| ApproveRegistryRecord | Preview/resolve version first; confirm VersionId+Comment |
| RejectRegistryRecord / CancelRegistryRecord | Confirm VersionId+Comment |
| GetSkillPackageUploadURL / GetSkillPackageDownloadURL | Mask presigned URL in logs/trace; confirm target version |
| tccli auto-upgrade | Show current/target version; get explicit user confirmation before `pip install --upgrade tccli` |

## Credential Verification

```bash
test -n "$TENCENTCLOUD_SECRET_ID" && echo "SecretId: set"
test -n "$TENCENTCLOUD_SECRET_KEY" && echo "SecretKey: set"
tccli ags DescribeRegistryList --region ${TENCENTCLOUD_REGION:-ap-guangzhou} --Limit 1
```

## SDK Fallback

If CLI is unavailable or incompatible, use Python SDK (`tencentcloud-sdk-python >= 3.0.1300`, module `tencentcloud.ags.v20250920`). See [api-sdk-usage.md](api-sdk-usage.md) and [sdk-code-examples.md](sdk-code-examples.md).
