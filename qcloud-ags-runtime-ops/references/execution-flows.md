# AGS Runtime Execution Flows

Every operation: **Pre-flight → Execute (CLI primary, SDK fallback) → Validate → Recover**. Do not skip phases.

`cli_applicability: dual-path`: CLI is primary; use SDK when CLI unavailable/incompatible. If `tccli ags` is unsupported, run version check and offer auto-upgrade with explicit user confirmation before `python3 -m pip install --upgrade tccli`; fall back to SDK on failure.

---

## tccli Compatibility Pre-flight (All CLI Operations)

| Check | Method | Expected | On Failure |
|---|---|---|---|
| tccli installed | `tccli --version` | Version printed | Offer install/upgrade; fallback SDK |
| AGS support | `tccli ags help` | Shows ags actions (v2025-09-20) | Report evidence; ask confirmation; `python3 -m pip install --upgrade tccli`; re-verify; fallback SDK |
| Credentials | `test -n "$TENCENTCLOUD_SECRET_ID" && test -n "$TENCENTCLOUD_SECRET_KEY"` | Non-empty | HALT; configure env |
| Region | `TENCENTCLOUD_REGION` or `--region` | Valid region (default ap-guangzhou) | Suggest valid region |

---

## Operation: AcquireDeploymentToken

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|---|---|---|---|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Deployment exists | `DescribeDeployment --DeploymentId` | Found | HALT |
| Secret handling | Mask token in output/logs | Masking plan ready | HALT; fix logging |

### Execution — CLI (primary)

```bash
tccli ags AcquireDeploymentToken --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --DeploymentId "{{user.deploymentId}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § AcquireDeploymentToken.

### Post-execution Validation

1. Capture `RequestId` and `ExpiresAt`; mask `Token` as `<masked>`.
2. Never persist raw token in trace/logs.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---|---:|---|---|
| `RequestLimitExceeded` | 3 | 2s/4s/8s | Exponential backoff |
| `InternalError` | 3 | 2s/4s/8s | Retry; escalate with RequestId |
| `InvalidParameter` | 0 | — | Fix params per help/api spec |
| `UnauthorizedOperation` | 0 | — | HALT; check CAM permissions |

---

## Operation: AppendEvent

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|---|---|---|---|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Params valid | Validate required params | Valid | HALT; fix params |

### Execution — CLI (primary)

```bash
tccli ags AppendEvent --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --SpaceId "{{user.spaceId}}" \
  --UserId "{{user.userId}}" \
  --SessionId "{{user.sessionId}}" \
  --Event '{...}'
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § AppendEvent.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key resource fields.
2. Run follow-up `Describe*` when state confirmation is useful.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---|---:|---|---|
| `RequestLimitExceeded` | 3 | 2s/4s/8s | Exponential backoff |
| `InternalError` | 3 | 2s/4s/8s | Retry; escalate with RequestId |
| `InvalidParameter.EventIdDuplicate` | 0 | — | Do not blind-retry same EventId |

---

## Operation: CreateDeployment

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|---|---|---|---|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Params valid | Validate required params | Valid | HALT; fix params |

### Execution — CLI (primary)

```bash
tccli ags CreateDeployment --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --DeploymentName "{{user.deploymentName}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § CreateDeployment.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key resource fields.
2. Run follow-up `Describe*` when state confirmation is useful.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---|---:|---|---|
| `RequestLimitExceeded` | 3 | 2s/4s/8s | Exponential backoff |
| `InternalError` | 3 | 2s/4s/8s | Retry; escalate with RequestId |
| `ResourceInUse.DeploymentName` | 0 | — | Reuse existing or choose new name |
| `LimitExceeded.Deployment` | 0 | — | HALT; review quota |

---

## Operation: CreateSession

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|---|---|---|---|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Params valid | Validate required params | Valid | HALT; fix params |

### Execution — CLI (primary)

```bash
tccli ags CreateSession --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --SpaceId "{{user.spaceId}}" \
  --UserId "{{user.userId}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § CreateSession.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key resource fields.
2. Run follow-up `Describe*` when state confirmation is useful.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---|---:|---|---|
| `RequestLimitExceeded` | 3 | 2s/4s/8s | Exponential backoff |
| `InternalError` | 3 | 2s/4s/8s | Retry; escalate with RequestId |
| `InvalidParameter.SessionIdDuplicate` | 0 | — | Use new SessionId or explicit reuse |

---

## Operation: CreateSessionSpace

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|---|---|---|---|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Params valid | Validate required params | Valid | HALT; fix params |

### Execution — CLI (primary)

```bash
tccli ags CreateSessionSpace --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --Name "{{user.name}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § CreateSessionSpace.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key resource fields.
2. Run follow-up `Describe*` when state confirmation is useful.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---|---:|---|---|
| `RequestLimitExceeded` | 3 | 2s/4s/8s | Exponential backoff |
| `InternalError` | 3 | 2s/4s/8s | Retry; escalate with RequestId |
| `InvalidParameter` | 0 | — | Fix params per help/api spec |
| `UnauthorizedOperation` | 0 | — | HALT; check CAM permissions |

---

## Operation: DeleteDeployment (SAFETY GATE)

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|---|---|---|---|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Deployment exists | `DescribeDeployment --DeploymentId` | Found | HALT; verify DeploymentId |
| User confirmation | Explicit confirmation with DeploymentId/name | Confirmed | HALT; do not delete |
| Impact review | Show scaling/lifecycle/running-instance impact | User aware | HALT until confirmed |

### Execution — CLI (primary)

```bash
tccli ags DeleteDeployment --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --DeploymentId "{{user.deploymentId}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DeleteDeployment.

### Post-execution Validation

1. Capture `$.Response.RequestId`.
2. Verify resource absent or expected not-found on follow-up Describe (where applicable).
3. Record confirmation and pre-check evidence in trace.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---|---:|---|---|
| `RequestLimitExceeded` | 3 | 2s/4s/8s | Exponential backoff |
| `InternalError` | 3 | 2s/4s/8s | Retry; escalate with RequestId |
| `ResourceNotFound.Deployment` | 0 | — | Treat as no-op if already deleted |
| `ResourceInUse.Deployment` | 0 | — | HALT; inspect deployment state |

---

## Operation: DeleteSession (SAFETY GATE)

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|---|---|---|---|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Session exists | `DescribeSession --SpaceId --UserId --SessionId` | Found | HALT; verify tuple |
| User confirmation | Explicit confirmation with session tuple | Confirmed | HALT |

### Execution — CLI (primary)

```bash
tccli ags DeleteSession --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --SpaceId "{{user.spaceId}}" \
  --UserId "{{user.userId}}" \
  --SessionId "{{user.sessionId}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DeleteSession.

### Post-execution Validation

1. Capture `$.Response.RequestId`.
2. Verify resource absent or expected not-found on follow-up Describe (where applicable).
3. Record confirmation and pre-check evidence in trace.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---|---:|---|---|
| `RequestLimitExceeded` | 3 | 2s/4s/8s | Exponential backoff |
| `InternalError` | 3 | 2s/4s/8s | Retry; escalate with RequestId |
| `ResourceNotFound.SessionNotExist` | 0 | — | Treat as no-op if already deleted |

---

## Operation: DeleteSessionSpace (SAFETY GATE)

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|---|---|---|---|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Space exists | `DescribeSessionSpace --SpaceId` | Found | HALT; verify SpaceId |
| Non-empty/protected check | Inspect sessions/state; anticipate protected default | Safe to delete | HALT; clean contents or choose other space |
| User confirmation | Explicit confirmation with SpaceId/name | Confirmed | HALT |

### Execution — CLI (primary)

```bash
tccli ags DeleteSessionSpace --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --SpaceId "{{user.spaceId}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DeleteSessionSpace.

### Post-execution Validation

1. Capture `$.Response.RequestId`.
2. Verify resource absent or expected not-found on follow-up Describe (where applicable).
3. Record confirmation and pre-check evidence in trace.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---|---:|---|---|
| `RequestLimitExceeded` | 3 | 2s/4s/8s | Exponential backoff |
| `InternalError` | 3 | 2s/4s/8s | Retry; escalate with RequestId |
| `ResourceInUse.SessionSpaceNotEmpty` | 0 | — | HALT; clean contents before delete |
| `InvalidParameter.DefaultSessionSpaceProtected` | 0 | — | HALT; default space cannot be deleted |
| `ResourceNotFound.SessionSpaceNotExist` | 0 | — | Treat as no-op if already deleted |

---

## Operation: DescribeDeployment

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|---|---|---|---|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Params valid | Validate required IDs/filters | Valid | HALT; fix params |

### Execution — CLI (primary)

```bash
tccli ags DescribeDeployment --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --DeploymentId "{{user.deploymentId}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeDeployment.

### Post-execution Validation

1. Capture `$.Response.RequestId`.
2. Present key fields from `$.Response.Deployment` (e.g. DeploymentId, DeploymentName, status and scaling fields as returned); no pagination.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---|---:|---|---|
| `RequestLimitExceeded` | 3 | 2s/4s/8s | Exponential backoff |
| `InternalError` | 3 | 2s/4s/8s | Retry; escalate with RequestId |
| `InvalidParameter` | 0 | — | Fix params per help/api spec |
| `UnauthorizedOperation` | 0 | — | HALT; check CAM permissions |

---

## Operation: DescribeDeploymentList

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|---|---|---|---|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Params valid | Validate required IDs/filters | Valid | HALT; fix params |

### Execution — CLI (primary)

```bash
tccli ags DescribeDeploymentList --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --Limit 20 --Offset 0
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeDeploymentList.

### Post-execution Validation

1. Capture `$.Response.RequestId`.
2. Present key fields; paginate if `TotalCount` exceeds page.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---|---:|---|---|
| `RequestLimitExceeded` | 3 | 2s/4s/8s | Exponential backoff |
| `InternalError` | 3 | 2s/4s/8s | Retry; escalate with RequestId |
| `InvalidParameter` | 0 | — | Fix params per help/api spec |
| `UnauthorizedOperation` | 0 | — | HALT; check CAM permissions |

---

## Operation: DescribeEventCenterEvents

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|---|---|---|---|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Params valid | Validate required IDs/filters | Valid | HALT; fix params |

### Execution — CLI (primary)

```bash
tccli ags DescribeEventCenterEvents --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --Limit 20 --Offset 0
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeEventCenterEvents.

### Post-execution Validation

1. Capture `$.Response.RequestId`.
2. Present key fields; paginate if `TotalCount` exceeds page.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---|---:|---|---|
| `RequestLimitExceeded` | 3 | 2s/4s/8s | Exponential backoff |
| `InternalError` | 3 | 2s/4s/8s | Retry; escalate with RequestId |
| `InvalidParameter` | 0 | — | Fix params per help/api spec |
| `UnauthorizedOperation` | 0 | — | HALT; check CAM permissions |

---

## Operation: DescribeEvents

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|---|---|---|---|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Params valid | Validate required IDs/filters | Valid | HALT; fix params |

### Execution — CLI (primary)

```bash
tccli ags DescribeEvents --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --SpaceId "{{user.spaceId}}" \
  --UserId "{{user.userId}}" \
  --SessionId "{{user.sessionId}}" \
  --Limit 20 --Offset 0
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeEvents.

### Post-execution Validation

1. Capture `$.Response.RequestId`.
2. Present key fields; paginate if `TotalCount` exceeds page.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---|---:|---|---|
| `RequestLimitExceeded` | 3 | 2s/4s/8s | Exponential backoff |
| `InternalError` | 3 | 2s/4s/8s | Retry; escalate with RequestId |
| `InvalidParameter` | 0 | — | Fix params per help/api spec |
| `UnauthorizedOperation` | 0 | — | HALT; check CAM permissions |

---

## Operation: DescribeQuotaOverview

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|---|---|---|---|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Params valid | Validate required IDs/filters | Valid | HALT; fix params |

### Execution — CLI (primary)

```bash
tccli ags DescribeQuotaOverview --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --Limit 20 --Offset 0
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeQuotaOverview.

### Post-execution Validation

1. Capture `$.Response.RequestId`.
2. Present key fields; paginate if `TotalCount` exceeds page.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---|---:|---|---|
| `RequestLimitExceeded` | 3 | 2s/4s/8s | Exponential backoff |
| `InternalError` | 3 | 2s/4s/8s | Retry; escalate with RequestId |
| `InvalidParameter` | 0 | — | Fix params per help/api spec |
| `UnauthorizedOperation` | 0 | — | HALT; check CAM permissions |

---

## Operation: DescribeSession

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|---|---|---|---|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Params valid | Validate required IDs/filters | Valid | HALT; fix params |

### Execution — CLI (primary)

```bash
tccli ags DescribeSession --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --SpaceId "{{user.spaceId}}" \
  --UserId "{{user.userId}}" \
  --SessionId "{{user.sessionId}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeSession.

### Post-execution Validation

1. Capture `$.Response.RequestId`.
2. Present key fields from `$.Response.Session` (e.g. SessionId, SpaceId, status and expiry fields as returned); no pagination.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---|---:|---|---|
| `RequestLimitExceeded` | 3 | 2s/4s/8s | Exponential backoff |
| `InternalError` | 3 | 2s/4s/8s | Retry; escalate with RequestId |
| `InvalidParameter` | 0 | — | Fix params per help/api spec |
| `UnauthorizedOperation` | 0 | — | HALT; check CAM permissions |

---

## Operation: DescribeSessionSpace

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|---|---|---|---|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Params valid | Validate required IDs/filters | Valid | HALT; fix params |

### Execution — CLI (primary)

```bash
tccli ags DescribeSessionSpace --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --SpaceId "{{user.spaceId}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeSessionSpace.

### Post-execution Validation

1. Capture `$.Response.RequestId`.
2. Present key fields from `$.Response.SessionSpace` (e.g. SpaceId, Name, protection and quota fields as returned); no pagination.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---|---:|---|---|
| `RequestLimitExceeded` | 3 | 2s/4s/8s | Exponential backoff |
| `InternalError` | 3 | 2s/4s/8s | Retry; escalate with RequestId |
| `InvalidParameter` | 0 | — | Fix params per help/api spec |
| `UnauthorizedOperation` | 0 | — | HALT; check CAM permissions |

---

## Operation: DescribeSessionSpaces

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|---|---|---|---|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Params valid | Validate required IDs/filters | Valid | HALT; fix params |

### Execution — CLI (primary)

```bash
tccli ags DescribeSessionSpaces --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --Limit 20 --Offset 0
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeSessionSpaces.

### Post-execution Validation

1. Capture `$.Response.RequestId`.
2. Present key fields; paginate if `TotalCount` exceeds page.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---|---:|---|---|
| `RequestLimitExceeded` | 3 | 2s/4s/8s | Exponential backoff |
| `InternalError` | 3 | 2s/4s/8s | Retry; escalate with RequestId |
| `InvalidParameter` | 0 | — | Fix params per help/api spec |
| `UnauthorizedOperation` | 0 | — | HALT; check CAM permissions |

---

## Operation: DescribeSessions

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|---|---|---|---|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Params valid | Validate required IDs/filters | Valid | HALT; fix params |

### Execution — CLI (primary)

```bash
tccli ags DescribeSessions --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --SpaceId "{{user.spaceId}}" \
  --Limit 20 --Offset 0
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeSessions.

### Post-execution Validation

1. Capture `$.Response.RequestId`.
2. Present key fields; paginate if `TotalCount` exceeds page.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---|---:|---|---|
| `RequestLimitExceeded` | 3 | 2s/4s/8s | Exponential backoff |
| `InternalError` | 3 | 2s/4s/8s | Retry; escalate with RequestId |
| `InvalidParameter` | 0 | — | Fix params per help/api spec |
| `UnauthorizedOperation` | 0 | — | HALT; check CAM permissions |

---

## Operation: ModifyDeployment

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|---|---|---|---|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Deployment exists | `DescribeDeployment --DeploymentId` | Found | HALT |
| Before/after diff | Compare ScalingConfiguration/LifecycleConfiguration/Tags | User confirmed | HALT until confirmed |

### Execution — CLI (primary)

```bash
tccli ags ModifyDeployment --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --DeploymentId "{{user.deploymentId}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § ModifyDeployment.

### Post-execution Validation

1. Capture `$.Response.RequestId` and `$.Response.Deployment`.
2. Re-run `DescribeDeployment` to confirm ScalingConfiguration/LifecycleConfiguration/Tags.
3. Record before/after diff in trace.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---|---:|---|---|
| `RequestLimitExceeded` | 3 | 2s/4s/8s | Exponential backoff |
| `InternalError` | 3 | 2s/4s/8s | Retry; escalate with RequestId |
| `InvalidParameter` | 0 | — | Fix params per help/api spec |
| `UnauthorizedOperation` | 0 | — | HALT; check CAM permissions |

---

## Operation: ModifySession

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|---|---|---|---|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Params valid | Validate required params | Valid | HALT; fix params |

### Execution — CLI (primary)

```bash
tccli ags ModifySession --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --SpaceId "{{user.spaceId}}" \
  --UserId "{{user.userId}}" \
  --SessionId "{{user.sessionId}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § ModifySession.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key resource fields.
2. Run follow-up `Describe*` when state confirmation is useful.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---|---:|---|---|
| `RequestLimitExceeded` | 3 | 2s/4s/8s | Exponential backoff |
| `InternalError` | 3 | 2s/4s/8s | Retry; escalate with RequestId |
| `InvalidParameter` | 0 | — | Fix params per help/api spec |
| `UnauthorizedOperation` | 0 | — | HALT; check CAM permissions |

---

## Operation: ModifySessionSpace

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|---|---|---|---|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Params valid | Validate required params | Valid | HALT; fix params |

### Execution — CLI (primary)

```bash
tccli ags ModifySessionSpace --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --SpaceId "{{user.spaceId}}" \
  --Name "{{user.name}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § ModifySessionSpace.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key resource fields.
2. Run follow-up `Describe*` when state confirmation is useful.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---|---:|---|---|
| `RequestLimitExceeded` | 3 | 2s/4s/8s | Exponential backoff |
| `InternalError` | 3 | 2s/4s/8s | Retry; escalate with RequestId |
| `InvalidParameter` | 0 | — | Fix params per help/api spec |
| `UnauthorizedOperation` | 0 | — | HALT; check CAM permissions |

---

