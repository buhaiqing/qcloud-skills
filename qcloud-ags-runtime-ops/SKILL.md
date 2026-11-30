---
name: qcloud-ags-runtime-ops
description: >-
  Use when the user asks to operate Tencent Cloud Agent Runtime (AGS) runtime
  resources: Deployment, SessionSpace, Session, Event, or Quota. Covers creating,
  describing, modifying, deleting deployments; managing session spaces and sessions;
  appending/querying events; acquiring deployment tokens; and querying quota overview.
  Activates on keywords: AGS Runtime, Deployment, SessionSpace, Session, Event, Quota,
  部署, 会话空间, 会话, 事件, 配额, deployment token, scaling configuration, lifecycle
  configuration, AppendEvent, DescribeEventCenterEvents, DescribeQuotaOverview.
  Triggers on API names: AcquireDeploymentToken, AppendEvent, CreateDeployment,
  CreateSession, CreateSessionSpace, DeleteDeployment, DeleteSession, DeleteSessionSpace,
  DescribeDeployment, DescribeDeploymentList, DescribeEventCenterEvents, DescribeEvents,
  DescribeQuotaOverview, DescribeSession, DescribeSessionSpace, DescribeSessionSpaces,
  DescribeSessions, ModifyDeployment, ModifySession, ModifySessionSpace.
  Not for sandbox kernel (SandboxTool/Instance/APIKey/Snapshot/PreCache/GPU, use
  qcloud-agsx-ops) or Registry/Record/approval/skill package (use qcloud-ags-registry-ops).
license: MIT
compatibility: >-
  Official Tencent Cloud CLI (`tccli`, Python tool, pip installable),
  Python 3.8+ runtime (for SDK fallback with tencentcloud-sdk-python),
  valid API credentials, network access to Tencent Cloud endpoints.
metadata:
  author: qcloud
  version: "1.0.0"
  last_updated: "2026-12-01"
  runtime: Harness AI Agent, Claude Code, Cursor, or compatible Agent runtimes
  python_version_minimum: "3.8"
  api_profile: "2025-09-20"
  cli_applicability: "dual-path"
  cli_support_evidence: >-
    Verified 2026-12-01 with tccli 3.1.211.1: `tccli ags help` returns
    AVAILABLE ACTIONS for ags v2025-09-20 (70 actions total; this skill owns the
    20 actions of the Deployment/SessionSpace/Session/Event/Quota runtime model).
    If `tccli ags help` fails or tccli is outdated, run the pre-flight compatibility
    check in references/cli-usage.md and offer auto-upgrade
    (`python3 -m pip install --upgrade tccli`) with explicit user confirmation; fall
    back to the Python SDK when the CLI is unavailable.
  environment:
    - TENCENTCLOUD_SECRET_ID
    - TENCENTCLOUD_SECRET_KEY
    - TENCENTCLOUD_REGION
  gcl: recommended
  gcl_max_iter: 3
  product_name: ags
  related_skills:
    - qcloud-agsx-ops
    - qcloud-ags-registry-ops
    - qcloud-cam-ops
    - qcloud-monitor-ops
    - qcloud-cls-ops
    - qcloud-finops-ops
---

# Tencent Cloud AGS Runtime Operations Skill

## Overview

Tencent Cloud Agent Runtime (AGS, API `ags.tencentcloudapi.com`, version `2025-09-20`) exposes runtime resources for agent deployments and conversation state. This skill covers the **Deployment / SessionSpace / Session / Event / Quota** resource model.

**Product page**: https://cloud.tencent.com/product/ags
**API docs**: https://cloud.tencent.com/document/api/1814

### CLI applicability (repository policy)

- **`cli_applicability: dual-path`**: Official `tccli ags` supports AGS (verified 2026-12-01, tccli 3.1.211.1, ags v2025-09-20, 70 actions; this skill owns 20). You **MUST** ship **`references/cli-usage.md`** and, in **each** execution flow below, document **both** the CLI step **and** the SDK fallback step. CLI is the **primary** execution path; Python SDK is fallback when CLI is unavailable/incompatible.
- **tccli version compatibility (MANDATORY)**: Before CLI execution, check `tccli --version` and `tccli ags help`. If `ags` is unsupported or tccli is outdated, report current version, ask for explicit confirmation, then run `python3 -m pip install --upgrade tccli`, re-verify, and fall back to SDK if upgrade fails.

## Five Core Standards (Quality Gates)

> See [shared-skills-boilerplate.md](../qcloud-skill-generator/SKILL.md#five-core-standards-quality-gates).

### Well-Architected Framework Integration

| Pillar | Skill Integration | Reference |
|--------|-------------------|-----------|
| **Reliability** | Deployment scaling/lifecycle checks, retry on transient errors, session-space non-empty checks | `references/well-architected-assessment.md` |
| **Security** | CAM least privilege, credential masking, deployment token masking | `references/well-architected-assessment.md` |
| **Cost** | Right-size deployment max instances, idle timeout/action, quota overview review | `references/well-architected-assessment.md` |
| **Efficiency** | Paginated queries, time-bounded event queries, filtered session lookups | `references/well-architected-assessment.md` |

## Trigger & Scope (Agent-Readable)

### SHOULD Use This Skill When

- User mentions AGS Runtime Deployment, SessionSpace, Session, Event, or Quota
- Task involves creating/modifying/deleting/querying Deployments, SessionSpaces, Sessions
- Task involves appending events, querying session events, or querying account-wide event center events
- Task involves acquiring a deployment token (with secret-handling care) or querying quota overview
- Keywords: AGS Runtime, Deployment, SessionSpace, Session, Event, Quota, 部署, 会话空间, 会话, 事件, 配额, deployment token, scaling, lifecycle, affinity

### SHOULD NOT Use This Skill When

- SandboxTool / SandboxInstance / APIKey / Snapshot / PreCache / GPU → delegate to: `qcloud-agsx-ops`
- Registry / Record / approval / skill-package upload-download → delegate to: `qcloud-ags-registry-ops`
- CAM permissions only → delegate to: `qcloud-cam-ops`
- Logging only → delegate to: `qcloud-cls-ops`
- Metrics & alarms only → delegate to: `qcloud-monitor-ops`
- Cost/quota analysis only → delegate to: `qcloud-finops-ops`
- Architecture review → delegate to: `qcloud-well-architected-review`

### Delegation Rules

| Task | Owner |
|---|---|
| SandboxTool / SandboxInstance / APIKey / Snapshot / PreCache / GPU | `qcloud-agsx-ops` |
| Deployment / Session / SessionSpace / Event / Quota | `qcloud-ags-runtime-ops` |
| Registry / Record / approval / skill-package upload-download | `qcloud-ags-registry-ops` |
| CAM permissions | `qcloud-cam-ops` |
| Logging | `qcloud-cls-ops` |
| Metrics & alarms | `qcloud-monitor-ops` |
| Cost / quota analysis | `qcloud-finops-ops` |
| Architecture review | `qcloud-well-architected-review` |

## Read-Only Assessment Mode (delegate-from: qcloud-well-architected-review)

> **delegate-to marker:** Read-only Well-Architected assessment for **AGS Runtime (Deployment / SessionSpace / Session / Event / Quota)**; return `{{output.product_assessment}}`.
> **dual-path read-only:** Prefer `tccli ags Describe*` (if available); fallback to `tencentcloud-sdk-python` Describe*.

| Input from orchestrator | Value |
|---|---|
| `{{user.mode}}` | `well-architected-readonly` |
| `{{user.pillars}}` | reliability / security / cost / efficiency (or `all`) |
| `{{user.scope}}` | `account-wide` |

**Allowed:** CLI/SDK `Describe*` / list APIs only — **no** Delete/Stop/Update/Create mutations.

**Execute:** [well-architected-assessment.md](references/well-architected-assessment.md) § **Worker Output Contract** → [worker-output-schema.md](../qcloud-well-architected-review/references/worker-output-schema.md) (`product: agsruntime`).

## Variable Convention

| Placeholder | Meaning | Agent Action |
|---|---|---|
| `{{env.TENCENTCLOUD_SECRET_ID}}` | From runtime environment | NEVER ask the user; fail if unset |
| `{{env.TENCENTCLOUD_SECRET_KEY}}` | From runtime environment | NEVER ask the user; fail if unset |
| `{{env.TENCENTCLOUD_REGION}}` | From runtime environment | Default `ap-guangzhou` if skill allows |
| `{{user.deployment_id}}` | User-supplied DeploymentId | Ask once; reuse |
| `{{user.deployment_name}}` | Deployment name | Ask once; reuse |
| `{{user.tool_id}}` | SandboxTool ID backing deployment | Ask once; reuse; sandbox tool ops go to `qcloud-agsx-ops` |
| `{{user.space_id}}` | SessionSpace ID | Ask once; reuse |
| `{{user.space_name}}` | SessionSpace name | Ask once; reuse |
| `{{user.space_description}}` | SessionSpace description | Ask once; reuse |
| `{{user.user_id}}` | Session user ID | Ask once; reuse |
| `{{user.session_id}}` | Session ID | Ask once; reuse |
| `{{user.agent_id}}` | Optional AgentId scope | Ask once; reuse |
| `{{user.session_title}}` | Session title | Ask once; reuse |
| `{{user.start_time}}` | Event center query start time (ISO 8601) | Ask once; reuse |
| `{{user.end_time}}` | Event center query end time (ISO 8601) | Ask once; reuse |
| `{{output.resource_id}}` | From last API JSON response | Parse per API spec response path |

> **`{{env.*}}` MUST NOT** be collected from the user. **`{{user.*}}`** MUST be collected interactively when missing.

> **Security Warning (Credential/Token Masking — MANDATORY):** **NEVER** log, print, or expose `TENCENTCLOUD_SECRET_KEY`, raw deployment tokens, or any credential field value.

| Execution Path | Safe Pattern | Unsafe Pattern |
|---|---|---|
| Console output | `Token=<masked>` | raw token value |
| Error messages | `Error: API call failed (credential omitted)` | credential/token literal |
| Trace/log | `tok-****<last4>` or `<masked>` | raw `Token` |
| Verification | `test -n "$TENCENTCLOUD_SECRET_KEY" && echo "Key is set"` | `echo $TENCENTCLOUD_SECRET_KEY` |

## API and Response Conventions

- **Service**: `ags` | **Version**: `2025-09-20` | **Endpoint**: `ags.tencentcloudapi.com`
- **Errors**: Tencent Cloud uses `Response.Error.Code` / `Response.Error.Message`.
- **Timestamps**: ISO 8601 when API returns strings.
- **Idempotency**: `AppendEvent` duplicate `EventId` returns `InvalidParameter.EventIdDuplicate`; `CreateSession` duplicate `SessionId` returns `InvalidParameter.SessionIdDuplicate`. Treat as explicit errors, not blind retries.
- **Secrets**: `AcquireDeploymentToken` returns `Token` and `ExpiresAt`; mask token in all traces/logs.

### Response Field Table (TE-4)

| Operation | JSON Path | Type | Description |
|---|---|---|---|
| CreateDeployment | `$.Response.Deployment` | object | Created deployment |
| ModifyDeployment | `$.Response.Deployment` | object | Updated deployment |
| DescribeDeployment | `$.Response.Deployment` | object | Deployment detail |
| DescribeDeploymentList | `$.Response.DeploymentSet[]` | array | Deployment list |
| CreateSessionSpace | `$.Response.SessionSpace` | object | Created session space |
| DescribeSessionSpace | `$.Response.SessionSpace` | object | Session space detail |
| DescribeSessionSpaces | `$.Response.SessionSpaces[]` | array | Session space list |
| CreateSession / ModifySession / DescribeSession | `$.Response.Session` | object | Session detail |
| DescribeSessions | `$.Response.Sessions[]` | array | Session list |
| AppendEvent | `$.Response.Event` | object | Appended event |
| DescribeEvents | `$.Response.Events[]` | array | Session events |
| DescribeEventCenterEvents | `$.Response.Events[]` | array | Account-wide events |
| AcquireDeploymentToken | `$.Response.Token` | string | Deployment token (mask) |
| AcquireDeploymentToken | `$.Response.ExpiresAt` | string | Token expiry |
| DescribeQuotaOverview | `$.Response.AccountQuotaOverview` | object | Account quota overview |
| All | `$.Response.RequestId` | string | Request tracking ID |

## Quick Start

### Prerequisites

- [ ] tccli 3.1.211.1+ for CLI path (auto-upgrade supported)
- [ ] Python 3.8+ runtime for SDK fallback
- [ ] Credentials: `TENCENTCLOUD_SECRET_ID`, `TENCENTCLOUD_SECRET_KEY`
- [ ] Region: `TENCENTCLOUD_REGION` (default: ap-guangzhou)

### Verify Setup

```bash
tccli --version
tccli ags help
test -n "$TENCENTCLOUD_SECRET_ID" && echo "SecretId: set"
test -n "$TENCENTCLOUD_SECRET_KEY" && echo "SecretKey: set"
python3 -c "from tencentcloud.ags.v20250920 import ags_client; print('SDK OK')"
```

### tccli Auto-Upgrade (when AGS unsupported)

1. Detect: `tccli --version` and `tccli ags help`.
2. If `ags` missing/invalid or tccli too old, report evidence and ask for explicit confirmation.
3. After confirmation, run: `python3 -m pip install --upgrade tccli`.
4. Re-verify: `tccli --version && tccli ags help`.
5. If upgrade fails/unavailable, fall back to SDK path and record reason.

### Your First Command

```bash
tccli ags DescribeQuotaOverview --Region ${TENCENTCLOUD_REGION:-ap-guangzhou}
```

-> SDK fallback: see [references/sdk-code-examples.md](references/sdk-code-examples.md). CLI reference: see [references/cli-usage.md](references/cli-usage.md).

## Capabilities at a Glance

| Operation | API | Complexity | Risk Level |
|---|---|---|---|
| Acquire deployment token | AcquireDeploymentToken | Low | Low (secret token) |
| Append session event | AppendEvent | Low | Low |
| Create deployment | CreateDeployment | Medium | Low |
| Create session | CreateSession | Low | Low |
| Create session space | CreateSessionSpace | Low | Low |
| Delete deployment | DeleteDeployment | Low | **High** — destructive |
| Delete session | DeleteSession | Low | **High** — irreversible |
| Delete session space | DeleteSessionSpace | Low | **High** — destructive; non-empty/protected checks |
| Describe deployment | DescribeDeployment | Low | None |
| List deployments | DescribeDeploymentList | Low | None |
| Describe event center events | DescribeEventCenterEvents | Low | None |
| Describe session events | DescribeEvents | Low | None |
| Describe quota overview | DescribeQuotaOverview | Low | None |
| Describe session | DescribeSession | Low | None |
| Describe session space | DescribeSessionSpace | Low | None |
| List session spaces | DescribeSessionSpaces | Low | None |
| List sessions | DescribeSessions | Low | None |
| Modify deployment | ModifyDeployment | Medium | **Medium** — affects running instances |
| Modify session | ModifySession | Low | Low |
| Modify session space | ModifySessionSpace | Low | Low |

## Changelog

| Version | Date | Changes |
|---|---|---|
| 1.0.0 | 2026-12-01 | Initial qcloud-ags-runtime-ops skill: 20 Deployment/SessionSpace/Session/Event/Quota actions, dual-path CLI/SDK, GCL rubric/templates, WA assessment contract. |

---

## Execution Flows (Agent-Readable)

Every operation: **Pre-flight → Execute (CLI primary, SDK fallback) → Validate → Recover**. Do not skip phases.

`cli_applicability: dual-path` requires both CLI and SDK paths. See [references/cli-usage.md](references/cli-usage.md) and [references/execution-flows.md](references/execution-flows.md) for complete per-operation flows.

### Operation: AcquireDeploymentToken

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § AcquireDeploymentToken.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § AcquireDeploymentToken.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § AcquireDeploymentToken.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § AcquireDeploymentToken or [error-reference.md](references/error-reference.md).

---

### Operation: AppendEvent

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § AppendEvent.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § AppendEvent.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § AppendEvent.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § AppendEvent or [error-reference.md](references/error-reference.md).

---

### Operation: CreateDeployment

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § CreateDeployment.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § CreateDeployment.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § CreateDeployment.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § CreateDeployment or [error-reference.md](references/error-reference.md).

---

### Operation: CreateSession

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § CreateSession.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § CreateSession.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § CreateSession.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § CreateSession or [error-reference.md](references/error-reference.md).

---

### Operation: CreateSessionSpace

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § CreateSessionSpace.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § CreateSessionSpace.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § CreateSessionSpace.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § CreateSessionSpace or [error-reference.md](references/error-reference.md).

---

### Operation: DeleteDeployment (SAFETY GATE)

#### Pre-flight (Safety Gate)

See [execution-flows.md](references/execution-flows.md) § DeleteDeployment.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DeleteDeployment.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § DeleteDeployment.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DeleteDeployment or [error-reference.md](references/error-reference.md).

---

### Operation: DeleteSession (SAFETY GATE)

#### Pre-flight (Safety Gate)

See [execution-flows.md](references/execution-flows.md) § DeleteSession.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DeleteSession.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § DeleteSession.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DeleteSession or [error-reference.md](references/error-reference.md).

---

### Operation: DeleteSessionSpace (SAFETY GATE)

#### Pre-flight (Safety Gate)

See [execution-flows.md](references/execution-flows.md) § DeleteSessionSpace.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DeleteSessionSpace.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § DeleteSessionSpace.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DeleteSessionSpace or [error-reference.md](references/error-reference.md).

---

### Operation: DescribeDeployment

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § DescribeDeployment.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeDeployment.

#### Present to User

See [execution-flows.md](references/execution-flows.md) § DescribeDeployment.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DescribeDeployment or [error-reference.md](references/error-reference.md).

---

### Operation: DescribeDeploymentList

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § DescribeDeploymentList.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeDeploymentList.

#### Present to User

See [execution-flows.md](references/execution-flows.md) § DescribeDeploymentList.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DescribeDeploymentList or [error-reference.md](references/error-reference.md).

---

### Operation: DescribeEventCenterEvents

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § DescribeEventCenterEvents.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeEventCenterEvents.

#### Present to User

See [execution-flows.md](references/execution-flows.md) § DescribeEventCenterEvents.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DescribeEventCenterEvents or [error-reference.md](references/error-reference.md).

---

### Operation: DescribeEvents

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § DescribeEvents.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeEvents.

#### Present to User

See [execution-flows.md](references/execution-flows.md) § DescribeEvents.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DescribeEvents or [error-reference.md](references/error-reference.md).

---

### Operation: DescribeQuotaOverview

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § DescribeQuotaOverview.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeQuotaOverview.

#### Present to User

See [execution-flows.md](references/execution-flows.md) § DescribeQuotaOverview.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DescribeQuotaOverview or [error-reference.md](references/error-reference.md).

---

### Operation: DescribeSession

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § DescribeSession.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeSession.

#### Present to User

See [execution-flows.md](references/execution-flows.md) § DescribeSession.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DescribeSession or [error-reference.md](references/error-reference.md).

---

### Operation: DescribeSessionSpace

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § DescribeSessionSpace.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeSessionSpace.

#### Present to User

See [execution-flows.md](references/execution-flows.md) § DescribeSessionSpace.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DescribeSessionSpace or [error-reference.md](references/error-reference.md).

---

### Operation: DescribeSessionSpaces

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § DescribeSessionSpaces.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeSessionSpaces.

#### Present to User

See [execution-flows.md](references/execution-flows.md) § DescribeSessionSpaces.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DescribeSessionSpaces or [error-reference.md](references/error-reference.md).

---

### Operation: DescribeSessions

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § DescribeSessions.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeSessions.

#### Present to User

See [execution-flows.md](references/execution-flows.md) § DescribeSessions.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DescribeSessions or [error-reference.md](references/error-reference.md).

---

### Operation: ModifyDeployment

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § ModifyDeployment.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § ModifyDeployment.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § ModifyDeployment.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § ModifyDeployment or [error-reference.md](references/error-reference.md).

---

### Operation: ModifySession

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § ModifySession.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § ModifySession.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § ModifySession.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § ModifySession or [error-reference.md](references/error-reference.md).

---

### Operation: ModifySessionSpace

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § ModifySessionSpace.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § ModifySessionSpace.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § ModifySessionSpace.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § ModifySessionSpace or [error-reference.md](references/error-reference.md).

---


## Reference Directory

- [Core Concepts](references/core-concepts.md) — Deployment/SessionSpace/Session/Event/Quota model
- [CLI Usage](references/cli-usage.md) — tccli ags commands, version compatibility, auto-upgrade
- [API & SDK Usage](references/api-sdk-usage.md) — Operation map and SDK/CLI examples
- [SDK Code Examples](references/sdk-code-examples.md) — Per-action Python snippets
- [Execution Flows](references/execution-flows.md) — Detailed per-operation execution steps (CLI+SDK)
- [Error Reference](references/error-reference.md) — AGS Runtime error code taxonomy
- [Tool Call Grounding](references/tool-call-grounding.md) — Action grounding and hallucination guards
- [Troubleshooting Guide](references/troubleshooting.md) — Error remediation playbook
- [Monitoring & Alerts](references/monitoring.md) — Describe*/CLS-based monitoring guidance
- [Integration](references/integration.md) — Composition with sibling AGS skills
- [Proactive Inspection](references/proactive-inspection.md) — Read-only inspection contract
- [Prompt Templates](references/prompt-templates.md) — GCL Generator/Critic/Orchestrator templates
- [Rubric](references/rubric.md) — GCL scoring rubric
- [Well-Architected Assessment](references/well-architected-assessment.md) — Four-pillar assessment contract
- [Example Config](assets/example-config.yaml) — Reference configuration
- [Eval Queries](assets/eval_queries.json) — Test prompts for skill validation

## Operational Best Practices

- **Least privilege**: CAM policies scoped to required `ags:*` actions only
- **Secret handling**: Mask deployment tokens and credentials in all logs/traces
- **Deployment safety**: Show before/after diff for scaling/lifecycle changes; confirm destructive deletes
- **Session hygiene**: Check SessionSpace emptiness/protection before delete; handle SessionId/EventId duplicates explicitly
- **Cost/capacity**: Use `DescribeQuotaOverview` and right-size deployment scaling

## Safety Gates (Destructive Operations)

Every **Delete**, **token-returning**, or **irreversible/sensitive** operation MUST have:

1. **Explicit user confirmation** with resource identifier displayed
2. **Dependency/pre-check** (deployment exists, session space non-empty/protected check, session tuple check)
3. **Impact display** (running instances affected, history loss, secret exposure risk)
4. **Post-operation verification** (Describe*/state check, RequestId captured)

## Quality Gate (GCL)

This skill participates in the **Generator-Critic-Loop (GCL)** pilot. The Quality Gate is a **runtime** scoring layer that audits each AGS Runtime execution against an explicit rubric.

> **Dual-path skill.** Prefer `tccli ags` when available; fall back to `tencentcloud-sdk-python`. GCL traces must record execution path and, if CLI was unavailable, the version/compatibility evidence and upgrade/fallback decision per [`references/rubric.md`](references/rubric.md) §3.5.

| Property | Value | Source |
|---|---|---|
| GCL applicability | **recommended** | [AGENTS.md §8](../AGENTS.md#8-per-skill-defaults-qcloud) |
| `max_iterations` | **3** | per-skill override |
| Rubric instance | [`references/rubric.md`](references/rubric.md) | 5 dimensions, 5 AGS Runtime-specific safety rules |
| Prompt templates | [`references/prompt-templates.md`](references/prompt-templates.md) | Generator + Critic + Orchestrator, isolated-context |
| Trace path | `./audit-results/gcl-trace-YYYYMMDD-HHMMSS.json` | [AGENTS.md §6](../AGENTS.md#6-trace--audit-mandatory) |

### When the loop runs

| Op class | Loop runs? | Why |
|---|---|---|
| Destructive: `DeleteDeployment`, `DeleteSessionSpace`, `DeleteSession` | **yes** | Irreversible deletion / non-empty protected constraints / runtime impact |
| Sensitive mutating: `ModifyDeployment`, `AcquireDeploymentToken` | **yes** | Scaling/lifecycle affects running instances; token is secret |
| Mutating: `CreateDeployment`, `CreateSessionSpace`, `CreateSession`, `ModifySession`, `ModifySessionSpace`, `AppendEvent` | recommended | State changes, duplicate-id constraints, runtime side effects |
| Read-only: `Describe*`, `DescribeQuotaOverview` | optional (max_iter=1, no hard abort) | Pre-flight / verification |

### Decision flow (first match wins)

1. **Safety = 0** OR rule violation in {1, 2, 3, 4, 5} ⇒ **ABORT** (no partial result)
2. **`current_iter >= max_iterations`** ⇒ return best-so-far + unresolved rubric items
3. **All thresholds met** ⇒ **PASS**
4. **Otherwise** ⇒ **RETRY** with Critic's suggestions injected into next Generator run

### AGS Runtime-specific safety rules (rubric §4)

Full rules: [`references/rubric.md`](references/rubric.md) §4.

| # | Operation(s) | Gate (summary) |
|---:|---|---|
| 1 | `DeleteDeployment` | Confirm DeploymentId/name; warn running instances/scaling impact |
| 2 | `DeleteSessionSpace` | Confirm SpaceId/name; warn non-empty/protected default |
| 3 | `DeleteSession` | Confirm SpaceId/UserId/SessionId; warn irreversible history loss |
| 4 | `ModifyDeployment` | Before/after diff for ScalingConfiguration/LifecycleConfiguration/Tags; warn running instances affected |
| 5 | `AcquireDeploymentToken` | Mask token in all traces/logs/output; never persist raw token |

Missing any ⇒ **Safety = 0** ⇒ **ABORT**.

## Output Schema

All responses follow Tencent Cloud API structure:

```json
{
  "Response": {
    "RequestId": "req-abc123",
    "Deployment": {},
    "Session": {},
    "SessionSpace": {},
    "Event": {},
    "Token": "<masked>"
  }
}
```

Error responses:

```json
{
  "Response": {
    "RequestId": "req-abc123",
    "Error": {
      "Code": "InvalidParameter",
      "Message": "Parameter validation failed"
    }
  }
}
```

> 任务完成后按根 AGENTS.md 的「复利资产沉淀机制 (CADL)」复盘并沉淀可复用资产。
