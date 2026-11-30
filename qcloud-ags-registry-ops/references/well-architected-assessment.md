# Well-Architected Assessment Checklist

> **Mode split:** `[assessment-readonly]` — Describe*/Preview/Audit read only (Well-Architected worker).
> `[remediation-only]` — Create/Update/Delete/Approve/Reject/Cancel/Sync runbooks; **MUST NOT** execute when `{{user.mode}}=well-architected-readonly`.
> Worker JSON: **Worker Output Contract** at end of this file.

## Operational Excellence

- [ ] Registries and records defined with clear naming/ownership conventions
- [ ] Approval mode and versioning policy documented for production registries
- [ ] Audit logs reviewed regularly via DescribeRegistryAuditLogList
- [ ] Sync failures monitored and remediated with ErrorCode/ErrorMessage tracking
- [ ] Runbooks documented for record approval, rollback/reject, and cleanup

## Security

- [ ] CAM policies scoped to least-privilege `ags:*` registry actions
- [ ] Presigned UploadURL/DownloadURL masked in logs, traces, and tickets
- [ ] Approval requires PreviewRegistryRecord evidence and explicit comment
- [ ] SecretId/SecretKey sourced from environment or secret manager, never hardcoded
- [ ] Audit log access restricted and reviewed for sensitive operations

## Reliability

- [ ] PreviewRegistryRecord used before ApproveRegistryRecord
- [ ] SyncRegistryRecord failures handled by inspecting SyncStatus/ErrorCode/ErrorMessage
- [ ] Version resolution uses explicit VersionId or Label with ResolvedVersionId checks
- [ ] Pagination used for Describe*List APIs; TotalCount checked
- [ ] Delete operations confirm scope (registry vs record vs specific version)

## Performance Efficiency

- [ ] List APIs use filters, Offset/Limit, and targeted queries
- [ ] Audit log queries use ActionFilter/Actor/time range to reduce scan scope
- [ ] Download URL requests resolve only needed version/label
- [ ] Sync operations avoid unnecessary repeated triggers by checking latest status

## Cost Optimization

- [ ] Unused registries/records/versions cleaned up with confirmation
- [ ] Artifact package download/upload URLs requested only when needed
- [ ] Audit queries scoped by time range to avoid excessive reads
- [ ] Registry growth monitored (record/version counts) for lifecycle cleanup

## Scoring

For each pillar, score 0-3 (0=missing, 1=partial, 2=mostly, 3=fully). Total / 75 = maturity %.

| Pillar | Score |
|---|---|
| Operational Excellence | __/15 |
| Security | __/18 |
| Reliability | __/15 |
| Performance | __/12 |
| Cost | __/15 |
| **Total** | **__/75** |

---

## Worker Output Contract (Read-Only Assessment Mode)

> Invoked when `qcloud-well-architected-review` sets `{{user.mode}}=well-architected-readonly`.
> Return **`{{output.product_assessment}}`** — field names MUST match the canonical schema.

**Canonical schema:** [worker-output-schema.md](../../qcloud-well-architected-review/references/worker-output-schema.md)

| Constant | Value |
|----------|-------|
| `skill_id` | `qcloud-ags-registry-ops` |
| `product` | `agsregistry` |
| Finding `id` pattern | `agsregistry-{rel|sec|cost|eff}-NNN` (3-digit sequence per pillar) |

### Pillar → checklist map

| `pillars` key | Checklist source in this document |
|---------------|-------------------------------------|
| `reliability` | Reliability section |
| `security` | Security section |
| `cost` | Cost Optimization section |
| `efficiency` | Performance Efficiency section |

### Populate rules

1. Include only pillar keys requested by orchestrator `{{user.pillars}}` (`all` = four keys).
2. `score = round(passed / applicable × 100)`; use `status=not_assessed` when data missing (omit score or null).
3. Each failed/warn checklist item → one `findings[]` entry with all six finding fields (§2.1 in schema).
4. `recommendations[]`: top 1–5 actions with `priority`, `pillar`, `action`, `effort` (§2.2 in schema).
5. `partial=true` when any pillar is `not_assessed`; top-level `status=PARTIAL`.
6. `trace.commands`: every read API call; mask credentials and presigned URLs. `errors[]` on API failure (§3 in schema).
7. Local “Score Calculation” sections are for manual review only — **worker mode must emit this JSON**.

### Example {{output.product_assessment}}

```json
{
  "skill_id": "qcloud-ags-registry-ops",
  "product": "agsregistry",
  "region": "ap-guangzhou",
  "scope": "account-wide",
  "assessment_date": "2026-12-01T10:00:00+08:00",
  "status": "OK",
  "partial": false,
  "resource_count": 3,
  "pillars": {
    "reliability": {
      "score": 80,
      "status": "assessed",
      "findings": [
        {
          "id": "agsregistry-rel-001",
          "severity": "High",
          "confidence": "HIGH",
          "title": "Record approval without preview evidence",
          "evidence": "Approval workflow observed without PreviewRegistryRecord before ApproveRegistryRecord",
          "recommendation": "Require PreviewRegistryRecord and resolved VersionId confirmation before approval",
          "effort": "quick"
        }
      ]
    },
    "security": {
      "score": 90,
      "status": "assessed",
      "findings": [
        {
          "id": "agsregistry-sec-001",
          "severity": "Medium",
          "confidence": "MEDIUM",
          "title": "Presigned URL masking not enforced in logs",
          "evidence": "Download URL handling path lacks explicit masking control",
          "recommendation": "Mask UploadURL/DownloadURL in traces and store only ExpireTime/SHA256 metadata",
          "effort": "quick"
        }
      ]
    },
    "cost": {
      "score": 85,
      "status": "assessed",
      "findings": [
        {
          "id": "agsregistry-cost-001",
          "severity": "Low",
          "confidence": "MEDIUM",
          "title": "Stale record versions retained",
          "evidence": "Multiple old record versions without cleanup policy",
          "recommendation": "Review and delete obsolete versions with explicit confirmation",
          "effort": "medium"
        }
      ]
    },
    "efficiency": {
      "score": 88,
      "status": "assessed",
      "findings": [
        {
          "id": "agsregistry-eff-001",
          "severity": "Low",
          "confidence": "MEDIUM",
          "title": "Audit queries not time-bounded",
          "evidence": "DescribeRegistryAuditLogList called without StartTime/EndTime filters",
          "recommendation": "Add ActionFilter and time range filters for audit log queries",
          "effort": "quick"
        }
      ]
    }
  },
  "recommendations": [
    {
      "priority": "High",
      "pillar": "reliability",
      "action": "Require PreviewRegistryRecord before ApproveRegistryRecord",
      "effort": "quick"
    }
  ],
  "trace": {
    "commands": [
      "tccli ags DescribeRegistryList --Region ap-guangzhou --Limit 20 (SecretKey=<masked>)",
      "tccli ags DescribeRegistryAuditLogList --RegistryId reg-xxx --Limit 20 (SecretKey=<masked>)"
    ],
    "request_ids": [
      "req-11111111-2222-3333-4444-555555555555"
    ]
  },
  "errors": []
}
```
