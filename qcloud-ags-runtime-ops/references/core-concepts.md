# AGS Runtime Core Concepts

## Domain Model

```
Account / App (ags.tencentcloudapi.com, v2025-09-20)
  ├── Deployment (dep-xxx?) — named group of sandbox instances
  │     ├── ToolId -> SandboxTool (owned by qcloud-agsx-ops)
  │     ├── ScalingConfiguration (MinInstanceCount, MaxInstanceCount, MaxInstanceRequestConcurrency)
  │     ├── LifecycleConfiguration (IdleTimeoutSeconds, IdleAction: STOP|...)
  │     ├── AffinityConfiguration (Mode: BEST_EFFORT|..., HeaderName)
  │     └── DeploymentToken (acquired via AcquireDeploymentToken, secret, expires)
  ├── SessionSpace (sp-xxx?) — tenant space owning sessions/events/user state
  │     └── Session (session within space, keyed by SpaceId+UserId+SessionId[+AgentId])
  │           ├── State (SessionState)
  │           ├── Metadata (MetadataVar[])
  │           └── Event (EventInfo, append-only via AppendEvent)
  └── Quota (account-level overview + quota groups, read-only)
```

> ID prefixes should be confirmed from live API responses; do not hardcode assumptions in automation. Use Describe* responses as source of truth.

## Resource Models

### Deployment

A Deployment is a named runtime pool backed by a SandboxTool. It controls how sandbox instances are scaled and reclaimed.

| Field | Type | Notes |
|---|---|---|
| DeploymentName | String | Required on create; unique per account/region context |
| ToolId | String | Optional; sandbox tool backing the deployment |
| ScalingConfiguration | Object | MinInstanceCount, MaxInstanceCount, MaxInstanceRequestConcurrency |
| LifecycleConfiguration | Object | IdleTimeoutSeconds, IdleAction (e.g. STOP) |
| AffinityConfiguration | Object | Mode (BEST_EFFORT etc.), HeaderName |
| Tags | Tag[] | Resource tags |

**Lifecycle/impact:** Modifying scaling/lifecycle affects running instances (capacity, idle timeout, idle action). Deleting a deployment is destructive and can disrupt active capacity.

### SessionSpace

A SessionSpace is a tenant boundary that owns sessions, events, and user state.

| Field | Type | Notes |
|---|---|---|
| SpaceId | String | Resource identifier |
| Name | String | Required on create/modify |
| Description | String | Optional |
| Tags | Tag[] | Optional on create |

**Constraints:** `ResourceInUse.SessionSpaceNotEmpty` blocks deletion when space still holds data. `InvalidParameter.DefaultSessionSpaceProtected` means default space cannot be deleted. `ResourceNotFound.SessionSpaceNotExist` means space missing or not in current app/region.

### Session

A Session is a conversation/runtime context inside a SessionSpace, addressed by `(SpaceId, UserId, SessionId[, AgentId])`.

| Field | Type | Notes |
|---|---|---|
| SpaceId | String | Required |
| UserId | String | Required |
| SessionId | String | Optional on create; required for describe/modify/delete/append event |
| AgentId | String | Optional scoping key |
| Title | String | Optional |
| State | SessionState | Optional on create |
| Metadata | MetadataVar[] | Optional on create/modify |

**Constraints:** `InvalidParameter.SessionIdDuplicate` means SessionId already taken. `ResourceNotFound.SessionNotExist` covers missing session or UserId not authorized for it.

### Event

Events are append-only records in a session.

| Operation | Scope | Key params |
|---|---|---|
| AppendEvent | Write one event to a session | SpaceId, UserId, SessionId, Event (EventInfo), optional AgentId |
| DescribeEvents | Read events for one session | SpaceId, UserId, SessionId, optional AgentId/Author/AfterTimestamp/Offset/Limit |
| DescribeEventCenterEvents | Read account-wide events | Filters, StartTime, EndTime, Offset, Limit, Order, Mode |

**Constraints:** `InvalidParameter.EventIdDuplicate` means EventId already exists — retrying with the same EventId is not an idempotent success.

### Quota

`DescribeQuotaOverview` returns account quota overview and quota groups. Read-only; use for capacity planning before scaling deployments.

## Key Limits and Safety Notes

- Deployment scaling/lifecycle changes affect running instances — treat `ModifyDeployment` as safety-gated.
- SessionSpace deletion is blocked when non-empty; default space may be protected.
- Session deletion is irreversible.
- Deployment tokens are secrets: mask in traces/logs, never persist raw value.
- All mutating operations should capture `RequestId` for traceability.
