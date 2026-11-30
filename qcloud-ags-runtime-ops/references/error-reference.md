# AGS Runtime Error Reference

This file contains AGS Runtime-specific error codes. Use **only codes present in** `tencentcloud.ags.v20250920.errorcodes` and relevant to Deployment/SessionSpace/Session/Event/Quota operations.

## Error Code Reference

| Code | Meaning | Retry? | Agent Action |
|---|---|---:|---|
| `AuthFailure` | CAM signature/authentication failed | No | HALT; check credentials and clock |
| `AuthFailure.UnauthorizedOperation` | Request not CAM-authorized | No | HALT; delegate to `qcloud-cam-ops` |
| `FailedOperation` | Generic operation failure | Maybe | Inspect message/RequestId; retry only if transient |
| `FailedOperation.RequestInProgress` | Request is being processed (idempotency) | Yes (3×, 5s) | Wait and query state before retry |
| `InternalError` | Server-side internal error | Yes (3×) | Exponential backoff; escalate with RequestId |
| `InvalidParameter` | Parameter validation failed | No | Fix parameter per `tccli ags <Action> help` / api spec |
| `InvalidParameter.DefaultSessionSpaceProtected` | Default session space is protected | No | HALT; choose a non-default SessionSpace |
| `InvalidParameter.EventIdDuplicate` | EventId already exists | No | Do not blind-retry same EventId; inspect intent |
| `InvalidParameter.SessionIdDuplicate` | SessionId already taken | No | Use a new SessionId or explicit reuse strategy |
| `LimitExceeded.Deployment` | Deployment quota/limit exceeded | No | HALT; review quota or request increase |
| `RequestLimitExceeded` | API rate limit exceeded | Yes (3×) | Exponential backoff 2s/4s/8s |
| `ResourceInUse.Deployment` | Deployment is in use | No | HALT; inspect deployment state/dependencies |
| `ResourceInUse.DeploymentName` | Deployment name already in use | No | Reuse existing or choose a new name |
| `ResourceInUse.SessionSpaceNotEmpty` | SessionSpace still holds sessions/events/user state | No | HALT; clean/migrate contents before delete |
| `ResourceNotFound.Deployment` | Deployment not found | No | Verify DeploymentId/region; run DescribeDeploymentList |
| `ResourceNotFound.SessionNotExist` | Session missing or UserId not authorized | No | Verify SpaceId/UserId/SessionId/AgentId and permissions |
| `ResourceNotFound.SessionSpaceNotExist` | SessionSpace missing or not in current app/region | No | Verify SpaceId/region/app context |
| `ResourceUnavailable.Deployment` | Deployment unavailable | Maybe | Wait and retry; check deployment status |
| `UnauthorizedOperation` | CAM policy denies action | No | HALT; grant required `ags:*` permission |
| `UnknownParameter` | Unknown parameter | No | Remove/fix parameter; check API version |
| `UnsupportedOperation` | Operation not supported | No | Check region/API version/operation constraints |

## Notes

- **Do not cite registry/sandbox-kernel-only codes** (e.g. `ResourceNotFound.RegistryRecord`, `ResourceNotFound.SandboxTool`) in this skill's error reference.
- Always capture `RequestId` from the error response for escalation.
- For `AcquireDeploymentToken`, never include raw token in error traces; mask it.
