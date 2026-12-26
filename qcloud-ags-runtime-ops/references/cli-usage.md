# AGS Runtime CLI Usage (tccli ags)

## Overview

`tccli ags` provides the CLI execution path for AGS Runtime operations (Deployment, SessionSpace, Session, Event, Quota). CLI output is JSON by default. Use the Python SDK as fallback when `tccli` is unavailable, too old to support `ags`, or when an edge-case parameter is not exposed by CLI.

## Prerequisites

- `tccli` installed and configured (`tccli configure`)
- Credentials: `TENCENTCLOUD_SECRET_ID`, `TENCENTCLOUD_SECRET_KEY`
- Region: `TENCENTCLOUD_REGION` (default `ap-guangzhou`)

## tccli Version Compatibility and Auto-Upgrade

AGS support in `tccli` is verified with **tccli 3.1.211.1** (`tccli ags help` returns AGS action list, API version `2025-09-20`, 70 actions total; this skill owns 20).

### Pre-flight Compatibility Check

| Check | Command | Expected | On Failure |
|---|---|---|---|
| tccli installed | `tccli --version` | Version printed | Report missing; offer install/upgrade with confirmation; fallback SDK |
| AGS support | `tccli ags help` | Shows AGS actions incl. CreateDeployment, CreateSessionSpace | Ask confirmation; upgrade; re-verify; fallback SDK |
| Credentials | `test -n "$TENCENTCLOUD_SECRET_ID" && test -n "$TENCENTCLOUD_SECRET_KEY"` | Non-empty | HALT; configure env |
| Region | `--region` or `TENCENTCLOUD_REGION` | Valid region (default ap-guangzhou) | Suggest valid region |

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
tccli ags DescribeDeploymentList --region ap-guangzhou --Limit 20 --Offset 0
```

- Credentials from env vars: `TENCENTCLOUD_SECRET_ID`, `TENCENTCLOUD_SECRET_KEY`
- Region via `--region`
- JSON output by default; parse with `jq`

## CLI Operations (20 actions)

| Action | Command Pattern | Risk | Notes |
|---|---|---|---|
| AcquireDeploymentToken | `tccli ags AcquireDeploymentToken --region {{region}} --DeploymentId "{{deployment_id}}"` **(req: DeploymentId)** | Low (secret) | Mask token; record ExpiresAt |
| AppendEvent | `tccli ags AppendEvent --region {{region}} --SpaceId "{{space_id}}" --UserId "{{user_id}}" --SessionId "{{session_id}}" --Event '{{event_json}}' [--AgentId "{{agent_id}}"]` **(req: SpaceId,UserId,SessionId,Event)** | Low | Duplicate EventId => error |
| CreateDeployment | `tccli ags CreateDeployment --region {{region}} --DeploymentName "{{name}}" [--ToolId "{{tool_id}}"] [--ScalingConfiguration '{{json}}'] [--LifecycleConfiguration '{{json}}'] [--AffinityConfiguration '{{json}}'] [--Tags '[...]']` **(req: DeploymentName)** | Low | Returns Deployment |
| CreateSession | `tccli ags CreateSession --region {{region}} --SpaceId "{{space_id}}" --UserId "{{user_id}}" [--AgentId "{{agent_id}}"] [--SessionId "{{session_id}}"] [--Title "{{title}}"] [--State '{{json}}'] [--Metadata '[...]']` **(req: SpaceId,UserId)** | Low | Duplicate SessionId => error |
| CreateSessionSpace | `tccli ags CreateSessionSpace --region {{region}} --Name "{{name}}" [--Description "{{desc}}"] [--Tags '[...]']` **(req: Name)** | Low | Returns SessionSpace |
| DeleteDeployment | `tccli ags DeleteDeployment --region {{region}} --DeploymentId "{{deployment_id}}"` **(req: DeploymentId)** | **High** | Safety gate; confirm impact |
| DeleteSession | `tccli ags DeleteSession --region {{region}} --SpaceId "{{space_id}}" --UserId "{{user_id}}" --SessionId "{{session_id}}" [--AgentId "{{agent_id}}"]` **(req: SpaceId,UserId,SessionId)** | **High** | Irreversible session/history loss |
| DeleteSessionSpace | `tccli ags DeleteSessionSpace --region {{region}} --SpaceId "{{space_id}}"` **(req: SpaceId)** | **High** | Fails if non-empty; default protected |
| DescribeDeployment | `tccli ags DescribeDeployment --region {{region}} --DeploymentId "{{deployment_id}}"` **(req: DeploymentId)** | None | Read-only |
| DescribeDeploymentList | `tccli ags DescribeDeploymentList --region {{region}} [--Offset 0] [--Limit 20] [--Filters '[...]']` | None | Paginated |
| DescribeEventCenterEvents | `tccli ags DescribeEventCenterEvents --region {{region}} [--Filters '[...]'] [--StartTime "{{iso}}"] [--EndTime "{{iso}}"] [--Offset 0] [--Limit 20] [--Order ASC|DESC] [--Mode "{{mode}}"]` | None | Account-wide, time-ranged |
| DescribeEvents | `tccli ags DescribeEvents --region {{region}} --SpaceId "{{space_id}}" --UserId "{{user_id}}" --SessionId "{{session_id}}" [--AgentId "{{agent_id}}"] [--Author "{{author}}"] [--AfterTimestamp "{{ts}}"] [--Offset 0] [--Limit 20]` **(req: SpaceId,UserId,SessionId)** | None | Per-session events |
| DescribeQuotaOverview | `tccli ags DescribeQuotaOverview --region {{region}} [--Offset 0] [--Limit 20] [--Filters '[...]']` | None | Read-only quota |
| DescribeSession | `tccli ags DescribeSession --region {{region}} --SpaceId "{{space_id}}" --UserId "{{user_id}}" --SessionId "{{session_id}}" [--AgentId "{{agent_id}}"] [--NumRecentEvents 10] [--AfterTimestamp "{{ts}}"]` **(req: SpaceId,UserId,SessionId)** | None | Read-only |
| DescribeSessionSpace | `tccli ags DescribeSessionSpace --region {{region}} --SpaceId "{{space_id}}"` **(req: SpaceId)** | None | Read-only |
| DescribeSessionSpaces | `tccli ags DescribeSessionSpaces --region {{region}} [--Offset 0] [--Limit 20] [--Filters '[...]']` | None | Paginated |
| DescribeSessions | `tccli ags DescribeSessions --region {{region}} --SpaceId "{{space_id}}" [--AgentIds '[...]'] [--UserIds '[...]'] [--SessionIds '[...]'] [--Filters '[...]'] [--Offset 0] [--Limit 20]` **(req: SpaceId)** | None | Paginated |
| ModifyDeployment | `tccli ags ModifyDeployment --region {{region}} --DeploymentId "{{deployment_id}}" [--ScalingConfiguration '{{json}}'] [--LifecycleConfiguration '{{json}}'] [--Tags '[...]']` **(req: DeploymentId)** | **Medium** | Safety gate; affects running instances |
| ModifySession | `tccli ags ModifySession --region {{region}} --SpaceId "{{space_id}}" --UserId "{{user_id}}" --SessionId "{{session_id}}" [--Title "{{title}}"] [--Metadata '[...]']` **(req: SpaceId,UserId,SessionId)** | Low | Update title/metadata |
| ModifySessionSpace | `tccli ags ModifySessionSpace --region {{region}} --SpaceId "{{space_id}}" --Name "{{name}}" [--Description "{{desc}}"]` **(req: SpaceId,Name)** | Low | Rename/update description |

> **Parameter names are case-sensitive as exposed by tccli.** Use `tccli ags <Action> --help` or `--generate-cli-skeleton` to confirm exact params before execution.

## JSON Output Parsing

```bash
# Extract DeploymentId
DEPLOY_ID=$(tccli ags CreateDeployment --region ap-guangzhou \
  --DeploymentName "prod-deploy" \
  | jq -r '.Response.Deployment.DeploymentId')

# List deployments
tccli ags DescribeDeploymentList --region ap-guangzhou --Limit 20 \
  | jq -r '.Response.DeploymentSet[] | "\(.DeploymentId) \(.DeploymentName)"'

# Acquire deployment token (MASK output)
TOKEN_RESP=$(tccli ags AcquireDeploymentToken --region ap-guangzhou \
  --DeploymentId "$DEPLOY_ID")
echo "$TOKEN_RESP" | jq '{RequestId:.Response.RequestId, ExpiresAt:.Response.ExpiresAt, Token:"<masked>"}'
```

## Safety Gates (CLI)

| Operation | Required Gate |
|---|---|
| DeleteDeployment | Confirm DeploymentId/name; show DescribeDeployment; warn running instances/scaling impact |
| DeleteSessionSpace | Confirm SpaceId/name; warn non-empty/protected default; check contents |
| DeleteSession | Confirm SpaceId/UserId/SessionId; warn irreversible history loss |
| ModifyDeployment | Show before/after ScalingConfiguration/LifecycleConfiguration/Tags; warn running instances affected |
| AcquireDeploymentToken | Mask token in all output/logs; never persist raw token |
| tccli auto-upgrade | Show current/target version; get explicit user confirmation before `pip install --upgrade tccli` |

## Credential Verification

```bash
test -n "$TENCENTCLOUD_SECRET_ID" && echo "SecretId: set"
test -n "$TENCENTCLOUD_SECRET_KEY" && echo "SecretKey: set"
tccli ags DescribeQuotaOverview --region ${TENCENTCLOUD_REGION:-ap-guangzhou}
```

## SDK Fallback

If CLI is unavailable or incompatible, use Python SDK (`tencentcloud-sdk-python`, module `tencentcloud.ags.v20250920`). See [api-sdk-usage.md](api-sdk-usage.md) and [sdk-code-examples.md](sdk-code-examples.md).
