# AGS Runtime Proactive Inspection

> **delegate-from:** `qcloud-proactive-inspection` — read-only discovery/collection for **agsruntime**.
> Do **not** mutate resources. Architecture scoring → `qcloud-well-architected-review`.

## Discovery [inspection-readonly]

| Resource | Primary API |
|---|---|
| Deployments | `DescribeDeploymentList` (paginate with Offset/Limit) |
| SessionSpaces | `DescribeSessionSpaces` (paginate) |
| Sessions | `DescribeSessions` per SpaceId (paginate) |
| Events (account) | `DescribeEventCenterEvents` (time-bounded) |
| Quota | `DescribeQuotaOverview` |

SDK fallback: see [api-sdk-usage.md](api-sdk-usage.md) or [cli-usage.md](cli-usage.md).

## Collection

| Signal | Source |
|---|---|
| Deployment config | `DescribeDeployment` fields: ScalingConfiguration, LifecycleConfiguration, AffinityConfiguration, Tags |
| Session space state | `DescribeSessionSpace` / `DescribeSessionSpaces` |
| Session distribution | `DescribeSessions` counts per space/user/agent |
| Recent event volume | `DescribeEventCenterEvents` with StartTime/EndTime |
| Quota pressure | `DescribeQuotaOverview` AccountQuotaOverview/QuotaGroupSet |

## Detection rules

| Rule ID | Check | Warning | Critical |
|---|---|---|---|
| agsruntime-rel-001 | Deployment missing explicit lifecycle config | IdleTimeoutSeconds/IdleAction not set | — |
| agsruntime-sec-001 | Deployment token handling unknown | No evidence of token masking in automation | Raw token found in logs |
| agsruntime-cost-001 | Deployment max instances oversized | MaxInstanceCount high vs observed usage | At quota limit with low utilization |
| agsruntime-eff-001 | Event queries unbounded | DescribeEventCenterEvents without time window | Large unpaginated scans |

## Output to orchestrator

Return `{{output.inspection_findings}}` per [inspection-output-schema.md](../../qcloud-proactive-inspection/references/inspection-output-schema.md).

| Field | Value |
|---|---|
| `skill_id` | `qcloud-ags-runtime-ops` |
| `product` | `agsruntime` |
| Finding `id` | `agsruntime-{rel|sec|cost|eff}-NNN` (matches rule ID) |

Mask credentials and deployment tokens in `trace.commands`.

## References

- [qcloud-proactive-inspection/SKILL.md](../../qcloud-proactive-inspection/SKILL.md)
- Product `SKILL.md` § Trigger & Scope
