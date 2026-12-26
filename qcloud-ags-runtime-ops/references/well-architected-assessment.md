# Well-Architected Assessment Checklist

> **Mode split:** `[assessment-readonly]` — Describe* / read-only APIs only (Well-Architected worker).
> `[remediation-only]` — Create/Modify/Delete/Append/Acquire runbooks; **MUST NOT** execute when `{{user.mode}}=well-architected-readonly`.
> Worker JSON: **Worker Output Contract** at end of this file.

## Operational Excellence

- [ ] Deployment scaling/lifecycle configurations documented as code or repeatable scripts
- [ ] SessionSpace naming/ownership conventions documented
- [ ] Deployment tokens acquired only when needed and never persisted in logs
- [ ] Event append flows use unique EventId strategy and handle duplicates explicitly
- [ ] Runbooks documented for: deployment delete, session-space cleanup, quota exhaustion

## Security

- [ ] CAM policies scoped to required `ags:*` actions (least privilege)
- [ ] `AcquireDeploymentToken` outputs masked in logs/traces (`<masked>`)
- [ ] SecretId/SecretKey stored in env/secrets manager (not in code)
- [ ] Session/User/Space access boundaries validated before read/write
- [ ] No raw deployment tokens in tickets, chat logs, or CI output

## Reliability

- [ ] Deployment scaling min/max/concurrency tuned to workload
- [ ] Idle timeout and IdleAction reviewed for recovery behavior
- [ ] SessionSpace non-empty/protected checks before delete
- [ ] Retry/backoff on `RequestLimitExceeded` and transient `InternalError`
- [ ] Event and session read paths paginated for large datasets

## Performance Efficiency

- [ ] Deployment concurrency limits aligned with downstream capacity
- [ ] Session queries use filters (AgentIds/UserIds/SessionIds) to reduce scan
- [ ] Event queries bounded by time window / pagination
- [ ] Quota overview monitored before scale-out operations

## Cost Optimization

- [ ] Deployment MaxInstanceCount right-sized to demand
- [ ] IdleAction/IdleTimeoutSeconds configured to release unused capacity
- [ ] Unused SessionSpaces/Sessions cleaned with confirmation and pre-checks
- [ ] Quota groups reviewed to avoid over-provisioning

## Scoring

For each pillar, score 0-3 (0=missing, 1=partial, 2=mostly, 3=fully). Total / 75 = maturity %.

| Pillar | Score |
|---|---|
| Operational Excellence | __/15 |
| Security | __/15 |
| Reliability | __/15 |
| Performance | __/15 |
| Cost | __/15 |
| **Total** | **__/75** |

---

## Worker Output Contract (Read-Only Assessment Mode)

> Invoked when `qcloud-well-architected-review` sets `{{user.mode}}=well-architected-readonly`.
> Return **`{{output.product_assessment}}`** — field names MUST match the canonical schema.

**Canonical schema:** [worker-output-schema.md](../../qcloud-well-architected-review/references/worker-output-schema.md)

| Constant | Value |
|----------|-------|
| `skill_id` | `qcloud-ags-runtime-ops` |
| `product` | `agsruntime` |
| Finding `id` pattern | `agsruntime-{rel|sec|cost|eff}-NNN` (3-digit sequence per pillar) |

### Pillar → checklist map

| `pillars` key | Checklist source in this document |
|---------------|-------------------------------------|
| `reliability` | Reliability section |
| `security` | Security section |
| `cost` | Cost Optimization section |
| `efficiency` | Performance Efficiency section |

### Populate rules

1. Include only pillar keys requested by orchestrator `{{user.pillars}}` (`all` = four keys).
2. `score = round(passed / applicable × 100)`; use `status=not_assessed` when data missing.
3. Each failed/warn checklist item → one `findings[]` entry with all six finding fields (§2.1 in schema).
4. `recommendations[]`: top 1–5 actions with `priority`, `pillar`, `action`, `effort` (§2.2 in schema).
5. `partial=true` when any pillar is `not_assessed`; top-level `status=PARTIAL`.
6. `trace.commands`: every read API call; mask credentials. `errors[]` on API failure (§3 in schema).
7. Local “Score Calculation” sections are for manual review only — **worker mode must emit this JSON**.

### Example {{output.product_assessment}}

```json
{
  "skill_id": "qcloud-ags-runtime-ops",
  "product": "agsruntime",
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
          "id": "agsruntime-rel-001",
          "severity": "High",
          "confidence": "HIGH",
          "title": "Deployment idle timeout not reviewed",
          "evidence": "DescribeDeployment shows IdleTimeoutSeconds unset for a production deployment",
          "recommendation": "Set LifecycleConfiguration.IdleTimeoutSeconds and IdleAction explicitly",
          "effort": "quick"
        }
      ]
    },
    "security": {
      "score": 90,
      "status": "assessed",
      "findings": [
        {
          "id": "agsruntime-sec-001",
          "severity": "Medium",
          "confidence": "MEDIUM",
          "title": "Deployment token handling not audited",
          "evidence": "No evidence that AcquireDeploymentToken outputs are masked in automation logs",
          "recommendation": "Mask token values as <masked> and avoid persisting raw tokens",
          "effort": "quick"
        }
      ]
    },
    "cost": {
      "score": 75,
      "status": "assessed",
      "findings": [
        {
          "id": "agsruntime-cost-001",
          "severity": "Medium",
          "confidence": "MEDIUM",
          "title": "Deployment max instances may be oversized",
          "evidence": "ScalingConfiguration.MaxInstanceCount is high relative to observed session volume",
          "recommendation": "Review MaxInstanceCount and MaxInstanceRequestConcurrency against quota and demand",
          "effort": "medium"
        }
      ]
    },
    "efficiency": {
      "score": 78,
      "status": "assessed",
      "findings": [
        {
          "id": "agsruntime-eff-001",
          "severity": "Low",
          "confidence": "MEDIUM",
          "title": "Event queries not time-bounded",
          "evidence": "DescribeEventCenterEvents calls omit StartTime/EndTime in routine inspections",
          "recommendation": "Use StartTime/EndTime and pagination for event-center queries",
          "effort": "quick"
        }
      ]
    }
  },
  "recommendations": [
    {
      "priority": "High",
      "pillar": "reliability",
      "action": "Set explicit deployment lifecycle timeout and idle action",
      "effort": "quick"
    }
  ],
  "trace": {
    "commands": [
      "tccli ags DescribeDeploymentList --region ap-guangzhou --Limit 20 --Offset 0",
      "tccli ags DescribeQuotaOverview --region ap-guangzhou"
    ],
    "request_ids": [
      "a1b2c3d4-e5f6-7890-abcd-ef1234567890"
    ]
  },
  "errors": []
}
```
