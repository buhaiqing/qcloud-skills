# AGS Runtime Monitoring & Observability

## Scope

AGS Runtime monitoring focuses on Deployment, SessionSpace, Session, Event, and Quota resources. AGS operational signals are read through **AGS Describe* APIs and CLS**. Do not invent CloudMonitor namespace names you cannot verify.

## Read-Only Signals (API/CLS)

| Signal | Source | How to collect | Use |
|---|---|---|---|
| Deployment inventory/config | `DescribeDeploymentList`, `DescribeDeployment` | Poll/list by region | Track scaling/lifecycle/affinity drift |
| Session space inventory | `DescribeSessionSpaces`, `DescribeSessionSpace` | List/describe | Detect orphan or unexpected spaces |
| Session activity | `DescribeSessions`, `DescribeSession` | Filter by SpaceId/UserId/AgentId | Inspect session lifecycle and metadata |
| Event stream | `DescribeEvents`, `DescribeEventCenterEvents` | Time-bounded query with pagination | Audit runtime events, debug session behavior |
| Quota usage | `DescribeQuotaOverview` | Periodic read-only poll | Capacity planning before scale-out |
| Control-plane audit | CloudAudit (if enabled in account) | Filter by `ags.tencentcloudapi.com` | Who changed deployments/sessions/spaces |

## Recommended Inspection Queries

```bash
# Deployment inventory
tccli ags DescribeDeploymentList --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} --Limit 20 --Offset 0

# Quota overview
tccli ags DescribeQuotaOverview --Region ${TENCENTCLOUD_REGION:-ap-guangzhou}

# Recent account-wide events (time-bounded)
tccli ags DescribeEventCenterEvents --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} \
  --StartTime "2026-12-01T00:00:00Z" --EndTime "2026-12-01T23:59:59Z" --Limit 20
```

## Alerting Recommendations (Operational)

| Alert | Signal | Threshold | Severity |
|---|---|---:|---|
| Quota pressure | `DescribeQuotaOverview` | >80% of relevant quota group | Warning |
| Deployment capacity cap | `DescribeDeployment` scaling | MaxInstanceCount near quota/capacity ceiling | Warning |
| Unexpected deployment config drift | `DescribeDeployment` diff | Lifecycle/scaling changed outside change window | High |
| Session space growth anomaly | `DescribeSessionSpaces`/`DescribeSessions` | Sudden growth vs baseline | Warning |

## Audit & Trace

- Capture `RequestId` from every mutating call.
- Mask `SecretId/SecretKey` and deployment tokens in all logs.
- For `AcquireDeploymentToken`, record only `DeploymentId`, `ExpiresAt`, `RequestId`, and masked token.
