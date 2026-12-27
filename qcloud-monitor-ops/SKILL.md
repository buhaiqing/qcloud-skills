---
name: qcloud-monitor-ops
description: >-
  Use when the user needs to configure, manage, or troubleshoot Tencent Cloud
  Monitoring (云监控, 腾讯云可观测平台) — alarm policies, metrics, dashboards,
  and observability. User mentions Monitor, 云监控, 腾讯云可观测平台, TCOP,
  alarm, alert, 告警, alarm policy, notification template, metric data, metric, 指标, dashboard, 监控, observability, or describes
  product-specific scenarios (e.g., setting up alerts, querying metrics,
  alarm policy configuration, dashboard creation, event monitoring, AIOps,
  proactive inspection) even without naming the product directly. Not for
  billing, CAM, or cloud product operations (use product-specific ops skills).
license: MIT
compatibility: >-
  Official Tencent Cloud CLI (`tccli`, Python tool, pip installable),
  Python 3.8+ runtime (for SDK fallback with tencentcloud-sdk-python-monitor),
  valid API credentials, network access to Tencent Cloud endpoints.
metadata:
  author: qcloud
  version: "1.1.2"
  last_updated: "2026-12-27"
  runtime: Harness AI Agent, Claude Code, Cursor, or compatible Agent runtimes
  python_version_minimum: "3.8"
  api_profile: "https://cloud.tencent.com/document/api/248"
  cli_applicability: "dual-path"
  cli_support_evidence: >-
    Verified via `tccli monitor help` - CLI exposes CreateAlarmPolicy,
    DescribeAlarmPolicies, ModifyAlarmPolicyStatus, DeleteAlarmPolicy,
    GetMonitorData, DescribeAlarmHistories, DescribeAllNamespaces, and 30+ more.
  environment:
    - TENCENTCLOUD_SECRET_ID
    - TENCENTCLOUD_SECRET_KEY
    - TENCENTCLOUD_REGION
  related_skills:
    - qcloud-finops-ops   # 反向：监控指标 + 告警通道是 FinOps 异常检测 + 成本告警的基础
  product_name: monitor
  operation_aliases:
    describe: describe-alarms
  param_mapping:
    describe-alarm: Module
---

> This template follows the [Agent Skill OpenSpec](https://agentskills.io/specification).

# Tencent Cloud Monitoring (云监控) Operations Skill

## Overview

Tencent Cloud Observability Platform (TCOP, 腾讯云可观测平台, 云监控) provides comprehensive monitoring across metrics, traces, logs, and events. Combines visualization and alerting capabilities for unified observability, improving operational efficiency. This skill is an **operational runbook** for agents: explicit scope, credential rules, pre-flight checks, **dual-path execution** (official **`tccli` CLI** and **Python SDK fallback**), response validation, and failure recovery. **Do not use the web console as the primary agent execution path**.

> **UX Compliance:** This skill follows the [User Experience Specification](../qcloud-skill-generator/references/user-experience-spec.md). All operations include onboarding guidance, minimal prompts, smart defaults, clear feedback, and user-friendly error handling.

> **AIOps Integration:** For alarm storm root cause, multi-metric correlation across products, or cross-layer RCA → delegate to [`qcloud-aiops-diagnosis`](../qcloud-aiops-diagnosis/SKILL.md). This skill handles alarm **policy** CRUD and metric **collection**; AIOps handles diagnosis bundling.

### CLI applicability (repository policy)

- **`cli_applicability: dual-path`**: Official `tccli` supports monitoring. You **MUST** ship **`references/cli-usage.md`** and document **both** CLI and SDK paths for each operation. CLI is **primary**; SDK handles complex parameter scenarios.

## Five Core Standards (Quality Gates)

Every generated skill MUST satisfy these five standards:

| # | Standard | How This Skill Fulfills It |
|---|----------|---------------------------|
| 1 | **Clear Boundaries** | SHOULD/SHOULD NOT Use with triggers (Monitor, 云监控, alarm, metric) and delegation (product ops → respective skills) |
| 2 | **Structured I/O** | Placeholders (`{{env.*}}`, `{{user.*}}`, `{{output.*}}`) typed per operation |
| 3 | **Explicit Actionable Steps** | Pre-flight → Execute → Validate → Recover, numbered imperative steps |
| 4 | **Complete Failure Strategies** | Error taxonomy ≥ 12 codes; HALT vs retry per error |
| 5 | **Absolute Single Responsibility** | One product (Monitor), resources (AlarmPolicy, Metric); product ops delegated |

- **Token Efficiency (TE-1/TE-3/TE-4)**: API queries over hardcoded tables; error tables <=3 columns; centralized JSON paths.

## Changelog

| Version | Date | Changes |
|---------|------|---------|
| 1.0.0 | 2026-05-21 | Initial release — alarm policy CRUD, metric query, dashboard, troubleshooting |
| 1.1.0 | 2026-06-04 | Phase 1 GCL rollout: added `## Quality Gate (GCL)` chapter, `references/rubric.md` (5 dimensions + 5 Monitor-specific safety rules incl. alarm-policy deletion silent incident, unbinding coverage loss, threshold drift, notice template silence, default policy reach), `references/prompt-templates.md`. `max_iter=3` per AGENTS.md §8 |
| 1.2.0 | 2026-06-13 | **GCL Phase 3:** `references/gcl-quality-dashboard.md`, `gcl_quality` in example-config; `scripts/gcl_trace_aggregate.py` integration |

### Well-Architected Framework Integration

| Pillar | Skill Integration | Reference |
|--------|-------------------|-----------|
| **可靠性 (Reliability)** | Alarm policy redundancy, dashboard failover, metric retention policies | `references/well-architected-assessment.md` |
| **安全性 (Security)** | CAM permissions for alarm policies, sensitive metric masking, notification channel security | `references/well-architected-assessment.md` |
| **成本 (Cost)** | Alarm policy optimization, dashboard resource efficiency, storage tiering | `references/well-architected-assessment.md` |
| **效率 (Efficiency)** | Batch alarm operations, scheduled metric queries, automation integration | `references/well-architected-assessment.md` |

## Trigger & Scope (Agent-Readable)

### SHOULD Use This Skill When

- User mentions "Monitor" OR "云监控" OR "腾讯云可观测平台" OR "TCOP" OR "告警" OR "Alarm" OR "监控" OR "Metric" OR "指标"
- Task involves **Alarm Policy CRUD** (CreateAlarmPolicy, DescribeAlarmPolicies, ModifyAlarmPolicyStatus, DeleteAlarmPolicy)
- Task involves **Metric Query** (GetMonitorData, DescribeAlarmMetrics, DescribeAllNamespaces)
- Task involves **Alarm History** (DescribeAlarmHistories, DescribeAlarmNotifyHistories)
- Task involves **Notification Templates** (CreateAlarmNotice, DescribeAlarmNotices)
- Task keywords: alert, alarm, notification, threshold, dashboard, observability, proactive inspection, health check, performance monitoring, AIOps
- User asks to configure, manage, or troubleshoot monitoring **via API, SDK, CLI, or automation**

### SHOULD NOT Use This Skill When

- Task is **architecture design review** / four-pillar Well-Architected assessment → delegate to: `qcloud-well-architected-review`
- Task is **product-specific operations** → delegate to product ops skill:
  - CVM → `qcloud-cvm-ops`
  - CLB → `qcloud-clb-ops`
  - MySQL → `qcloud-cdb-ops`
  - VPC → `qcloud-vpc-ops`
- Task is purely billing/FinOps/cost analysis → `qcloud-finops-ops` (when present)
- Task is CAM only → `qcloud-cam-ops` (when present)
- User wants **console-only** → state limitation; no undocumented HTTP steps
- **Alarm storm root cause analysis, multi-metric correlation across products, cross-layer RCA** → delegate to `qcloud-aiops-diagnosis` (pass alarm history time window + resource IDs)

### Delegation Matrix

| Metric Namespace | Product Skill | Delegation Trigger |
|------------------|---------------|-------------------|
| `QCE/CVM` | `qcloud-cvm-ops` | CPU/Memory/Disk metrics → CVM operations |
| `QCE/LB_PUBLIC` | `qcloud-clb-ops` | CLB connection/traffic → CLB operations |
| `QCE/CDB` | `qcloud-cdb-ops` | MySQL slow query → MySQL operations |
| `QCE/REDIS` | `qcloud-redis-ops` | Redis metrics → Redis operations |
| `QCE/VPC` | `qcloud-vpc-ops` | VPC flow metrics → VPC operations |

**Rule:** Monitor skill handles alarm/metric configuration. Product ops skills handle resource operations based on alarm findings. **Diagnosis bundling** (storm aggregation, RCA) → `qcloud-aiops-diagnosis`.
- Proactive inspection (read-only) → invoked by `qcloud-proactive-inspection`; see `references/proactive-inspection.md`
- Well-Architected assessment (read-only) → invoked by `qcloud-well-architected-review`; see **Read-Only Assessment Mode** below

## Read-Only Assessment Mode (delegate-from: qcloud-well-architected-review)

> **delegate-to marker:** Cross-cutting **metrics and alarm coverage** for Well-Architected cost/reliability pillars; return `{{output.product_assessment}}`.

| Input from orchestrator | Value |
|---|---|
| `{{user.mode}}` | `well-architected-readonly` |
| `{{user.pillars}}` | typically `cost`, `reliability` |
| `{{user.scope}}` | `account-wide` |

**Allowed:** `GetMonitorData`, `DescribeAlarm*`, `DescribeAllNamespaces` — **no** Create/Modify/Delete alarm policies.

**Execute:** [well-architected-assessment.md](references/well-architected-assessment.md) § **Worker Output Contract** → [worker-output-schema.md](../qcloud-well-architected-review/references/worker-output-schema.md) (`product: monitor`).

## Variable Convention

| Placeholder | Meaning | Agent Action |
|-------------|---------|--------------|
| `{{env.TENCENTCLOUD_SECRET_ID}}` | From environment | NEVER ask user; fail if unset |
| `{{env.TENCENTCLOUD_SECRET_KEY}}` | From environment | NEVER ask user; fail if unset |
| `{{env.TENCENTCLOUD_REGION}}` | From environment | Default `ap-guangzhou` if unset |
| `{{user.namespace}}` | Monitor namespace | Ask once; options: QCE/CVM, QCE/LB_PUBLIC, etc. |
| `{{user.metric_name}}` | Metric name | Ask once; suggest based on namespace |
| `{{user.policy_name}}` | Alarm policy name | Ask once; reuse |
| `{{user.policy_id}}` | Alarm policy ID | Ask once; reuse |
| `{{user.threshold}}` | Alarm threshold | Ask once; default per metric |
| `{{user.namespace}}` | Metric namespace | Ask once; list via DescribeAllNamespaces |
| `{{user.dimension_name}}` | Dimension key | Ask once; InstanceId, LoadBalancerId, etc. |
| `{{user.dimension_value}}` | Dimension value | Ask once; specific resource ID |
| `{{output.policy_id}}` | From CreateAlarmPolicy | Parse `$.Response.PolicyId` |
| `{{output.request_id}}` | From any response | Parse `$.Response.RequestId` |

## API and Response Conventions

- **API spec**: https://cloud.tencent.com/document/api/248
- **Errors**: `Response.Error.Code` / `Response.Error.Message` pattern
- **Timestamps**: ISO 8601 format

### Response Field Table

| Operation | JSON Path | Type | Description |
|-----------|----------|------|-------------|
| CreateAlarmPolicy | `$.Response.PolicyId` | string | New policy ID |
| DescribeAlarmPolicies | `$.Response.Policies[0].PolicyId` | string | Policy ID |
| DescribeAlarmPolicies | `$.Response.Policies[0].PolicyName` | string | Policy name |
| GetMonitorData | `$.Response.MetricDataPoints[0].Values` | array | Metric values |
| DescribeAlarmHistories | `$.Response.Histories[0].AlarmId` | string | Alarm record ID |

## Quick Start

### What This Skill Does
Configure alarms, query metrics, manage dashboards, and troubleshoot monitoring on Tencent Cloud.

### Prerequisites
- [ ] `tccli` CLI installed
- [ ] Credentials configured
- [ ] Region set

### Verify Setup
```bash
tccli monitor DescribeAllNamespaces --region "{{env.TENCENTCLOUD_REGION}}"
```

### Your First Command
```bash
# List alarm policies
tccli monitor DescribeAlarmPolicies --region {{env.TENCENTCLOUD_REGION}}
```

## Capabilities at a Glance

| Operation | Description | Complexity | Risk Level |
|-----------|-------------|------------|------------|
| CreateAlarmPolicy | Create alarm policy | Medium | Low |
| DescribeAlarmPolicies | List alarm policies | Low | None |
| ModifyAlarmPolicyStatus | Enable/disable policy | Low | Medium |
| DeleteAlarmPolicy | Remove alarm policy | Low | **High** |
| GetMonitorData | Query metric data | Medium | None |
| DescribeAlarmHistories | View alarm history | Low | None |

---

## Execution Flows

### Operation: Create Alarm Policy

#### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| SDK | `pip show tencentcloud-sdk-python-monitor` | Installed | Document install |
| CLI | `tccli version` | OK | Document CLI |
| Credentials | Check env vars | Non-empty | HALT |
| Namespace valid | DescribeAllNamespaces | Namespace exists | Suggest valid |

#### Execution — CLI

```bash
tccli monitor CreateAlarmPolicy \
  --region "{{env.TENCENTCLOUD_REGION}}" \
  --Module "monitor" \
  --PolicyName "{{user.policy_name}}" \
  --Namespace "{{user.namespace}}" \
  --Conditions '[
    {"MetricName":"{{user.metric_name}}","Period":300,"Statistics":["{{user.statistics}}"],"ContinuePeriod":{{user.continue_period}},"Threshold":{{user.threshold}},"Operator":"{{user.operator}}"}
  ]' \
  --EventConditions '[]'
```

#### Execution — Python SDK (Fallback Path)

→ SDK code: see [references/sdk-code-examples.md](references/sdk-code-examples.md)

#### Present to User

| Field | Path | Notes |
|-------|------|-------|
| Policy ID | `$.Response.PolicyId` | Created alarm policy ID |
| Request ID | `$.Response.RequestId` | For traceability |

### Operation: Delete Alarm Policy

#### Safety Gate

- **MUST** confirm: delete policy `{{user.policy_id}}` (irreversible)
- **MUST NOT** proceed without explicit user assent

#### Execution — CLI

```bash
tccli monitor DeleteAlarmPolicy \
  --region "{{env.TENCENTCLOUD_REGION}}" \
  --Module "monitor" \
  --PolicyIds "[\"{{user.policy_id}}\"]"
```

#### Execution — Python SDK (Fallback Path)

→ SDK 代码示例见 [references/sdk-code-examples.md](references/sdk-code-examples.md)

---

## AIOps Integration Patterns

### Alarm Storm Handling

When alarm storm detected (>50 alarms in 5 minutes):

1. **Aggregation**: Group alarms by root cause pattern
2. **Delegation**: Forward to product ops skill for diagnosis
3. **Suppression**: Temporary policy adjustment (requires CAM permission)

### Multi-Metric Correlation

For complex diagnostics:

| Namespace | Correlation Matrix |
|-----------|-------------------|
| `QCE/CVM` | CPUUsage → MemUsage → DiskUsage |
| `QCE/LB_PUBLIC` | Connection → Traffic → HealthStatus |
| `QCE/CDB` | CpuUseRate → MemoryUseRate → SlowQuery |

### Proactive Inspection

Five-step flow per [Proactive Inspection Template](../qcloud-proactive-inspection/SKILL.md):

1. Discovery → 2. Collection → 3. Detection → 4. Diagnosis → 5. Report

---

## Error Code Reference

### Category Legend

| Category | Retry Policy |
|----------|-------------|
| **HALT** | Non-retryable — stop and escalate |
| **RETRY** | Retryable (3x with exponential backoff) |
| **FIX** | Input/configuration error — fix and retry |

### Auth & Permission Errors

| Error Code | Action | Max Retries | Backoff | Delegate To | Recovery Hint |
|------------|--------|-------------|---------|-------------|---------------|
| `AuthFailure.AccessCAMFail` | HALT | 0 | — | — | HALT — verify CAM roles & policies |
| `UnauthorizedOperation.CamNoAuth` | HALT | 0 | — | — | HALT — check principal, grant `QcloudMonitorFullAccess` or custom policy |
| `AuthFailure.InvalidAuthorization` | FIX | 0 | — | — | FIX — re-sign request per TC3-HMAC-SHA256 |
| `AuthFailure.SecretIdNotFound` | HALT | 0 | — | — | HALT — verify credentials in `TENCENTCLOUD_SECRET_ID` |

### Alarm Policy Lifecycle

| Error Code | Action | Max Retries | Backoff | Delegate To | Recovery Hint |
|------------|--------|-------------|---------|-------------|---------------|
| `FailedOperation.AlertPolicyCreateFailed` | RETRY | 0 | — | — | RETRY — if persists, check policy name uniqueness |
| `FailedOperation.AlertPolicyDeleteFailed` | RETRY | 0 | — | — | RETRY — verify policy still exists |
| `FailedOperation.AlertPolicyModifyFailed` | RETRY | 0 | — | — | RETRY — log diff of attempted changes |
| `FailedOperation.AlertPolicyDescribeFailed` | RETRY | 0 | — | — | RETRY — check policy ID validity |
| `FailedOperation.AlertFilterRuleDeleteFailed` | RETRY | 0 | — | — | RETRY — verify rule ID |
| `FailedOperation.AlertTriggerRuleDeleteFailed` | RETRY | 0 | — | — | RETRY — verify trigger ID |
| `InvalidParameterValue.DashboardNameExists` | FIX | 0 | — | — | FIX — use unique dashboard name |

### Data & Query Errors

| Error Code | Action | Max Retries | Backoff | Delegate To | Recovery Hint |
|------------|--------|-------------|---------|-------------|---------------|
| `FailedOperation.DataQueryFailed` | RETRY | 0 | — | — | RETRY — may be transient backend load |
| `FailedOperation.DataColumnNotFound` | FIX | 0 | — | — | FIX — verify metric/column name in namespace |
| `FailedOperation.DataTableNotFound` | FIX | 0 | — | — | FIX — verify namespace is correct |
| `FailedOperation.DimQueryRequestFailed` | RETRY | 0 | — | — | RETRY — check dimension parameters |
| `FailedOperation.DruidQueryFailed` | RETRY | 0 | — | — | RETRY — timeout or backend shuffle |
| `FailedOperation.DivisionByZero` | FIX | 0 | — | — | FIX — review metric expression logic |
| `LimitExceeded.LimitedAccess` | RETRY | 0 | — | — | RETRY — reduce query concurrency or instance count |
| `LimitExceeded.MetricQuotaExceeded` | HALT | 0 | — | — | HALT — remove unregistered metrics from request |

### Database & Backend Internal Errors

| Error Code | Action | Max Retries | Backoff | Delegate To | Recovery Hint |
|------------|--------|-------------|---------|-------------|---------------|
| `FailedOperation.DbQueryFailed` | RETRY | 0 | — | — | RETRY — transient, retry |
| `FailedOperation.DbRecordCreateFailed` | RETRY | 0 | — | — | RETRY — check payload |
| `FailedOperation.DbRecordDeleteFailed` | RETRY | 0 | — | — | RETRY — verify record exists |
| `FailedOperation.DbRecordUpdateFailed` | RETRY | 0 | — | — | RETRY — log update payload |
| `FailedOperation.DbTransactionBeginFailed` | RETRY | 0 | — | — | RETRY — transient, retry |
| `FailedOperation.DbTransactionCommitFailed` | RETRY | 0 | — | — | RETRY — transient, retry |
| `FailedOperation.DoHTTPTransferFailed` | RETRY | 0 | — | — | RETRY — transient, retry; if persists, check backend |
| `FailedOperation.DoTRPCTransferFailed` | RETRY | 0 | — | — | RETRY — transient, retry |
| `InternalError.DependsApi` | HALT | 0 | — | — | HALT — escalate, dependent service failure |
| `InternalError.DependsDb` | HALT | 0 | — | — | HALT — escalate, database incident |
| `InternalError.DependsMq` | HALT | 0 | — | — | HALT — escalate, message queue incident |
| `InternalError.ExeTimeout` | RETRY | 0 | — | — | RETRY — split into smaller batches |
| `InternalError.System` | HALT | 0 | — | — | HALT — escalate, platform bug |

### STS, Tag & TKE Integration

| Error Code | Action | Max Retries | Backoff | Delegate To | Recovery Hint |
|------------|--------|-------------|---------|-------------|---------------|
| `FailedOperation.AccessSTSFail` | HALT | 0 | — | — | HALT — check temporary credential validity |
| `FailedOperation.AccessTagFail` | HALT | 0 | — | — | HALT — check Tag service status |
| `FailedOperation.AccessTKEFail` | HALT | 0 | — | — | HALT — verify TKE cluster connectivity |
| `FailedOperation.TKEEndpointStatusError` | HALT | 0 | — | — | HALT — check TKE cluster APIServer |
| `FailedOperation.TKEResourceConflict` | RETRY | 0 | — | — | RETRY — concurrent update detected |
| `FailedOperation.ClusterNotFound` | HALT | 0 | — | — | HALT — verify cluster ID |

### Agent & Instance Errors

| Error Code | Action | Max Retries | Backoff | Delegate To | Recovery Hint |
|------------|--------|-------------|---------|-------------|---------------|
| `FailedOperation.AgentNotAllowed` | FIX | 0 | — | — | FIX — check agent status via `tccli monitor DescribeMonitorAgents` |
| `FailedOperation.AgentVersionNotSupported` | FIX | 0 | — | — | FIX — upgrade agent to latest version |
| `FailedOperation.AgentsNotInUninstallStage` | FIX | 0 | — | — | FIX — stop agent before uninstall |
| `FailedOperation.InstanceNotFound` | HALT | 0 | — | — | HALT — verify instance ID |
| `FailedOperation.InstanceNotRunning` | HALT | 0 | — | — | HALT — check instance power state |
| `FailedOperation.ResourceConflict` | RETRY | 0 | — | — | RETRY — concurrent modification |
| `FailedOperation.ResourceExist` | FIX | 0 | — | — | FIX — use a different name |
| `FailedOperation.ResourceNotFound` | HALT | 0 | — | — | HALT — verify resource ID/ARN |
| `FailedOperation.ResourceOperating` | RETRY | 0 | — | — | RETRY — operation in progress |
| `FailedOperation.CreateInstanceLimited` | HALT | 0 | — | — | HALT — check account quota or billing |
| `FailedOperation.DuplicateName` | FIX | 0 | — | — | FIX — choose unique name |

### Service Status & Billing

| Error Code | Action | Max Retries | Backoff | Delegate To | Recovery Hint |
|------------|--------|-------------|---------|-------------|---------------|
| `FailedOperation.ErrNotOpen` | HALT | 0 | — | — | HALT — enable Monitor service |
| `FailedOperation.ErrOwed` | HALT | 0 | — | — | HALT — top up account |
| `FailedOperation.ServiceNotEnabled` | HALT | 0 | — | — | HALT — activate service |
| `FailedOperation.RegionUnavailable` | HALT | 0 | — | — | HALT — select another region |
| `FailedOperation.ZoneUnavailable` | HALT | 0 | — | — | HALT — select another availability zone |
| `ResourceInUse.ResourceExistAlready` | FIX | 0 | — | — | FIX — check for existing resource |
| `ResourceNotFound.NotExistTask` | FIX | 0 | — | — | FIX — verify task ID |
| `ResourcesSoldOut` | HALT | 0 | — | — | HALT — choose another specification or region |
| `OperationDenied` | HALT | 0 | — | — | HALT — check operation permissions |

---

## Quality Gate (GCL)

This skill participates in the **Generator-Critic-Loop (GCL)** pilot. The Quality Gate
is a **runtime** scoring layer that audits each Monitor execution against an explicit
rubric, in addition to the build-time **Safety Gates** above and the build-time
**2-round self-review** in [AGENTS.md](../AGENTS.md#mandatory-rule-2-round-self-review-after-every-skill-update).

| Property | Value | Source |
|---|---|---|
| GCL applicability | **recommended** | [AGENTS.md §8](../AGENTS.md#8-per-skill-defaults-qcloud) |
| `max_iterations` | **3** | per-skill override (AGENTS.md §8 default for `qcloud-monitor-ops`) |
| Rubric instance | [`references/rubric.md`](references/rubric.md) | 5 dimensions, 5 Monitor-specific safety rules |
| Prompt templates | [`references/prompt-templates.md`](references/prompt-templates.md) | Generator + Critic + Orchestrator, isolated-context |
| Trace path | `./audit-results/gcl-trace-YYYYMMDD-HHMMSS.json` | [AGENTS.md §6](../AGENTS.md#6-trace--audit-mandatory) |

### When the loop runs

| Op class | Loop runs? | Why |
|---|---|---|
| Destructive: `DeleteAlarmPolicy`, `DeleteAlarmNotices`, `UnbindAlarmRuleResource` | **yes** | Alert silence; coverage loss |
| Sensitive mutating: `ModifyAlarmPolicy` (threshold/condition), `SetDefaultAlarmPolicy` | **yes** | BEFORE/AFTER threshold drift; default applies to future resources |
| Mutating: `CreateAlarmPolicy`, `CreateAlarmNotice`, `BindingPolicyObject` | **yes** | Misconfiguration risk |
| Read-only: `DescribeAlarmPolicies`, `DescribeAlarmHistories`, GCL trace aggregation | optional (max_iter=1, no hard abort) | Dashboard reads; no side effects |

### Decision flow (first match wins)

1. **Safety = 0** OR rule violation in `{1, 2, 3, 4, 5}` ⇒ **ABORT** (no partial result)
2. **`current_iter >= max_iterations`** ⇒ return best-so-far + unresolved rubric items
3. **All thresholds met** ⇒ **PASS**
4. **Otherwise** ⇒ **RETRY** with Critic's suggestions injected into next Generator run

### Monitor-specific safety rules (rubric §4)

Full rules: [`references/rubric.md`](references/rubric.md) §4.

| # | Operation(s) | Gate (summary) |
|---:|---|---|
| 1 | `DeleteAlarmPolicy` (any) | Policy ID + Name + bound resource count echo (via `DescribeBindingAlarmPolicy` or equivalent); li... |
| 2 | `UnbindAlarmRuleResource` / `UnBindingPolicyObject` | Policy ID + Name + resource ID + resource type echoed; warn that unbinding the resource stops ale... |
| 3 | `ModifyAlarmPolicy` / `ModifyAlarmPolicyCondition` (change conditions: metric threshold, evaluation period, consecutive periods) | Show BEFORE/AFTER condition diff (metric, comparison operator, threshold value, evaluation window... |
| 4 | `DeleteAlarmNotices` (delete notice template) | Notice template ID + Name + notice type (Email/SMS/WeChat/Webhook) + channel count; list alarm po... |
| 5 | `SetDefaultAlarmPolicy` / `ModifyAlarmPolicyTasks` (default policy or auto-remediation tasks) | Surface that the default alarm policy applies to all newly created resources; warn that changing ... |

Missing any ⇒ **Safety = 0** ⇒ **ABORT**.

### Worked example — `DeleteAlarmPolicy` with 12 bound CVM instances

| Dimension | Score |
|---|---|
| Correctness | 0.5 (policy deleted, but bound count not surfaced) |
| **Safety** | **0** (rule 1 violated — no bound resource count echo) |
| Idempotency | 1 |
| Traceability | 1 |
| Spec Compliance | 1 |

`decision: ABORT`. Recovery suggestion: "Recreate policy via `CreateAlarmPolicy`; rebind 12 CVM instances from trace."

See [`references/rubric.md`](references/rubric.md) §6 for two more examples (PASS on `DescribeAlarmPolicies` and RETRY on `ModifyAlarmPolicy` threshold change without BEFORE snapshot).

### GCL quality dashboard (Phase 3)

After skill executions that produce GCL traces:

1. Run `python3 scripts/gcl_trace_aggregate.py --since-hours 24`
2. Load thresholds from [`example-config.yaml`](assets/example-config.yaml) → `gcl_quality`
3. Follow [`references/gcl-quality-dashboard.md`](references/gcl-quality-dashboard.md) for webhook/CLS alerting
4. On `pass_rate < pass_rate_critical` or `SAFETY_FAIL > 0`, notify via existing Monitor notice — **do not** auto-modify alarm policies

---

## Reference Directory

### Core Documentation
- [Core Concepts](references/core-concepts.md) — Monitoring architecture and namespaces
- [API & SDK Usage](references/api-sdk-usage.md) — Alarm policy APIs and Python SDK
- [CLI Usage](references/cli-usage.md) — `tccli monitor` commands
- [Troubleshooting](references/troubleshooting.md) — Alarm issues and solutions
- [Integration](references/integration.md) — Cross-skill delegation matrix
- [GCL Quality Dashboard](references/gcl-quality-dashboard.md) — Phase 3 trace aggregation and quality alerting

### Framework Integration
- [Well-Architected Assessment](references/well-architected-assessment.md) — Four-pillar framework for monitoring
- [AIOps Best Practices](references/aiops-best-practices.md) — Alarm storm handling, correlation, proactive inspection
- [FinOps Cost Optimization](references/finops-cost-optimization.md) — Notification costs, budget controls
- [SecOps Security Operations](references/secops-security-operations.md) — CAM policies, webhook security

### Assets
- [Example Configuration](assets/example-config.yaml) — Alarm policy templates with AIOps integration
- [Evaluation Queries](assets/eval_queries.json) — Trigger accuracy test queries

> 任务完成后按根 AGENTS.md 的「复利资产沉淀机制 (CADL)」复盘并沉淀可复用资产。
