# AGS Runtime Integration Patterns

## Composition with Sibling Skills

| Need | Skill | How it composes |
|---|---|---|
| SandboxTool / SandboxInstance / APIKey / Snapshot / PreCache / GPU | `qcloud-agsx-ops` | Runtime Deployment references `ToolId` from sandbox kernel; runtime manages scaling/lifecycle, sandbox kernel manages tool/instance primitives |
| Registry / Record / approval / skill package | `qcloud-ags-registry-ops` | Registry publishes/approves skill artifacts; runtime consumes deployment/runtime configuration downstream |
| CAM permissions | `qcloud-cam-ops` | Grant least-privilege `ags:*` actions for runtime operators |
| Logging | `qcloud-cls-ops` | Store/audit runtime event exports and operation traces |
| Metrics & alarms | `qcloud-monitor-ops` | Alarm on quota pressure, config drift, operational anomalies (via verified metrics sources) |
| Cost/quota analysis | `qcloud-finops-ops` | Review deployment sizing and quota usage |

## Pattern 1: Deployment Lifecycle (CLI)

```bash
# Create deployment
tccli ags CreateDeployment --region ap-guangzhou \
  --DeploymentName "prod-deploy" --ToolId "stool-xxx" \
  --ScalingConfiguration '{"MinInstanceCount":1,"MaxInstanceCount":5}' \
  --LifecycleConfiguration '{"IdleTimeoutSeconds":300,"IdleAction":"STOP"}'

# Verify
tccli ags DescribeDeployment --region ap-guangzhou --DeploymentId "dep-xxx"

# Modify with confirmation (before/after diff required)
tccli ags ModifyDeployment --region ap-guangzhou --DeploymentId "dep-xxx" \
  --LifecycleConfiguration '{"IdleTimeoutSeconds":600,"IdleAction":"STOP"}'
```

## Pattern 2: Session Space + Session + Event

```bash
# Create space
tccli ags CreateSessionSpace --region ap-guangzhou --Name "prod-space"

# Create session
tccli ags CreateSession --region ap-guangzhou \
  --SpaceId "sp-xxx" --UserId "user-1" --Title "demo"

# Append event (EventId must be unique)
tccli ags AppendEvent --region ap-guangzhou \
  --SpaceId "sp-xxx" --UserId "user-1" --SessionId "sess-xxx" \
  --Event '{"EventId":"evt-001","Type":"message","Content":"hello"}'

# Read events
tccli ags DescribeEvents --region ap-guangzhou \
  --SpaceId "sp-xxx" --UserId "user-1" --SessionId "sess-xxx" --Limit 20
```

## Pattern 3: Deployment Token Handling

```bash
# Acquire token (mask output!)
RESP=$(tccli ags AcquireDeploymentToken --region ap-guangzhou --DeploymentId "dep-xxx")
echo "$RESP" | jq '{RequestId:.Response.RequestId,ExpiresAt:.Response.ExpiresAt,Token:"<masked>"}'
```

## Anti-Patterns

- Do not delete SessionSpace before checking it is empty and not default-protected.
- Do not modify Deployment scaling/lifecycle without before/after diff and confirmation.
- Do not log raw deployment tokens.
- Do not blind-retry `AppendEvent` with same `EventId` after `EventIdDuplicate`.
- Do not use `tccli agsx` (product does not exist).
