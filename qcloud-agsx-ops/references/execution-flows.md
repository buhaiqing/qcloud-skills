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
| Credentials | env vars set | Non-empty | HALT |
| Quota | DescribeSandboxToolList | Tool count < quota | HALT; request quota |

### Execution — CLI (primary)

```bash
tccli ags CreateSandboxTool --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --ToolName "{{user.tool_name}}" --ToolType CodeSandbox --DefaultTimeout 3600 \
  --Description "Created by AGSX skill"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § CreateSandboxTool.

### Post-execution Validation

1. Capture `$.Response.ToolId`.
2. Poll DescribeSandboxToolList until status = `AVAILABLE` (interval 5s, max 120s).
3. Report ToolId, ToolName, Status.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---------------|-------------|---------|--------------|
| `InvalidParameter` | 0 | — | Fix args per API spec |
| `ResourceAlreadyExists` | 0 | — | Ask reuse vs new name |
| `QuotaExceeded` | 0 | — | HALT; request quota increase |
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
| ToolId | `$.Response.ToolSet[].ToolId` | stool-xxx |
| ToolName | `$.Response.ToolSet[].ToolName` | Display name |
| Status | `$.Response.ToolSet[].Status` | AVAILABLE/BUILDING/FAILED |
| ToolType | `$.Response.ToolSet[].ToolType` | CodeSandbox/BrowserSandbox/CustomSandbox |

---

## Operation: UpdateSandboxTool

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Tool exists | DescribeSandboxToolList by ToolId | Status AVAILABLE | HALT |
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
| `OperationConflict` | 3 (30s) | Wait for stable state |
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
| `OperationConflict` | 3 (30s) | Stop instances first |

---

## Operation: StartSandboxInstance

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Tool exists | DescribeSandboxToolList | AVAILABLE | HALT; create tool first |
| API key / runtime auth | E2B_API_KEY or token flow | Set if needed | CreateAPIKey/Acquire token |

### Execution — CLI (primary)

```bash
tccli ags StartSandboxInstance --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --ToolId "{{user.tool_id}}" --ToolName "{{user.tool_name}}" --Timeout 3600
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § StartSandboxInstance.

### Post-execution Validation

1. Poll DescribeSandboxInstanceList until `RUNNING` (2s, 60s).
2. Capture InstanceId/Endpoint if returned.

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `ResourceNotFound` | 0 | HALT; verify ToolId |
| `ResourceInsufficient` | 0 | HALT; quota/capacity |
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
| Status | `$.Response.InstanceSet[].Status` | RUNNING/PENDING/STOPPED/PAUSED |
| CreatedAt | `$.Response.InstanceSet[].CreatedAt` | ISO 8601 |
| ExpireAt | `$.Response.InstanceSet[].ExpireAt` | 24h max |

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
| `OperationConflict` | 3 (30s) | Wait for transition |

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
  --InstanceId "{{user.instance_id}}" --Timeout 3600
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
| `OperationConflict` | 3 (30s) | Retry after stable state |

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

Poll DescribeSandboxInstanceList until status = `PAUSED` (5s, 60s).

### Failure Recovery

| Error pattern | Max retries | Agent Action |
|---------------|-------------|--------------|
| `ResourceNotFound` | 0 | HALT |
| `OperationConflict` | 3 (30s) | Wait and retry |

---

## Operation: ResumeSandboxInstance

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Instance exists | DescribeSandboxInstanceList | PAUSED | HALT; verify state |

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
| `OperationConflict` | 3 (30s) | Wait and retry |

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
| `QuotaExceeded` | 0 | HALT; delete unused keys |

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
| `OperationConflict` | 3 (30s) | Wait and retry |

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
  --Image "{{user.precache_image}}" --ImageRegistryType DockerHub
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
  --Image "{{user.precache_image}}" --ImageDigest "{{user.image_digest}}" --ImageRegistryType DockerHub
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
