# AGSX Error Code Reference (TE-6)

AGSX-specific error code taxonomy for sandbox-kernel operations (SandboxTool / SandboxInstance / APIKey / Snapshot / PreCache / GPU). Moved from SKILL.md (TE-6).

> Source: `tencentcloud.ags.v20250920.errorcodes` (111 codes total, verified 2026-12-02). Only codes relevant to AGSX sandbox-kernel operations or common AGS handling are listed. Registry-only and Runtime-only codes belong to `qcloud-ags-registry-ops` / `qcloud-ags-runtime-ops`.

## Common AGS Errors

| Code | Meaning | Retry? | Agent Action |
|------|---------|--------|--------------|
| `AuthFailure` | Credential/authentication failed | No | HALT; verify `TENCENTCLOUD_SECRET_ID/KEY`, clock, and CAM identity |
| `AuthFailure.UnauthorizedOperation` | Request not CAM-authorized | No | HALT; delegate to `qcloud-cam-ops` for required `ags:*` permissions |
| `FailedOperation` | Generic operation failure | Maybe | Inspect `Response.Error.Message` and `RequestId`; retry only if transient |
| `FailedOperation.RequestInProgress` | Concurrent/idempotent request in progress | Yes (3×, 30s) | Wait for stable state; query Describe* before retry |
| `InternalError` | Server-side internal error | Yes (3×) | Exponential backoff 2s/4s/8s; escalate with RequestId |
| `RequestLimitExceeded` | API rate limit exceeded | Yes (3×) | Exponential backoff 1s/2s/4s |
| `UnauthorizedOperation` | CAM policy denies action | No | HALT; grant required `ags:*` permission |
| `UnsupportedOperation` | Operation not supported in region/context | No | Verify region, API version, and operation constraints |
| `InvalidParameter` | Parameter validation failed | No | Fix parameter; check `tccli ags <Action> --help` / API spec |
| `UnknownParameter` | Unknown parameter | No | Remove/fix parameter; check API version |
| `MissingParameter` | Required parameter missing | No | Provide required parameter per API spec |

## AGSX Sandbox Kernel Errors

| Code | Meaning | Retry? | Agent Action |
|------|---------|--------|--------------|
| `ResourceNotFound.SandboxTool` | Sandbox tool not found | No | Verify `ToolId/ToolName`; run `DescribeSandboxToolList` |
| `ResourceNotFound.SandboxInstance` | Sandbox instance not found | No | Verify `InstanceId`; run `DescribeSandboxInstanceList` or `DescribeSandboxInstances` |
| `ResourceInUse.SandboxTool` | Sandbox tool is in use | No | HALT; inspect dependent instances via `DescribeSandboxInstanceList --Filters` before delete/update |
| `ResourceUnavailable.SandboxTool` | Sandbox tool unavailable | Maybe | Wait and retry; check tool status via Describe* |
| `UnsupportedOperation.SandboxInstance` | Sandbox instance operation not supported in current state/context | No | Check instance status and operation constraints; do not blind-retry |
| `LimitExceeded.SandboxInstance` | Sandbox instance quota reached | No | HALT; review running instances/quota; request increase if needed |
| `LimitExceeded.APIKeyQuota` | API key quota reached | No | HALT; review existing keys via `DescribeAPIKeyList`; delete unused keys only with confirmation |
| `LimitExceeded.PreCacheImageCleanupPolicy` | Pre-cache image cleanup policy quota reached | No | HALT; review policies via `DescribePreCacheImageCleanupPolicyList` |
| `FailedOperation.PreCacheFailed` | Pre-cache image task failed | No | Check `DescribePreCacheImageTask`; verify image/registry/credentials; fix and retry as new task if needed |

## AGSX Parameter / Image / Network Errors

| Code | Meaning | Retry? | Agent Action |
|------|---------|--------|--------------|
| `InvalidParameter.ToolId` | ToolId parameter invalid | No | Verify `ToolId`; call `DescribeSandboxToolList` |
| `InvalidParameterValue.ToolType` | ToolType value invalid | No | Use a valid ToolType supported by AGS API spec |
| `InvalidParameterValue.SandboxTool` | SandboxTool parameter value invalid | No | Fix SandboxTool fields per API spec |
| `InvalidParameterValue.ToolIds` | ToolIds value invalid | No | Fix ToolIds format/filter |
| `InvalidParameterValue.InstanceIds` | InstanceIds value invalid | No | Fix InstanceIds format/filter |
| `InvalidParameterValue.Timeout` | Timeout value invalid | No | Use valid timeout range per API spec |
| `InvalidParameterValue.Image` | Image value invalid | No | Verify image name/reference |
| `InvalidParameterValue.ImageRegistry` | Image registry value invalid | No | Verify registry type/credentials/config |
| `InvalidParameterValue.StorageMount` | Storage mount value invalid | No | Fix mount config per API spec |
| `InvalidParameterValue.MountOption` | Mount option value invalid | No | Fix mount option per API spec |
| `InvalidParameterValue.SecurityContext` | Security context value invalid | No | Fix security context per API spec |
| `InvalidParameterValue.SecurityGroupId` | Security group ID invalid | No | Verify security group; delegate VPC checks to `qcloud-vpc-ops` if needed |
| `InvalidParameterValue.SubnetId` | Subnet ID invalid | No | Verify subnet; delegate VPC checks to `qcloud-vpc-ops` if needed |
| `InvalidParameterValue.RoleArn` | RoleArn value invalid | No | Verify CAM role ARN; delegate to `qcloud-cam-ops` if needed |
| `MissingParameter.RoleArn` | RoleArn required but missing | No | Provide RoleArn when required by image/registry config |
| `MissingParameter.VPCParameters` | VPC parameters required but missing | No | Provide required VPC/subnet/security group parameters |
| `ResourceNotFound.Image` | Image not found | No | Verify image reference; check precache/image availability |
| `ResourceUnavailable.ImagePreheating` | Image preheating unavailable | Maybe | Wait and retry; check precache task/image state |
| `ResourceNotFound.StorageMount` | Storage mount not found | No | Verify storage mount configuration/resource |
| `ResourceNotFound.SecurityGroup` | Security group not found | No | Verify security group; delegate to `qcloud-vpc-ops` |
| `ResourceNotFound.Subnet` | Subnet not found | No | Verify subnet; delegate to `qcloud-vpc-ops` |
| `FailedOperation.StorageMount` | Storage mount operation failed | Maybe | Inspect mount config and error message; retry only after fixing cause |
| `FailedOperation.DependencyUnavailable` | Dependency service unavailable | Yes (3×) | Backoff and retry; escalate with RequestId if persistent |
| `InternalError.NetworkSetupFailed` | Network setup failed | Maybe | Verify VPC/subnet/security group; retry after dependency/network check |
| `InternalError.VPCServiceUnavailable` | VPC service unavailable | Yes (3×) | Backoff and retry; escalate with RequestId |

## Notes

- Always capture `RequestId` from error responses for escalation.
- Never expose credentials, raw `E2B_API_KEY`, or raw `CreateAPIKey` secret values in traces/logs.
- For codes not listed here, treat as AGS common error: inspect `Code/Message/RequestId`, map to HALT/retry by semantics, and verify against `tencentcloud.ags.v20250920.errorcodes` before adding.