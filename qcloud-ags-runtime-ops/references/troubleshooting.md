# AGS Runtime Troubleshooting Playbook

## Symptom -> Cause -> Fix

### 1. CreateDeployment fails with `ResourceInUse.DeploymentName`

| Possible Cause | Diagnostic | Fix |
|---|---|---|
| Deployment name already exists | `DescribeDeploymentList` filter by name | Reuse existing deployment or choose a new `DeploymentName` |

### 2. ModifyDeployment causes unexpected capacity/idle behavior

| Possible Cause | Diagnostic | Fix |
|---|---|---|
| Scaling/lifecycle changed running instances | `DescribeDeployment` compare before/after | Revert to prior config; apply changes with before/after diff and confirmation |
| MaxInstanceCount too low | Quota/usage vs config | Increase `MaxInstanceCount` within quota; check `DescribeQuotaOverview` |

### 3. DeleteSessionSpace fails with `ResourceInUse.SessionSpaceNotEmpty`

| Possible Cause | Diagnostic | Fix |
|---|---|---|
| Space still has sessions/events/user state | `DescribeSessions --SpaceId ...`; inspect events | Delete/migrate sessions after confirmation; retry delete only when empty |
| Default space protected | Error `InvalidParameter.DefaultSessionSpaceProtected` | Do not delete default space; use a non-default space |

### 4. CreateSession fails with `InvalidParameter.SessionIdDuplicate`

| Possible Cause | Diagnostic | Fix |
|---|---|---|
| SessionId already used in space/user scope | `DescribeSession` for same tuple | Use a new SessionId or explicitly reuse existing session; do not blind-retry |

### 5. AppendEvent fails with `InvalidParameter.EventIdDuplicate`

| Possible Cause | Diagnostic | Fix |
|---|---|---|
| EventId already exists | `DescribeEvents` and inspect event IDs | Treat as duplicate-write error; only write a new EventId if a new event is intended |

### 6. DescribeSession returns `ResourceNotFound.SessionNotExist`

| Possible Cause | Diagnostic | Fix |
|---|---|---|
| Session does not exist | `DescribeSessions --SpaceId ...` | Verify SessionId/UserId/SpaceId/AgentId |
| UserId not authorized for session | Confirm caller identity/app context | Use correct UserId/AgentId or fix permissions |

### 7. AcquireDeploymentToken token leaked in logs

| Possible Cause | Diagnostic | Fix |
|---|---|---|
| Raw token printed/logged | Audit trace/log output | Treat as credential exposure: rotate/re-acquire token if needed, scrub logs where possible, enforce `<masked>` output |

### 8. tccli ags unavailable / version incompatible

| Possible Cause | Diagnostic | Fix |
|---|---|---|
| tccli not installed | `tccli --version` fails | Install: `python3 -m pip install tccli` (confirm with user) |
| tccli too old / ags missing | `tccli ags help` returns invalid/unknown | Ask confirmation, run `python3 -m pip install --upgrade tccli`, re-verify |
| Upgrade failed | pip error | Report error; fall back to Python SDK path and record reason |

## Escalation

- Ticket: https://console.cloud.tencent.com/workorder/category
- Provide: RequestId, DeploymentId/SpaceId/SessionId, region, timestamp (UTC), and masked command/trace.
