# AGS Registry Execution Flows (TE-6)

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
| Region | `TENCENTCLOUD_REGION` or `--region` | Valid region (default ap-guangzhou) | Suggest valid region |

---

## Operation: ApproveRegistryRecord (SAFETY GATE)

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Registry exists | `DescribeRegistry` | Found | HALT; verify RegistryId |
| Record exists | `DescribeRegistryRecord` | Found | HALT; verify RecordId |
| Version known | `DescribeRegistryRecordVersionList` / Preview | Valid VersionId | HALT; resolve version |
| Preview evidence | `PreviewRegistryRecord` | ResolvedVersionId captured | HALT; preview before approve |
| User confirmation | Explicit confirmation with IDs+Comment | Confirmed | HALT |

**Safety gate (MUST, in order):**

1. **MUST** preview or identify the target version (`VersionId`/resolved version) before approval.
2. **MUST** obtain explicit confirmation with RegistryId, RecordId, VersionId, Comment.
3. **MUST NOT** approve without user-confirmed comment and target version.

### Execution — CLI (primary)

```bash
tccli ags ApproveRegistryRecord --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --RegistryId "{{user.registry_id}}" \
  --RecordId "{{user.record_id}}" \
  --VersionId "{{user.version_id}}" \
  --Comment "{{user.approval_comment}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § ApproveRegistryRecord.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key fields: `Version`, `RequestId`.
2. Re-query record/version state to confirm approval transition.
3. Confirm approved version state via `DescribeRegistryRecordVersionList` / `DescribeRegistryRecord`.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---------------|-------------|---------|--------------|
| `InvalidParameter*` / `MissingParameter*` | 0 | — | Fix params per API spec; do not blind retry |
| `ResourceNotFound.RegistryRecord` / `ResourceNotFound` | 0 | — | Verify IDs via Describe; HALT if absent |
| `UnauthorizedOperation` / `AuthFailure*` | 0 | — | HALT; check CAM/credentials; never expose secrets |
| `RequestLimitExceeded` | 3 | exponential 1s/2s/4s | Retry same request body |
| `InternalError` | 3 | exponential 2s/4s/8s | Retry; escalate with RequestId |

---

## Operation: CancelRegistryRecord

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Registry exists | `DescribeRegistry` | Found | HALT; verify RegistryId |
| Record exists | `DescribeRegistryRecord` | Found | HALT; verify RecordId |
| Version known | `DescribeRegistryRecordVersionList` / Preview | Valid VersionId | HALT; resolve version |
| Comment | User provides Comment | Non-empty | Ask user |

### Execution — CLI (primary)

```bash
tccli ags CancelRegistryRecord --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --RegistryId "{{user.registry_id}}" \
  --RecordId "{{user.record_id}}" \
  --VersionId "{{user.version_id}}" \
  --Comment "{{user.approval_comment}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § CancelRegistryRecord.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key fields: `Version`, `RequestId`.
2. Re-query record/version state to confirm approval transition.
3. Confirm version state changed; capture RequestId.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---------------|-------------|---------|--------------|
| `InvalidParameter*` / `MissingParameter*` | 0 | — | Fix params per API spec; do not blind retry |
| `ResourceNotFound.RegistryRecord` / `ResourceNotFound` | 0 | — | Verify IDs via Describe; HALT if absent |
| `UnauthorizedOperation` / `AuthFailure*` | 0 | — | HALT; check CAM/credentials; never expose secrets |
| `RequestLimitExceeded` | 3 | exponential 1s/2s/4s | Retry same request body |
| `InternalError` | 3 | exponential 2s/4s/8s | Retry; escalate with RequestId |

---

## Operation: CreateRegistry

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Name/ApprovalMode | User provides name; ApprovalMode valid if set | Valid | Ask user / fix |

### Execution — CLI (primary)

```bash
tccli ags CreateRegistry --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --Name "{{user.registry_name}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § CreateRegistry.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key fields: `RegistryId`, `Registry`, `RequestId`.
2. Re-query Describe API to confirm expected state/fields.
3. Capture `$.Response.RegistryId` and confirm with `DescribeRegistry`.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---------------|-------------|---------|--------------|
| `InvalidParameter*` / `MissingParameter*` | 0 | — | Fix params per API spec; do not blind retry |
| `ResourceNotFound.RegistryRecord` / `ResourceNotFound` | 0 | — | Verify IDs via Describe; HALT if absent |
| `UnauthorizedOperation` / `AuthFailure*` | 0 | — | HALT; check CAM/credentials; never expose secrets |
| `RequestLimitExceeded` | 3 | exponential 1s/2s/4s | Retry same request body |
| `InternalError` | 3 | exponential 2s/4s/8s | Retry; escalate with RequestId |

---

## Operation: CreateRegistryRecord

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Registry exists | `DescribeRegistry` | Found | HALT; verify RegistryId |
| Sensitive URL handling | Mask UploadURL/DownloadURL in trace | Planned | Security gate |
| Source params | Name, DescriptorType, and one valid source | Valid | Ask/fix |

### Execution — CLI (primary)

```bash
tccli ags CreateRegistryRecord --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --RegistryId "{{user.registry_id}}" \
  --Name "{{user.record_name}}" \
  --DescriptorType "{{user.descriptor_type}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § CreateRegistryRecord.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key fields: `RecordId`, `Record`, `Version`, `UploadURL`, `ExpireTime`, `ContentStatus`.
2. **Mask any presigned URL** (`<masked-presigned-url>`); record ExpireTime/SHA256/ResolvedVersionId/ContentStatus as applicable.
3. Re-query Describe API to confirm expected state/fields.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---------------|-------------|---------|--------------|
| `InvalidParameter*` / `MissingParameter*` | 0 | — | Fix params per API spec; do not blind retry |
| `ResourceNotFound.RegistryRecord` / `ResourceNotFound` | 0 | — | Verify IDs via Describe; HALT if absent |
| `UnauthorizedOperation` / `AuthFailure*` | 0 | — | HALT; check CAM/credentials; never expose secrets |
| `RequestLimitExceeded` | 3 | exponential 1s/2s/4s | Retry same request body |
| `InternalError` | 3 | exponential 2s/4s/8s | Retry; escalate with RequestId |

---

## Operation: DeleteRegistry (SAFETY GATE)

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Registry exists | `DescribeRegistry` | Found | HALT; verify RegistryId |
| User confirmation | Explicit confirmation with scope/IDs | Confirmed | HALT |

**Safety gate (MUST, in order):**

1. **MUST** obtain explicit confirmation with `{{user.registry_id}}` and registry name.
2. **MUST** check records/impact (list records or warn irreversible deletion).
3. **MUST NOT** proceed without clear user assent.

### Execution — CLI (primary)

```bash
tccli ags DeleteRegistry --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --RegistryId "{{user.registry_id}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DeleteRegistry.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key fields: `RequestId`.
2. Confirm target absent via Describe/List API.
3. Confirm registry absent via `DescribeRegistry` / `DescribeRegistryList`.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---------------|-------------|---------|--------------|
| `InvalidParameter*` / `MissingParameter*` | 0 | — | Fix params per API spec; do not blind retry |
| `ResourceNotFound.RegistryRecord` / `ResourceNotFound` | 0 | — | Verify IDs via Describe; HALT if absent |
| `UnauthorizedOperation` / `AuthFailure*` | 0 | — | HALT; check CAM/credentials; never expose secrets |
| `RequestLimitExceeded` | 3 | exponential 1s/2s/4s | Retry same request body |
| `InternalError` | 3 | exponential 2s/4s/8s | Retry; escalate with RequestId |

---

## Operation: DeleteRegistryRecord (SAFETY GATE)

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Registry exists | `DescribeRegistry` | Found | HALT; verify RegistryId |
| Record exists | `DescribeRegistryRecord` | Found | HALT; verify RecordId |
| User confirmation | Explicit confirmation with scope/IDs | Confirmed | HALT |
| Scope clarified | Whole record vs VersionId | User chose | Ask user |

**Safety gate (MUST, in order):**

1. **MUST** obtain explicit confirmation with RegistryId, RecordId, and optional VersionId.
2. **MUST** display whether deleting whole record or a specific version.
3. **MUST NOT** proceed without clear user assent.

### Execution — CLI (primary)

```bash
tccli ags DeleteRegistryRecord --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --RegistryId "{{user.registry_id}}" \
  --RecordId "{{user.record_id}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DeleteRegistryRecord.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key fields: `RequestId`.
2. Confirm target absent via Describe/List API.
3. Confirm record/version absent via Describe APIs.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---------------|-------------|---------|--------------|
| `InvalidParameter*` / `MissingParameter*` | 0 | — | Fix params per API spec; do not blind retry |
| `ResourceNotFound.RegistryRecord` / `ResourceNotFound` | 0 | — | Verify IDs via Describe; HALT if absent |
| `UnauthorizedOperation` / `AuthFailure*` | 0 | — | HALT; check CAM/credentials; never expose secrets |
| `RequestLimitExceeded` | 3 | exponential 1s/2s/4s | Retry same request body |
| `InternalError` | 3 | exponential 2s/4s/8s | Retry; escalate with RequestId |

---

## Operation: DescribeRegistry

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Registry exists | `DescribeRegistry` | Found | HALT; verify RegistryId |

### Execution — CLI (primary)

```bash
tccli ags DescribeRegistry --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --RegistryId "{{user.registry_id}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeRegistry.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key fields: `Registry`, `RequestId`.

### Present to User

Show RegistryId, Name, ApprovalMode, Description, Status/metadata as returned.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---------------|-------------|---------|--------------|
| `InvalidParameter*` / `MissingParameter*` | 0 | — | Fix params per API spec; do not blind retry |
| `ResourceNotFound.RegistryRecord` / `ResourceNotFound` | 0 | — | Verify IDs via Describe; HALT if absent |
| `UnauthorizedOperation` / `AuthFailure*` | 0 | — | HALT; check CAM/credentials; never expose secrets |
| `RequestLimitExceeded` | 3 | exponential 1s/2s/4s | Retry same request body |
| `InternalError` | 3 | exponential 2s/4s/8s | Retry; escalate with RequestId |

---

## Operation: DescribeRegistryAuditLogList

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Registry exists | `DescribeRegistry` | Found | HALT; verify RegistryId |

### Execution — CLI (primary)

```bash
tccli ags DescribeRegistryAuditLogList --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --RegistryId "{{user.registry_id}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeRegistryAuditLogList.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key fields: `AuditLogSet`, `TotalCount`, `RequestId`.

### Present to User

| Field | Path | Notes |
|-------|------|-------|
| AuditLogSet | `$.Response.AuditLogSet[]` | Audit events |
| TotalCount | `$.Response.TotalCount` | Pagination total |

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---------------|-------------|---------|--------------|
| `InvalidParameter*` / `MissingParameter*` | 0 | — | Fix params per API spec; do not blind retry |
| `ResourceNotFound.RegistryRecord` / `ResourceNotFound` | 0 | — | Verify IDs via Describe; HALT if absent |
| `UnauthorizedOperation` / `AuthFailure*` | 0 | — | HALT; check CAM/credentials; never expose secrets |
| `RequestLimitExceeded` | 3 | exponential 1s/2s/4s | Retry same request body |
| `InternalError` | 3 | exponential 2s/4s/8s | Retry; escalate with RequestId |

---

## Operation: DescribeRegistryList

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |

### Execution — CLI (primary)

```bash
tccli ags DescribeRegistryList --region ${TENCENTCLOUD_REGION:-ap-guangzhou}
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeRegistryList.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key fields: `RegistrySet`, `TotalCount`, `RequestId`.

### Present to User

| Field | Path | Notes |
|-------|------|-------|
| RegistryId | `$.Response.RegistrySet[].RegistryId` | Registry identifier |
| Name | `$.Response.RegistrySet[].Name` | Registry name |
| TotalCount | `$.Response.TotalCount` | Pagination total |

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---------------|-------------|---------|--------------|
| `InvalidParameter*` / `MissingParameter*` | 0 | — | Fix params per API spec; do not blind retry |
| `ResourceNotFound.RegistryRecord` / `ResourceNotFound` | 0 | — | Verify IDs via Describe; HALT if absent |
| `UnauthorizedOperation` / `AuthFailure*` | 0 | — | HALT; check CAM/credentials; never expose secrets |
| `RequestLimitExceeded` | 3 | exponential 1s/2s/4s | Retry same request body |
| `InternalError` | 3 | exponential 2s/4s/8s | Retry; escalate with RequestId |

---

## Operation: DescribeRegistryRecord

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Registry exists | `DescribeRegistry` | Found | HALT; verify RegistryId |
| Record exists | `DescribeRegistryRecord` | Found | HALT; verify RecordId |

### Execution — CLI (primary)

```bash
tccli ags DescribeRegistryRecord --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --RegistryId "{{user.registry_id}}" \
  --RecordId "{{user.record_id}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeRegistryRecord.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key fields: `Record`, `Version`, `ResolvedBy`, `ResolvedLabel`, `RequestId`.

### Present to User

Show Record, Version, ResolvedBy/ResolvedLabel when returned.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---------------|-------------|---------|--------------|
| `InvalidParameter*` / `MissingParameter*` | 0 | — | Fix params per API spec; do not blind retry |
| `ResourceNotFound.RegistryRecord` / `ResourceNotFound` | 0 | — | Verify IDs via Describe; HALT if absent |
| `UnauthorizedOperation` / `AuthFailure*` | 0 | — | HALT; check CAM/credentials; never expose secrets |
| `RequestLimitExceeded` | 3 | exponential 1s/2s/4s | Retry same request body |
| `InternalError` | 3 | exponential 2s/4s/8s | Retry; escalate with RequestId |

---

## Operation: DescribeRegistryRecordList

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Registry exists | `DescribeRegistry` | Found | HALT; verify RegistryId |

### Execution — CLI (primary)

```bash
tccli ags DescribeRegistryRecordList --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --RegistryId "{{user.registry_id}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeRegistryRecordList.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key fields: `RecordSet`, `TotalCount`, `RequestId`.

### Present to User

| Field | Path | Notes |
|-------|------|-------|
| RecordId | `$.Response.RecordSet[].RecordId` | Record identifier |
| TotalCount | `$.Response.TotalCount` | Pagination total |

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---------------|-------------|---------|--------------|
| `InvalidParameter*` / `MissingParameter*` | 0 | — | Fix params per API spec; do not blind retry |
| `ResourceNotFound.RegistryRecord` / `ResourceNotFound` | 0 | — | Verify IDs via Describe; HALT if absent |
| `UnauthorizedOperation` / `AuthFailure*` | 0 | — | HALT; check CAM/credentials; never expose secrets |
| `RequestLimitExceeded` | 3 | exponential 1s/2s/4s | Retry same request body |
| `InternalError` | 3 | exponential 2s/4s/8s | Retry; escalate with RequestId |

---

## Operation: DescribeRegistryRecordVersionList

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Registry exists | `DescribeRegistry` | Found | HALT; verify RegistryId |

### Execution — CLI (primary)

```bash
tccli ags DescribeRegistryRecordVersionList --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --RegistryId "{{user.registry_id}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § DescribeRegistryRecordVersionList.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key fields: `VersionSet`, `TotalCount`, `RequestId`.

### Present to User

| Field | Path | Notes |
|-------|------|-------|
| VersionId | `$.Response.VersionSet[].VersionId` | Version identifier |
| TotalCount | `$.Response.TotalCount` | Pagination total |

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---------------|-------------|---------|--------------|
| `InvalidParameter*` / `MissingParameter*` | 0 | — | Fix params per API spec; do not blind retry |
| `ResourceNotFound.RegistryRecord` / `ResourceNotFound` | 0 | — | Verify IDs via Describe; HALT if absent |
| `UnauthorizedOperation` / `AuthFailure*` | 0 | — | HALT; check CAM/credentials; never expose secrets |
| `RequestLimitExceeded` | 3 | exponential 1s/2s/4s | Retry same request body |
| `InternalError` | 3 | exponential 2s/4s/8s | Retry; escalate with RequestId |

---

## Operation: GetSkillPackageDownloadURL

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Registry exists | `DescribeRegistry` | Found | HALT; verify RegistryId |
| Record exists | `DescribeRegistryRecord` | Found | HALT; verify RecordId |
| Sensitive URL handling | Mask UploadURL/DownloadURL in trace | Planned | Security gate |
| Record/version resolvable | RegistryId/RecordId and optional VersionId/Label | Valid | Ask/fix |

### Execution — CLI (primary)

```bash
tccli ags GetSkillPackageDownloadURL --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --RegistryId "{{user.registry_id}}" \
  --RecordId "{{user.record_id}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § GetSkillPackageDownloadURL.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key fields: `DownloadURL`, `ExpireTime`, `SHA256`, `ResolvedVersionId`, `RequestId`.
2. **Mask any presigned URL** (`<masked-presigned-url>`); record ExpireTime/SHA256/ResolvedVersionId/ContentStatus as applicable.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---------------|-------------|---------|--------------|
| `InvalidParameter*` / `MissingParameter*` | 0 | — | Fix params per API spec; do not blind retry |
| `ResourceNotFound.RegistryRecord` / `ResourceNotFound` | 0 | — | Verify IDs via Describe; HALT if absent |
| `UnauthorizedOperation` / `AuthFailure*` | 0 | — | HALT; check CAM/credentials; never expose secrets |
| `RequestLimitExceeded` | 3 | exponential 1s/2s/4s | Retry same request body |
| `InternalError` | 3 | exponential 2s/4s/8s | Retry; escalate with RequestId |
| URL expired | 0 | — | Re-request URL; never reuse expired URL |

---

## Operation: GetSkillPackageUploadURL

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Registry exists | `DescribeRegistry` | Found | HALT; verify RegistryId |
| Record exists | `DescribeRegistryRecord` | Found | HALT; verify RecordId |
| Version known | `DescribeRegistryRecordVersionList` / Preview | Valid VersionId | HALT; resolve version |
| Sensitive URL handling | Mask UploadURL/DownloadURL in trace | Planned | Security gate |

### Execution — CLI (primary)

```bash
tccli ags GetSkillPackageUploadURL --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --RegistryId "{{user.registry_id}}" \
  --RecordId "{{user.record_id}}" \
  --VersionId "{{user.version_id}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § GetSkillPackageUploadURL.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key fields: `Version`, `UploadURL`, `ContentStatus`, `ExpireTime`, `RequestId`.
2. **Mask any presigned URL** (`<masked-presigned-url>`); record ExpireTime/SHA256/ResolvedVersionId/ContentStatus as applicable.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---------------|-------------|---------|--------------|
| `InvalidParameter*` / `MissingParameter*` | 0 | — | Fix params per API spec; do not blind retry |
| `ResourceNotFound.RegistryRecord` / `ResourceNotFound` | 0 | — | Verify IDs via Describe; HALT if absent |
| `UnauthorizedOperation` / `AuthFailure*` | 0 | — | HALT; check CAM/credentials; never expose secrets |
| `RequestLimitExceeded` | 3 | exponential 1s/2s/4s | Retry same request body |
| `InternalError` | 3 | exponential 2s/4s/8s | Retry; escalate with RequestId |
| URL expired | 0 | — | Re-request URL; never reuse expired URL |

---

## Operation: PreviewRegistryRecord

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Registry exists | `DescribeRegistry` | Found | HALT; verify RegistryId |
| Record exists | `DescribeRegistryRecord` | Found | HALT; verify RecordId |
| Record/version resolvable | RegistryId/RecordId and optional VersionId/Label | Valid | Ask/fix |

### Execution — CLI (primary)

```bash
tccli ags PreviewRegistryRecord --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --RegistryId "{{user.registry_id}}" \
  --RecordId "{{user.record_id}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § PreviewRegistryRecord.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key fields: `PreviewResult`, `ResolvedVersionId`, `RequestId`.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---------------|-------------|---------|--------------|
| `InvalidParameter*` / `MissingParameter*` | 0 | — | Fix params per API spec; do not blind retry |
| `ResourceNotFound.RegistryRecord` / `ResourceNotFound` | 0 | — | Verify IDs via Describe; HALT if absent |
| `UnauthorizedOperation` / `AuthFailure*` | 0 | — | HALT; check CAM/credentials; never expose secrets |
| `RequestLimitExceeded` | 3 | exponential 1s/2s/4s | Retry same request body |
| `InternalError` | 3 | exponential 2s/4s/8s | Retry; escalate with RequestId |

---

## Operation: RejectRegistryRecord

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Registry exists | `DescribeRegistry` | Found | HALT; verify RegistryId |
| Record exists | `DescribeRegistryRecord` | Found | HALT; verify RecordId |
| Version known | `DescribeRegistryRecordVersionList` / Preview | Valid VersionId | HALT; resolve version |
| Comment | User provides Comment | Non-empty | Ask user |

### Execution — CLI (primary)

```bash
tccli ags RejectRegistryRecord --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --RegistryId "{{user.registry_id}}" \
  --RecordId "{{user.record_id}}" \
  --VersionId "{{user.version_id}}" \
  --Comment "{{user.approval_comment}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § RejectRegistryRecord.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key fields: `Version`, `RequestId`.
2. Re-query record/version state to confirm approval transition.
3. Confirm version state changed; capture RequestId.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---------------|-------------|---------|--------------|
| `InvalidParameter*` / `MissingParameter*` | 0 | — | Fix params per API spec; do not blind retry |
| `ResourceNotFound.RegistryRecord` / `ResourceNotFound` | 0 | — | Verify IDs via Describe; HALT if absent |
| `UnauthorizedOperation` / `AuthFailure*` | 0 | — | HALT; check CAM/credentials; never expose secrets |
| `RequestLimitExceeded` | 3 | exponential 1s/2s/4s | Retry same request body |
| `InternalError` | 3 | exponential 2s/4s/8s | Retry; escalate with RequestId |

---

## Operation: SyncRegistryRecord

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Registry exists | `DescribeRegistry` | Found | HALT; verify RegistryId |
| Record exists | `DescribeRegistryRecord` | Found | HALT; verify RecordId |
| Sync source | Record source configured for sync | Valid | HALT; explain limitation |

### Execution — CLI (primary)

```bash
tccli ags SyncRegistryRecord --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --RegistryId "{{user.registry_id}}" \
  --RecordId "{{user.record_id}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § SyncRegistryRecord.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key fields: `SyncStatus`, `ResolvedVersionId`, `CreatedVersion`, `Record`, `LastSyncTime`, `ErrorCode`.
2. Inspect `SyncStatus`; if `FAILED`, surface `ErrorCode`/`ErrorMessage` and RequestId; do not report success.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---------------|-------------|---------|--------------|
| `InvalidParameter*` / `MissingParameter*` | 0 | — | Fix params per API spec; do not blind retry |
| `ResourceNotFound.RegistryRecord` / `ResourceNotFound` | 0 | — | Verify IDs via Describe; HALT if absent |
| `UnauthorizedOperation` / `AuthFailure*` | 0 | — | HALT; check CAM/credentials; never expose secrets |
| `RequestLimitExceeded` | 3 | exponential 1s/2s/4s | Retry same request body |
| `InternalError` | 3 | exponential 2s/4s/8s | Retry; escalate with RequestId |
| `SyncStatus=FAILED` (business) | 0 | — | Surface ErrorCode/ErrorMessage; fix source; retry only after fix |

---

## Operation: UpdateRegistry

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Registry exists | `DescribeRegistry` | Found | HALT; verify RegistryId |
| Description | User provides new Description | Non-empty string | Ask user |

### Execution — CLI (primary)

```bash
tccli ags UpdateRegistry --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --RegistryId "{{user.registry_id}}" \
  --Description "updated description"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § UpdateRegistry.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key fields: `Registry`, `RequestId`.
2. Re-query Describe API to confirm expected state/fields.
3. Re-query `DescribeRegistry` and confirm Description changed.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---------------|-------------|---------|--------------|
| `InvalidParameter*` / `MissingParameter*` | 0 | — | Fix params per API spec; do not blind retry |
| `ResourceNotFound.RegistryRecord` / `ResourceNotFound` | 0 | — | Verify IDs via Describe; HALT if absent |
| `UnauthorizedOperation` / `AuthFailure*` | 0 | — | HALT; check CAM/credentials; never expose secrets |
| `RequestLimitExceeded` | 3 | exponential 1s/2s/4s | Retry same request body |
| `InternalError` | 3 | exponential 2s/4s/8s | Retry; escalate with RequestId |

---

## Operation: UpdateRegistryRecord

### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| tccli/SDK ready | `tccli ags help` or Python SDK import | Available | Auto-upgrade tccli (confirm) or SDK fallback |
| Credentials | env vars set | Non-empty | HALT |
| Registry exists | `DescribeRegistry` | Found | HALT; verify RegistryId |
| Record exists | `DescribeRegistryRecord` | Found | HALT; verify RecordId |
| Sensitive URL handling | Mask UploadURL/DownloadURL in trace | Planned | Security gate |
| Change intent | User confirms fields/source/label mutations | Confirmed | Ask user |

### Execution — CLI (primary)

```bash
tccli ags UpdateRegistryRecord --region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --RegistryId "{{user.registry_id}}" \
  --RecordId "{{user.record_id}}"
```

### Execution — SDK (fallback)

See [sdk-code-examples.md](sdk-code-examples.md) § UpdateRegistryRecord.

### Post-execution Validation

1. Capture `$.Response.RequestId` and key fields: `Record`, `Version`, `UploadURL`, `ExpireTime`, `ContentStatus`, `RequestId`.
2. **Mask any presigned URL** (`<masked-presigned-url>`); record ExpireTime/SHA256/ResolvedVersionId/ContentStatus as applicable.
3. Re-query Describe API to confirm expected state/fields.

### Failure Recovery

| Error pattern | Max retries | Backoff | Agent Action |
|---------------|-------------|---------|--------------|
| `InvalidParameter*` / `MissingParameter*` | 0 | — | Fix params per API spec; do not blind retry |
| `ResourceNotFound.RegistryRecord` / `ResourceNotFound` | 0 | — | Verify IDs via Describe; HALT if absent |
| `UnauthorizedOperation` / `AuthFailure*` | 0 | — | HALT; check CAM/credentials; never expose secrets |
| `RequestLimitExceeded` | 3 | exponential 1s/2s/4s | Retry same request body |
| `InternalError` | 3 | exponential 2s/4s/8s | Retry; escalate with RequestId |
