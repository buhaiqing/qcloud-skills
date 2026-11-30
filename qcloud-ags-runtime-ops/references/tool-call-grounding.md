# Tool-Call Grounding — AGS Runtime

> **Scope**: `qcloud-ags-runtime-ops` tool-call grounding.
> **Primary path**: `tccli ags` (dual-path, verified tccli 3.1.211.1, ags v2025-09-20).
> **Fallback**: `tencentcloud-sdk-python` (`tencentcloud.ags.v20250920`).

## 1. Execution Path Grounding

| Check | Pass | Fail Action |
|---|---|---|
| `tccli --version` | Version printed | Report missing; offer install/upgrade (confirm) |
| `tccli ags help` | AGS actions listed | Ask confirmation, run `python3 -m pip install --upgrade tccli`, re-verify; fallback SDK |
| Credentials | env vars set | HALT (never ask for secret values) |
| Region | valid region or default ap-guangzhou | Ask/confirm region |

## 2. Action Grounding Map

| Action | Type | Required Params | Key Output | Safety/Note |
|---|---|---|---|---|
| AcquireDeploymentToken | read/sensitive | DeploymentId | Token, ExpiresAt | **Mask token**; never persist raw |
| AppendEvent | write | SpaceId, UserId, SessionId, Event | Event | EventIdDuplicate is error, not blind retry |
| CreateDeployment | create | DeploymentName | Deployment | Check name conflict; scaling/lifecycle affect runtime |
| CreateSession | create | SpaceId, UserId | Session | SessionIdDuplicate is error |
| CreateSessionSpace | create | Name | SessionSpace | Returns space info |
| DeleteDeployment | delete | DeploymentId | RequestId | **High**; confirm impact on running instances |
| DeleteSession | delete | SpaceId, UserId, SessionId | RequestId | **High**; irreversible history loss |
| DeleteSessionSpace | delete | SpaceId | RequestId | **High**; non-empty/protected checks |
| DescribeDeployment | read | DeploymentId | Deployment | Pre-check before modify/delete |
| DescribeDeploymentList | read | — | DeploymentSet, TotalCount | Paginated |
| DescribeEventCenterEvents | read | — | Events, TotalCount, StartTime, EndTime, Mode | Account-wide; time-bound recommended |
| DescribeEvents | read | SpaceId, UserId, SessionId | Events, TotalCount | Per-session; paginated |
| DescribeQuotaOverview | read | — | AccountQuotaOverview, QuotaGroupSet | Read-only |
| DescribeSession | read | SpaceId, UserId, SessionId | Session | Read-only |
| DescribeSessionSpace | read | SpaceId | SessionSpace | Pre-check before delete |
| DescribeSessionSpaces | read | — | SessionSpaces, TotalCount | Paginated |
| DescribeSessions | read | SpaceId | TotalCount, Sessions | Paginated; filter by AgentIds/UserIds/SessionIds |
| ModifyDeployment | update | DeploymentId | Deployment | **Medium**; before/after diff; affects running instances |
| ModifySession | update | SpaceId, UserId, SessionId | Session | Low risk |
| ModifySessionSpace | update | SpaceId, Name | SessionSpace | Low risk |

## 3. State Dependencies

```
CreateDeployment (DeploymentId)
  ├─ DescribeDeployment / DescribeDeploymentList
  ├─ ModifyDeployment (scaling/lifecycle/tags) [safety gate]
  ├─ AcquireDeploymentToken (secret, masked)
  └─ DeleteDeployment [safety gate]

CreateSessionSpace (SpaceId)
  ├─ DescribeSessionSpace / DescribeSessionSpaces
  ├─ ModifySessionSpace
  ├─ CreateSession (SpaceId, UserId -> Session)
  │   ├─ DescribeSession / DescribeSessions
  │   ├─ ModifySession
  │   ├─ AppendEvent (EventId unique)
  │   ├─ DescribeEvents
  │   └─ DeleteSession [safety gate]
  └─ DeleteSessionSpace [safety gate; must be empty, not default]

DescribeQuotaOverview (read-only, account scope)
DescribeEventCenterEvents (read-only, account scope, time-ranged)
```

## 4. Hallucination Guards

- **Wrong product**: do not use `tccli agsx` (does not exist). Use `tccli ags`.
- **Wrong skill boundary**: SandboxTool/Instance/APIKey/Snapshot/PreCache/GPU -> `qcloud-agsx-ops`; Registry/Record/approval/package -> `qcloud-ags-registry-ops`.
- **Param hallucination**: validate param names via `tccli ags <Action> --help` / `--generate-cli-skeleton` or ags_api.json.
- **State hallucination**: never Delete/Modify before confirming resource exists via Describe*.
- **Secret leakage**: never log raw deployment token; mask as `<masked>` or `tok-****<last4>`.
- **Idempotency hallucination**: `EventIdDuplicate` and `SessionIdDuplicate` are errors, not success.

## 5. Trace Fields (minimum)

Record: execution path (CLI/SDK), tccli version, `tccli ags help` evidence when relevant, command/request (masked), response `RequestId`/resource IDs, polling/verification tail, and fallback reason. Mask all credentials and deployment tokens.
