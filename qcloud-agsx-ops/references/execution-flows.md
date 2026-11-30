# AGSX Execution Flows (TE-6)

This file contains detailed per-operation execution flows.

---

## Execution Flows (Agent-Readable)

Every operation: **Pre-flight → Execute (CLI primary, SDK fallback) → Validate → Recover**. Do not skip phases.

`cli_applicability: dual-path`: document both CLI and SDK. CLI is primary; use SDK when CLI unavailable/incompatible. If `tccli ags` is unsupported, run version check and offer auto-upgrade with explicit user confirmation before `python3 -m pip install --upgrade tccli`; fall back to SDK on failure.

---

## tccli Compatibility Pre-flight (All CLI Operations)

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| tccli installed | `tccli --version` | Version printed | Offer install/upgrade; fallback SDK |
| AGS support | `tccli ags help` | Shows ags actions (v2025-09-20) | Report evidence; ask confirmation; `python3 -m pip install --upgrade tccli`; re-verify; fallback SDK |
| Credentials | `test -n "$TENCENTCLOUD_SECRET_ID" && test -n "$TENCENTCLOUD_SECRET_KEY"` | Non-empty | HALT; configure env |
| Region | `TENCENTCLOUD_REGION` or `--Region` | Valid region (default ap-guangzhou) | Suggest valid region |

---

## Operation: CreateSandboxTool

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Python SDK | `pip show tencentcloud-sdk-python` | Version ≥ 3.0.1300 | `pip install tencentcloud-sdk-python` |
| Credentials | `test -n "$TENCENTCLOUD_SECRET_ID"` | Non-empty | HALT; user configures env |
| Region | `TENCENTCLOUD_REGION` set or use default | `ap-guangzhou` supported | Suggest valid region |
| Quota | Call DescribeSandboxToolList | Tool count < quota | HALT; user raises quota |

### Execution — CLI (primary)

```bash
tccli ags CreateSandboxTool --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --ToolName "{{user.tool_name}}" --ToolType code-interpreter \
  --NetworkConfiguration '{"InternetAccess":true}' --DefaultTimeout "1h" \
  --Description "Created by AGSX skill"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § CreateSandboxTool.

### Post-execution Validation

1. Capture `$.Response.ToolId`.
2. Poll DescribeSandboxToolList until status = `ACTIVE` (interval 5s, max 120s).
3. Report ToolId, ToolName, Status.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---------------|-------------|---------|--------------|
| `InvalidParameter` | 0 | — | Fix args per API spec |
| `ResourceAlreadyExists` | 0 | — | Ask reuse vs new name |
| `LimitExceeded` | 0 | — | HALT; request quota increase |
| `RequestLimitExceeded` | 3 | exponential | Retry with backoff |

---

## Operation: DescribeSandboxToolList

### Execution — CLI (primary)

```bash
tccli ags DescribeSandboxToolList --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} --Limit 20 --Offset 0
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeSandboxToolList.

### Present to User

| Field | Path | Notes |
|-------|------|-------|
| ToolId | `$.Response.SandboxToolSet[].ToolId` | stool-xxx |
| ToolName | `$.Response.SandboxToolSet[].ToolName` | Display name |
| Status | `$.Response.SandboxToolSet[].Status` | CREATING/ACTIVE/DELETING/FAILED |
| ToolType | `$.Response.SandboxToolSet[].ToolType` | browser/code-interpreter/mobile/osworld/custom/swebench/aio/android-world/waa |
| TotalCount | `$.Response.TotalCount` | Total matches (when returned) |

---

## Operation: UpdateSandboxTool

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Tool exists | DescribeSandboxToolList by ToolId | Status ACTIVE | HALT |
| Config diff | Compare before/after | User confirmed if timeout/capacity down | HALT until confirmed |

### Execution — CLI (primary)

```bash
tccli ags UpdateSandboxTool --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --ToolId "{{user.tool_id}}" --Description "Updated description"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § UpdateSandboxTool.

### Post-execution Validation

1. Poll DescribeSandboxToolList until changes reflected (5s, 60s).
2. Report updated fields.

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `ResourceNotFound` | 0 | HALT; verify ToolId |
| `FailedOperation.RequestInProgress` | 3 (30s) | Wait for stable state |
| `RequestLimitExceeded` | 3 | Exponential backoff |

---

## Operation: DeleteSandboxTool (SAFETY GATE)

### Pre-flight (Safety Gate)

1. **MUST** obtain explicit confirmation: irreversible delete of `{{user.tool_id}}` (show name).
2. **MUST** check active instances: `DescribeSandboxInstanceList --ToolId {{user.tool_id}}`.
3. **MUST NOT** proceed without clear user assent.

### Execution — CLI (primary)

```bash
tccli ags DeleteSandboxTool --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} --ToolId "{{user.tool_id}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DeleteSandboxTool.

### Post-execution Validation

Poll DescribeSandboxToolList until absent/ResourceNotFound (5s, 60s).

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `ResourceNotFound` | 0 | Already deleted |
| `FailedOperation.RequestInProgress` | 3 (30s) | Stop instances first |

---

## Operation: StartSandboxInstance

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Tool exists | DescribeSandboxToolList | ACTIVE | HALT; create tool first |
| API key / runtime auth | E2B_API_KEY or token flow | Set if needed | CreateAPIKey/Acquire token |

### Execution — CLI (primary)

```bash
tccli ags StartSandboxInstance --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --ToolId "{{user.tool_id}}" --ToolName "{{user.tool_name}}" --Timeout "1h"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § StartSandboxInstance.

### Post-execution Validation

1. Poll DescribeSandboxInstanceList until instance status is `RUNNING` (2s, 60s).
2. Capture `Instance.InstanceId` from the StartSandboxInstance response (`$.Response.Instance.InstanceId`) if needed.

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `ResourceNotFound` | 0 | HALT; verify ToolId |
| `ResourceUnavailable` | 0 | HALT; quota/capacity |
| `RequestLimitExceeded` | 3 | Exponential backoff |

---

## Operation: DescribeSandboxInstanceList

### Execution — CLI (primary)

```bash
tccli ags DescribeSandboxInstanceList --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} --Limit 20 --Offset 0
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeSandboxInstanceList.

### Present to User

| Field | Path | Notes |
|-------|------|-------|
| InstanceId | `$.Response.InstanceSet[].InstanceId` | si-xxx |
| Status | `$.Response.InstanceSet[].Status` | STARTING/RUNNING/STOPPING/STOPPED/STOP_FAILED/FAILED/RESIZING |
| CreateTime | `$.Response.InstanceSet[].CreateTime` | ISO 8601 |
| ExpiresAt | `$.Response.InstanceSet[].ExpiresAt` | Expiration time |

---

## Operation: StopSandboxInstance (SAFETY GATE)

### Pre-flight (Safety Gate)

1. **MUST** obtain explicit confirmation: stop `{{user.instance_id}}`.
2. Display remaining TTL and active connections if available.
3. **MUST NOT** proceed without clear user assent.

### Execution — CLI (primary)

```bash
tccli ags StopSandboxInstance --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} --InstanceId "{{user.instance_id}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § StopSandboxInstance.

### Post-execution Validation

Poll DescribeSandboxInstanceList until STOPPED/absent (5s, 60s).

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `ResourceNotFound` | 0 | HALT; not found |
| `FailedOperation.RequestInProgress` | 3 (30s) | Wait for transition |

---

## Operation: UpdateSandboxInstance

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Instance exists | DescribeSandboxInstanceList | Found | HALT; verify InstanceId |
| Change impact | Show before/after | User confirms sensitive changes | HALT |

### Execution — CLI (primary)

```bash
tccli ags UpdateSandboxInstance --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --InstanceId "{{user.instance_id}}" --Timeout "1h"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § UpdateSandboxInstance.

### Post-execution Validation

Re-query DescribeSandboxInstanceList and confirm requested fields changed.

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `InvalidParameter` | 0 | Fix parameter |
| `ResourceNotFound` | 0 | HALT; verify InstanceId |
| `FailedOperation.RequestInProgress` | 3 (30s) | Retry after stable state |

---

## Operation: PauseSandboxInstance

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Instance exists | DescribeSandboxInstanceList | RUNNING | HALT; verify state |

### Execution — CLI (primary)

```bash
tccli ags PauseSandboxInstance --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} --InstanceId "{{user.instance_id}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § PauseSandboxInstance.

### Post-execution Validation

Poll `PauseSandboxInstance` responses until `$.Response.InstanceStatus` is `PAUSED` (interval 5s, max 60s); on `PAUSE_FAILED` treat as failure.

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `ResourceNotFound` | 0 | HALT |
| `FailedOperation.RequestInProgress` | 3 (30s) | Wait and retry |

---

## Operation: ResumeSandboxInstance

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Instance exists | DescribeSandboxInstanceList | Found | HALT; verify state (resume is valid only when instance is paused per PauseSandboxInstance flow) |

### Execution — CLI (primary)

```bash
tccli ags ResumeSandboxInstance --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} --InstanceId "{{user.instance_id}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § ResumeSandboxInstance.

### Post-execution Validation

Poll DescribeSandboxInstanceList until status = `RUNNING` (5s, 60s).

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `ResourceNotFound` | 0 | HALT |
| `FailedOperation.RequestInProgress` | 3 (30s) | Wait and retry |

---

## Operation: AcquireSandboxInstanceToken

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Instance exists | DescribeSandboxInstanceList | RUNNING | HALT; start/resume instance |

### Execution — CLI (primary)

```bash
tccli ags AcquireSandboxInstanceToken --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --InstanceId "{{user.instance_id}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § AcquireSandboxInstanceToken.

### Post-execution Validation

1. Confirm response contains token/credential fields as per API spec.
2. **Mask token in logs/output**; never persist raw token.

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `ResourceNotFound` | 0 | HALT; verify instance |
| `UnauthorizedOperation` | 0 | HALT; check CAM |
| `RequestLimitExceeded` | 3 | Exponential backoff |

---

## Operation: CreateAPIKey

### Execution — CLI (primary)

```bash
tccli ags CreateAPIKey --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} --Name "prod-key-01"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § CreateAPIKey.

> **Security:** The API key value is returned ONLY on creation. Store immediately. Mask in all subsequent logs.

### Post-execution Validation

1. Capture key once (shown only once).
2. Verify key appears in DescribeAPIKeyList.
3. Mask as `ak-****<last4>` in trace.

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `InvalidParameter` | 0 | Fix name parameter |
| `LimitExceeded.APIKeyQuota` | 0 | HALT; delete unused keys |

---

## Operation: DescribeAPIKeyList

### Execution — CLI (primary)

```bash
tccli ags DescribeAPIKeyList --Region ${TENCENTCLOUD_REGION:-ap-guangzhou}
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeAPIKeyList.

### Present to User

| Field | Path | Notes |
|-------|------|-------|
| KeyId | `$.Response.APIKeySet[].KeyId` | Key identifier |
| Name | `$.Response.APIKeySet[].Name` | Display name |
| Status | `$.Response.APIKeySet[].Status` | Key status |
| MaskedKey | derived | Never show raw secret after creation |

---

## Operation: DeleteAPIKey (SAFETY GATE)

### Pre-flight (Safety Gate)

1. **MUST** warn: all sandbox instances using this key will lose connectivity.
2. **MUST** obtain explicit confirmation for `{{user.key_id}}`.
3. Suggest creating replacement key first if still in use.

### Execution — CLI (primary)

```bash
tccli ags DeleteAPIKey --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} --KeyId "{{user.key_id}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DeleteAPIKey.

### Post-execution Validation

Verify key no longer appears in DescribeAPIKeyList.

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `ResourceNotFound` | 0 | Already deleted |
| `FailedOperation.RequestInProgress` | 3 (30s) | Wait and retry |

---

## Operation: CreatePreCacheImageTask

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Image params | User provides Image/ImageRegistryType | Valid | HALT; ask for params |
| Region | Supported region | ap-guangzhou etc | Switch region |

### Execution — CLI (primary)

```bash
tccli ags CreatePreCacheImageTask --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --Image "{{user.precache_image}}" --ImageRegistryType personal
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § CreatePreCacheImageTask.

### Post-execution Validation

1. Query DescribePreCacheImageTask until COMPLETED/SUCCESS (per API status).
2. Record task/request ID.

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `InvalidParameter` | 0 | Check image name/registry type |
| `UnsupportedOperation` | 0 | Switch region or SDK fallback |

---

## Operation: DescribePreCacheImageTask

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Task identifiers | Image/ImageDigest/ImageRegistryType known | Provided | Ask user |

### Execution — CLI (primary)

```bash
tccli ags DescribePreCacheImageTask --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --Image "{{user.precache_image}}" --ImageDigest "{{user.image_digest}}" --ImageRegistryType personal
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribePreCacheImageTask.

### Present to User

| Field | Path | Notes |
|-------|------|-------|
| Status | `$.Response.Status` (per API) | Task status |
| RequestId | `$.Response.RequestId` | Trace ID |

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `ResourceNotFound` | 0 | Verify task/image identifiers |
| `InvalidParameter` | 0 | Fix params |

---

## Operation: DescribeSandboxInstances

### Execution — CLI (primary)

```bash
tccli ags DescribeSandboxInstances --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --InstanceIds '["{{user.instance_id}}"]'
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeSandboxInstances.

### Present to User

| Field | Path | Notes |
|-------|------|-------|
| InstanceId | `$.Response.InstanceSet[].InstanceId` | si-xxx |
| Status | `$.Response.InstanceSet[].Status` | STARTING/RUNNING/STOPPING/STOPPED/STOP_FAILED/FAILED/RESIZING |
| ToolId | `$.Response.InstanceSet[].ToolId` | Owning tool |

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `InvalidParameter` | 0 | Fix InstanceIds format (array of strings) |
| `ResourceNotFound` | 0 | Verify InstanceIds |
| `RequestLimitExceeded` | 3 | Exponential backoff |

---

## Operation: CreateSandboxSnapshot

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Instance exists | DescribeSandboxInstances/DescribeSandboxInstanceList | Instance found | HALT; verify InstanceId |
| Snapshot name | User provides SnapshotName (optional) | Valid or omitted | Ask user |
| Memory flag | Memory is Boolean if set | true/false | Fix parameter type |

### Execution — CLI (primary)

```bash
tccli ags CreateSandboxSnapshot --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --InstanceId "{{user.instance_id}}" --SnapshotName "{{user.snapshot_name}}" \
  --Memory false
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § CreateSandboxSnapshot.

### Post-execution Validation

1. Capture `$.Response.Snapshot.SnapshotId` (or snapshot identifier from response).
2. Verify via `DescribeSandboxSnapshotList --SnapshotIds '["<SnapshotId>"]'`.
3. Report SnapshotId, status, Memory flag.

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `InvalidParameter` | 0 | Fix params (InstanceId/SnapshotName/Memory/Tags/ClientToken) |
| `ResourceNotFound` | 0 | HALT; instance not found |
| `FailedOperation.RequestInProgress` | 3 (30s) | Wait for instance stable state |
| `RequestLimitExceeded` | 3 | Exponential backoff |

---

## Operation: DescribeSandboxSnapshotList

### Execution — CLI (primary)

```bash
tccli ags DescribeSandboxSnapshotList --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --Limit 20 --Offset 0
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeSandboxSnapshotList.

### Present to User

| Field | Path | Notes |
|-------|------|-------|
| SnapshotId | `$.Response.SnapshotSet[].SnapshotId` | Snapshot identifier |
| SnapshotName | `$.Response.SnapshotSet[].SnapshotName` | Display name |
| Status | `$.Response.SnapshotSet[].Status` | Snapshot status |
| TotalCount | `$.Response.TotalCount` | Total matches |
| NextToken | `$.Response.NextToken` | Token pagination (if returned) |

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `InvalidParameter` | 0 | Fix filter/pagination params |
| `RequestLimitExceeded` | 3 | Exponential backoff |

---

## Operation: DeleteSandboxSnapshot (SAFETY GATE)

### Pre-flight (Safety Gate)

1. **MUST** obtain explicit confirmation: irreversible delete of snapshot `{{user.snapshot_id}}`.
2. **MUST** show snapshot identity (SnapshotId, name/status if available via DescribeSandboxSnapshotList).
3. **MUST NOT** proceed without clear user assent.

### Execution — CLI (primary)

```bash
tccli ags DeleteSandboxSnapshot --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --SnapshotId "{{user.snapshot_id}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DeleteSandboxSnapshot.

### Post-execution Validation

Verify snapshot absent from DescribeSandboxSnapshotList (by SnapshotIds) or ResourceNotFound.

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `ResourceNotFound` | 0 | Already deleted |
| `FailedOperation.RequestInProgress` | 3 (30s) | Wait and retry |
| `UnauthorizedOperation` | 0 | HALT; check CAM |

---

## Operation: CreatePreCacheImageCleanupPolicy

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Name/IdleTTL | User provides Name and IdleTTL (required) | Non-empty | HALT; ask user |
| RegistryHost/RepoPattern | Optional filters | Valid if provided | Fix params |
| Enabled | Boolean if set | true/false | Fix type |

### Execution — CLI (primary)

```bash
tccli ags CreatePreCacheImageCleanupPolicy --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --Name "{{user.policy_name}}" --IdleTTL "{{user.idle_ttl}}" \
  --RegistryHost "{{user.registry_host}}" --RepoPattern "{{user.repo_pattern}}" --Enabled true
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § CreatePreCacheImageCleanupPolicy.

### Post-execution Validation

1. Capture `$.Response.CleanupPolicy.CleanupPolicyId` (or policy identifier).
2. Verify via DescribePreCacheImageCleanupPolicyList.

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `InvalidParameter` | 0 | Fix Name/IdleTTL/RegistryHost/RepoPattern/Enabled |
| `LimitExceeded.PreCacheImageCleanupPolicy` | 0 | HALT; request quota or clean up policies |
| `RequestLimitExceeded` | 3 | Exponential backoff |

---

## Operation: UpdatePreCacheImageCleanupPolicy

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Policy exists | DescribePreCacheImageCleanupPolicyList | Found | HALT; verify CleanupPolicyId |
| Change impact | Show before/after (IdleTTL/Enabled/filters) | User confirmed | HALT |

### Execution — CLI (primary)

```bash
tccli ags UpdatePreCacheImageCleanupPolicy --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --CleanupPolicyId "{{user.cleanup_policy_id}}" --IdleTTL "{{user.idle_ttl}}" --Enabled true
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § UpdatePreCacheImageCleanupPolicy.

### Post-execution Validation

Re-query DescribePreCacheImageCleanupPolicyList and confirm changed fields.

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `ResourceNotFound` | 0 | HALT; verify CleanupPolicyId |
| `InvalidParameter` | 0 | Fix params |
| `FailedOperation.RequestInProgress` | 3 (30s) | Retry after stable state |

---

## Operation: DeletePreCacheImageCleanupPolicy (SAFETY GATE)

### Pre-flight (Safety Gate)

1. **MUST** obtain explicit confirmation: irreversible delete of cleanup policy `{{user.cleanup_policy_id}}`.
2. **MUST** show policy identity and current Enabled/IdleTTL/filter settings.
3. Warn that deleting/disabling policy changes auto-cleanup behavior; confirm user intent.
4. **MUST NOT** proceed without clear user assent.

### Execution — CLI (primary)

```bash
tccli ags DeletePreCacheImageCleanupPolicy --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --CleanupPolicyId "{{user.cleanup_policy_id}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DeletePreCacheImageCleanupPolicy.

### Post-execution Validation

Verify policy absent from DescribePreCacheImageCleanupPolicyList.

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `ResourceNotFound` | 0 | Already deleted |
| `FailedOperation.RequestInProgress` | 3 (30s) | Wait and retry |

---

## Operation: DescribePreCacheImageCleanupPolicyList

### Execution — CLI (primary)

```bash
tccli ags DescribePreCacheImageCleanupPolicyList --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --Limit 20 --Offset 0
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribePreCacheImageCleanupPolicyList.

### Present to User

| Field | Path | Notes |
|-------|------|-------|
| CleanupPolicyId | `$.Response.CleanupPolicySet[].CleanupPolicyId` | Policy ID |
| Name | `$.Response.CleanupPolicySet[].Name` | Policy name |
| IdleTTL | `$.Response.CleanupPolicySet[].IdleTTL` | Idle TTL |
| Enabled | `$.Response.CleanupPolicySet[].Enabled` | Enabled flag |
| TotalCount | `$.Response.TotalCount` | Total matches |

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `InvalidParameter` | 0 | Fix CleanupPolicyIds/Filters/Offset/Limit |
| `RequestLimitExceeded` | 3 | Exponential backoff |

---

## Operation: DescribePreCacheImageList

### Execution — CLI (primary)

```bash
tccli ags DescribePreCacheImageList --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --MaxResults 20
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribePreCacheImageList.

### Present to User

| Field | Path | Notes |
|-------|------|-------|
| PreCacheImageList | `$.Response.PreCacheImageList[]` | Pre-cache image records |
| TotalCount | `$.Response.TotalCount` | Total count when returned |
| NextToken | `$.Response.NextToken` | Token pagination (not offset) |

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `InvalidParameter` | 0 | Fix Filters/MaxResults/NextToken/NeedTotalCount |
| `RequestLimitExceeded` | 3 | Exponential backoff |

---

## Operation: DeletePreCacheImage (SAFETY GATE)

### Pre-flight (Safety Gate)

1. **MUST** obtain explicit confirmation: irreversible delete of pre-cache image `{{user.pre_cache_image_id}}` / `{{user.precache_image}}`.
2. **MUST** show identifying fields (Image, ImageDigest, ImageRegistryType, PreCacheImageId as available).
3. The API marks all identifying fields optional individually, but at least one identifying field is required in practice; verify one is provided before calling.
4. **MUST NOT** proceed without clear user assent.

### Execution — CLI (primary)

```bash
tccli ags DeletePreCacheImage --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --PreCacheImageId "{{user.pre_cache_image_id}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DeletePreCacheImage.

### Post-execution Validation

Verify image absent from DescribePreCacheImageList (or query by identifier returns no match).

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `InvalidParameter` | 0 | Provide at least one identifying field (Image/ImageDigest/ImageRegistryType/PreCacheImageId) |
| `ResourceNotFound` | 0 | Already deleted |
| `FailedOperation.RequestInProgress` | 3 (30s) | Wait and retry |

---

## Operation: DescribeGPUResourceGroups

### Execution — CLI (primary)

```bash
tccli ags DescribeGPUResourceGroups --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --Limit 20 --Offset 0
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeGPUResourceGroups.

### Present to User

| Field | Path | Notes |
|-------|------|-------|
| ResourceGroupId | `$.Response.ResourceGroups[].ResourceGroupId` | Group ID |
| Name | `$.Response.ResourceGroups[].Name` | Group name |
| TotalCount | `$.Response.TotalCount` | Total matches |

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `InvalidParameter` | 0 | Fix Filters/Offset/Limit |
| `RequestLimitExceeded` | 3 | Exponential backoff |

---

## Operation: DescribeGPUResources

### Execution — CLI (primary)

```bash
tccli ags DescribeGPUResources --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --ResourceGroupId "{{user.gpu_resource_group_id}}" --Limit 20 --Offset 0
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeGPUResources.

### Present to User

| Field | Path | Notes |
|-------|------|-------|
| ResourceId | `$.Response.Resources[].ResourceId` | GPU resource ID |
| State | `$.Response.Resources[].State` | Resource state |
| AllocationState | `$.Response.Resources[].AllocationState` | Allocation state |
| TotalCount | `$.Response.TotalCount` | Total matches |

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `InvalidParameter` | 0 | Fix ResourceGroupId/ResourceIds/State/AllocationState/Offset/Limit |
| `RequestLimitExceeded` | 3 | Exponential backoff |

---

## Operation: DescribeGPUResourceSpecs

### Execution — CLI (primary)

```bash
tccli ags DescribeGPUResourceSpecs --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --Limit 20 --Offset 0
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeGPUResourceSpecs.

### Present to User

| Field | Path | Notes |
|-------|------|-------|
| Spec | `$.Response.GPUResourceSpecSet[]` | Purchasable specs and quota |
| TotalCount | `$.Response.TotalCount` | Total matches |

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `InvalidParameter` | 0 | Fix GPUType/CPU/Memory/GPUNum/Offset/Limit |
| `RequestLimitExceeded` | 3 | Exponential backoff |

---

## Operation: ModifyGPUResourceGroup

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Group exists | DescribeGPUResourceGroups | Found | HALT; verify ResourceGroupId |
| Name | User provides new Name (required) | Non-empty | HALT; ask user |

### Execution — CLI (primary)

```bash
tccli ags ModifyGPUResourceGroup --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --ResourceGroupId "{{user.gpu_resource_group_id}}" --Name "{{user.gpu_group_name}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § ModifyGPUResourceGroup.

### Post-execution Validation

Re-query DescribeGPUResourceGroups and confirm Name updated.

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `ResourceNotFound` | 0 | HALT; verify ResourceGroupId |
| `InvalidParameter` | 0 | Fix ResourceGroupId/Name |
| `FailedOperation.RequestInProgress` | 3 (30s) | Retry after stable state |

---

## Operation: DeleteGPUResourceGroup (SAFETY GATE)

### Pre-flight (Safety Gate)

1. **MUST** obtain explicit confirmation: irreversible delete of GPU resource group `{{user.gpu_resource_group_id}}`.
2. **MUST** verify the group is **empty** before delete (API doc: "删除空GPU资源组"). Check via `DescribeGPUResources --ResourceGroupId <id>` (or equivalent group state) and confirm no allocated/remaining resources.
3. If group is not empty, HALT and report the blocking resources; do not attempt delete.
4. **MUST NOT** proceed without clear user assent.

### Execution — CLI (primary)

```bash
tccli ags DeleteGPUResourceGroup --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --ResourceGroupId "{{user.gpu_resource_group_id}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DeleteGPUResourceGroup.

### Post-execution Validation

Verify group absent from DescribeGPUResourceGroups.

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `ResourceNotFound` | 0 | Already deleted |
| `FailedOperation` / `ResourceInUse` / `FailedOperation.RequestInProgress` | 0 | HALT; group not empty or in use; re-check resources and clean up first |
| `UnauthorizedOperation` | 0 | HALT; check CAM |

