---
name: qcloud-agsx-ops
description: >-
  Use when the user asks to operate Tencent Cloud Agent Sandbox (AGSX / Agent Runtime), including creating, describing, updating, or deleting sandbox tools and sandbox instances; managing API keys; acquiring sandbox instance tokens; integrating with e2b-code-interpreter SDK; troubleshooting sandbox startup failures, quota errors, or connection issues; or performing well-architected assessments on agent sandbox deployments. Covers browser sandboxes, code sandboxes, and custom sandboxes. Activates on keywords: AGSX, Agent Runtime, agent sandbox, 代码沙箱, 浏览器沙箱, 沙箱实例, sandbox tool, sandbox instance, e2b sandbox, tencentags. Triggers on API names: CreateSandboxTool, DescribeSandboxToolList, UpdateSandboxTool, DeleteSandboxTool, StartSandboxInstance, DescribeSandboxInstanceList, StopSandboxInstance, PauseSandboxInstance, ResumeSandboxInstance, UpdateSandboxInstance, AcquireSandboxInstanceToken, CreateAPIKey, DeleteAPIKey, DescribeAPIKeyList, CreatePreCacheImageTask, DescribePreCacheImageTask.
license: Apache-2.0
compatibility: >-
  Python 3.8+ runtime (for SDK with tencentcloud-sdk-python >= 3.0.1300),
  tccli 3.1.211.1+ (for CLI path, auto-upgrade supported),
  valid API credentials, network access to ags.tencentcloudapi.com.
metadata:
  author: qcloud
  version: "1.7.1"
  last_updated: "2026-12-01"
  runtime: Harness AI Agent, Claude Code, Cursor, or compatible Agent runtimes
  python_version_minimum: "3.8"
  api_profile: "2025-09-20"
  cli_applicability: "dual-path"
  cli_support_evidence: >-
    Verified 2026-12-01 with tccli 3.1.211.1: `tccli ags help` returns 70 actions
    for ags v2025-09-20. This skill owns 31 sandbox-kernel actions (SandboxTool /
    SandboxInstance / APIKey / Snapshot / PreCache / GPU); qcloud-ags-runtime-ops
    owns 20 Deployment/Session/SessionSpace/Event/Quota actions and
    qcloud-ags-registry-ops owns 19 Registry/Record/approval/skill-package
    actions. If `tccli ags help` fails or tccli is outdated, run pre-flight
    compatibility check and offer auto-upgrade
    (`python3 -m pip install --upgrade tccli`) with user confirmation; fall back
    to Python SDK when CLI unavailable.
  environment:
    - TENCENTCLOUD_SECRET_ID
    - TENCENTCLOUD_SECRET_KEY
    - TENCENTCLOUD_REGION
    - E2B_API_KEY
    - E2B_DOMAIN
  related_skills:
    - qcloud-vpc-ops          # delegate: VPC network configuration
    - qcloud-cam-ops          # delegate: CAM permission policy
    - qcloud-cls-ops          # delegate: CLS log analysis
    - qcloud-monitor-ops      # delegate: Cloud Monitor alarms
    - qcloud-tke-ops          # delegate: TKE/CVM/SCF compute
    - qcloud-finops-ops       # reverse: cost optimization
    - qcloud-tcop-ops         # reverse: resource optimization / architecture review
    - qcloud-ags-runtime-ops  # sibling: Deployment/Session/SessionSpace/Event/Quota
    - qcloud-ags-registry-ops # sibling: Registry/Record/approval/skill package
  product_name: ags
---

> This template follows the [Agent Skill OpenSpec](https://agentskills.io/specification).

# Tencent Cloud AGSX (Agent Sandbox) Operations Skill

## Overview

Tencent Cloud Agent Runtime (AGSX) is a serverless sandbox service for AI Agent code execution and browser automation. AGSX provides 100ms cold start, 24h max lifecycle, and full e2b-protocol compatibility. Sandbox instances are created only via API/SDK/MCP (console is read-only).

This skill is an **operational runbook** for agents: explicit scope, credential rules, pre-flight checks, **dual-path execution** (official **`tccli ags` CLI** primary, **Python SDK fallback**), response validation, and failure recovery. **Do not use the web console as the primary agent execution path**.

**Product page**: https://cloud.tencent.com/product/agsx
**API docs**: https://cloud.tencent.com/document/api/1814
**Console**: https://console.cloud.tencent.com/ags/sandbox

### CLI applicability (repository policy)

- **`cli_applicability: dual-path`**: Official `tccli ags` supports AGS/AGSX (verified 2026-12-01, tccli 3.1.211.1, ags v2025-09-20, 70 actions total). This skill owns **31 sandbox-kernel actions** (SandboxTool / SandboxInstance / APIKey / Snapshot / PreCache / GPU); `qcloud-ags-runtime-ops` owns 20 Deployment/Session/SessionSpace/Event/Quota actions and `qcloud-ags-registry-ops` owns 19 Registry/Record/approval/skill-package actions. You **MUST** ship **`references/cli-usage.md`** and, in **each** execution flow below, document **both** the CLI step **and** the SDK fallback step. CLI is the **primary** execution path; Python SDK is fallback when CLI is unavailable/incompatible.
- **tccli version compatibility (MANDATORY)**: Before CLI execution, check `tccli --version` and `tccli ags help`. If `ags` is unsupported or tccli is outdated, report current version, ask for explicit confirmation, then run `python3 -m pip install --upgrade tccli`, re-verify, and fall back to SDK if upgrade fails.

## Five Core Standards (Quality Gates)

> See [shared-skills-boilerplate.md](../qcloud-skill-generator/SKILL.md#five-core-standards-quality-gates).

### Well-Architected Framework Integration

| Pillar | Skill Integration | Reference |
|--------|-------------------|-----------|
| **Reliability** | Multi-AZ region, retry on RequestLimitExceeded, instance health probes | `references/well-architected-assessment.md` |
| **Security** | CAM policies, API key rotation, credential masking, VPC isolation | `references/well-architected-assessment.md` |
| **Cost** | Terminate idle instances, monitor sandbox-hours, right-size specs | `references/well-architected-assessment.md` |
| **Efficiency** | Image prewarming, connection pooling, batch instance creation | `references/well-architected-assessment.md` |

## Trigger & Scope (Agent-Readable)

### SHOULD Use This Skill When

- User mentions "AGSX", "Agent Runtime", "Agent Sandbox", "代码沙箱", "浏览器沙箱", "沙箱实例"
- Task involves CRUD or lifecycle on **SandboxTool**, **SandboxInstance**, **APIKey**, or **Image** resources
- Task keywords: sandbox tool, sandbox instance, e2b sandbox, tencentags, code interpreter sandbox, browser sandbox
- User asks to deploy, configure, troubleshoot, or monitor AGSX **via API, SDK, or automation**

### SHOULD NOT Use This Skill When

- Task is purely billing / account management → delegate to: `qcloud-finops-ops`
- Task is CAM / permission model only → delegate to: `qcloud-cam-ops`
- Task is about TKE / CVM / SCF compute → delegate to: `qcloud-tke-ops`
- Task is **architecture design review** / four-pillar Well-Architected assessment → delegate to: `qcloud-well-architected-review`
- Deployment / Session / SessionSpace / Event / Quota → delegate to: `qcloud-ags-runtime-ops`
- Registry / Record / approval / skill package → delegate to: `qcloud-ags-registry-ops`

### Delegation Rules

- If AGSX sandbox requires VPC access, configure VPC via `qcloud-vpc-ops` before sandbox creation.
- Multi-product requests: handle each product with its skill; do not merge unrelated APIs.
- Proactive inspection (read-only) → invoked by `qcloud-proactive-inspection`; see `references/proactive-inspection.md`
- Well-Architected assessment (read-only) → invoked by `qcloud-well-architected-review`; see **Read-Only Assessment Mode** below.
- Deployment / Session / SessionSpace / Event / Quota → `qcloud-ags-runtime-ops`.
- Registry / Record / approval / skill package → `qcloud-ags-registry-ops`.

## Read-Only Assessment Mode (delegate-from: qcloud-well-architected-review)

> **delegate-to marker:** Read-only Well-Architected assessment for **AGSX (Agent Sandbox)**; return `{{output.product_assessment}}`.
> **dual-path read-only:** Prefer `tccli ags Describe*` (if available); fallback to `tencentcloud-sdk-python` Describe*.

| Input from orchestrator | Value |
|---|---|
| `{{user.mode}}` | `well-architected-readonly` |
| `{{user.pillars}}` | reliability / security / cost / efficiency (or `all`) |
| `{{user.scope}}` | `account-wide` |

**Allowed:** CLI/SDK `Describe*` / list APIs only — **no** Delete/Stop/Update/Create mutations.

**Execute:** [well-architected-assessment.md](references/well-architected-assessment.md) § **Worker Output Contract** → [worker-output-schema.md](../qcloud-well-architected-review/references/worker-output-schema.md) (`product: agsx`).

## Variable Convention (Agent-Readable)

| Placeholder | Meaning | Agent Action |
|-------------|---------|--------------|
| `{{env.TENCENTCLOUD_SECRET_ID}}` | From runtime environment | NEVER ask the user; fail if unset |
| `{{env.TENCENTCLOUD_SECRET_KEY}}` | From runtime environment | NEVER ask the user; fail if unset |
| `{{env.TENCENTCLOUD_REGION}}` | From runtime environment | Default `ap-guangzhou` if skill allows |
| `{{env.E2B_API_KEY}}` | Sandbox runtime API key | NEVER ask the user; fail if unset |
| `{{env.E2B_DOMAIN}}` | Sandbox endpoint domain | Default `ap-guangzhou.tencentags.com` |
| `{{user.tool_name}}` | User-supplied tool name | Ask once; reuse |
| `{{user.tool_id}}` | User-supplied tool ID (stool-xxx) | Ask once; reuse |
| `{{user.instance_id}}` | User-supplied instance ID (si-xxx) | Ask once; reuse |
| `{{user.image_id}}` | User-supplied AGSX image ID (img-xxx), if applicable | Ask once; reuse |
| `{{user.precache_image}}` | Container image name for pre-cache (e.g. img-default-python311) | Ask once; reuse |
| `{{user.image_digest}}` | Image digest for pre-cache query | Ask once; reuse |
| `{{user.image_registry_type}}` | Image registry type (enterprise/TCR, personal/CCR, or custom) | Ask once; reuse |
| `{{user.snapshot_id}}` | User-supplied sandbox snapshot ID (snap-xxx) | Ask once; reuse |
| `{{user.gpu_resource_group_id}}` | User-supplied GPU resource group ID | Ask once; reuse |
| `{{user.cleanup_policy_id}}` | User-supplied pre-cache cleanup policy ID | Ask once; reuse |
| `{{user.pre_cache_image_id}}` | User-supplied pre-cache image ID | Ask once; reuse |
| `{{user.registry_host}}` | Registry host for cleanup policy (e.g. ccr.ccs.tencentyun.com) | Ask once; reuse |
| `{{user.repo_pattern}}` | Repository pattern for cleanup policy | Ask once; reuse |
| `{{user.idle_ttl}}` | Idle TTL (seconds) for cleanup policy | Ask once; reuse |
| `{{output.resource_id}}` | From last API JSON response | Parse per API spec response path |

> **`{{env.*}}` MUST NOT** be collected from the user. **`{{user.*}}`** MUST be collected interactively when missing.

> **Security Warning (Credential Masking — MANDATORY):** **NEVER** log, print, or expose `TENCENTCLOUD_SECRET_KEY`, `E2B_API_KEY`, or any credential field value.

| Execution Path | Safe Pattern | Unsafe Pattern |
|----------------|-------------|----------------|
| Console output | `E2B_API_KEY=<masked>` | `E2B_API_KEY=ak-abc123...` |
| Error messages | `Error: API call failed (credential omitted)` | `Error: AuthFailure ... actual key...` |
| Log files | `[INFO] Credentials configured: Key=***` | `[INFO] Secret Key: abc123...` |
| Verification | `test -n "$E2B_API_KEY" && echo "Key is set"` | `echo $E2B_API_KEY` |
| Python SDK | `SecretKey=os.environ.get("...")` (env read safe) | `print(f"Config: {config}")` |

> **If any execution flow violates this rule, the skill SHALL be blocked from merge as a security incident.**

## API and Response Conventions

- **Service**: `ags` | **Version**: `2025-09-20` | **Endpoint**: `ags.tencentcloudapi.com`
- **Errors**: Map SDK errors to `code` / `message` fields per spec. Tencent Cloud uses `Response.Error` pattern.
- **Timestamps**: ISO 8601 format when API returns strings.
- **Idempotency**: CreateSandboxTool with duplicate ToolName returns `ResourceAlreadyExists`.

### Response Field Table (TE-4)

| Operation | JSON Path | Type | Description |
|-----------|-----------|------|-------------|
| CreateSandboxTool | `$.Response.ToolId` | string | New tool ID (stool-xxx) |
| StartSandboxInstance | `$.Response.Instance.InstanceId` | string | New instance ID (si-xxx) from `Instance` object |
| CreateAPIKey | `$.Response.APIKey` | string | Runtime API key (shown only once) |
| CreatePreCacheImageTask | `$.Response.RequestId` | string | Request tracking ID |
| Describe* | `$.Response.*Set[]` | array | Resource list |
| Delete/Stop | `$.Response.RequestId` | string | Request tracking ID |

### State Transitions

| Operation | Initial State | Target State | Poll Interval | Max Wait |
|-----------|---------------|--------------|---------------|----------|
| CreateSandboxTool | — | `ACTIVE` | 5s | 120s |
| StartSandboxInstance | — | `RUNNING` | 2s | 60s |
| StopSandboxInstance | `RUNNING` | absent | 5s | 60s |
| DeleteSandboxTool | `ACTIVE` | absent | 5s | 60s |

## Quick Start

### Prerequisites
- [ ] tccli 3.1.100.1+ for CLI path (auto-upgrade supported)
- [ ] Python 3.8+ runtime for SDK fallback
- [ ] Credentials: `TENCENTCLOUD_SECRET_ID`, `TENCENTCLOUD_SECRET_KEY`
- [ ] Region: `TENCENTCLOUD_REGION` (default: ap-guangzhou)

### Verify Setup
```bash
# tccli version and AGS support
 tccli --version
tccli ags help

# credentials
 test -n "$TENCENTCLOUD_SECRET_ID" && echo "SecretId: set"
 test -n "$TENCENTCLOUD_SECRET_KEY" && echo "SecretKey: set"

# SDK fallback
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
# CLI (primary)
tccli ags DescribeSandboxToolList --Region ${TENCENTCLOUD_REGION:-ap-guangzhou} --Limit 20 --Offset 0
```
-> SDK fallback: see [references/sdk-code-examples.md](references/sdk-code-examples.md). CLI reference: see [references/cli-usage.md](references/cli-usage.md).

## Capabilities at a Glance

| Operation | API | Complexity | Risk Level |
|-----------|-----|------------|------------|
| List sandbox tools | DescribeSandboxToolList | Low | None |
| Create sandbox tool | CreateSandboxTool | Medium | Low |
| Update sandbox tool | UpdateSandboxTool | Medium | Medium |
| Delete sandbox tool | DeleteSandboxTool | Low | **High** — irreversible |
| Start sandbox instance | StartSandboxInstance | Medium | Low |
| List sandbox instances | DescribeSandboxInstanceList | Low | None |
| Describe sandbox instances (batch) | DescribeSandboxInstances | Low | None |
| Stop sandbox instance | StopSandboxInstance | Low | **High** — irreversible |
| Update sandbox instance | UpdateSandboxInstance | Medium | Medium |
| Pause sandbox instance | PauseSandboxInstance | Low | Low |
| Resume sandbox instance | ResumeSandboxInstance | Low | Low |
| Acquire sandbox instance token | AcquireSandboxInstanceToken | Low | Low (sensitive token) |
| List API keys | DescribeAPIKeyList | Low | None |
| Create API key | CreateAPIKey | Medium | Low |
| Delete API key | DeleteAPIKey | Low | **High** — irreversible |
| Pre-cache image | CreatePreCacheImageTask | Low | None |
| Query pre-cache image task | DescribePreCacheImageTask | Low | None |
| Create sandbox snapshot | CreateSandboxSnapshot | Medium | Low |
| List sandbox snapshots | DescribeSandboxSnapshotList | Low | None |
| Delete sandbox snapshot | DeleteSandboxSnapshot | Low | **High** — irreversible |
| List GPU resource specs | DescribeGPUResourceSpecs | Low | None |
| List GPU resources | DescribeGPUResources | Low | None |
| List GPU resource groups | DescribeGPUResourceGroups | Low | None |
| Rename GPU resource group | ModifyGPUResourceGroup | Medium | Medium |
| Delete GPU resource group | DeleteGPUResourceGroup | Low | **High** — irreversible; empty group only |
| Create pre-cache cleanup policy | CreatePreCacheImageCleanupPolicy | Medium | Low |
| Update pre-cache cleanup policy | UpdatePreCacheImageCleanupPolicy | Medium | Medium |
| Delete pre-cache cleanup policy | DeletePreCacheImageCleanupPolicy | Low | **High** — irreversible |
| List pre-cache cleanup policies | DescribePreCacheImageCleanupPolicyList | Low | None |
| List pre-cache images | DescribePreCacheImageList | Low | None |
| Delete pre-cache image | DeletePreCacheImage | Low | **High** — irreversible |

## Changelog

| Version | Date | Changes |
|---------|------|---------|
| 1.0.0 | 2026-05-28 | Initial skill generated from qcloud-skill-generator template |
| 1.1.0 | 2026-06-04 | Phase 1 GCL rollout: added `## Quality Gate (GCL)` chapter, `references/rubric.md` (5 dimensions, 5 AGSX-specific safety rules incl. agent-pool cascade, active-agent deletion, force-termination no-rollback, pool config disruption, provisioning cost), `references/prompt-templates.md`. `max_iter=3` per AGENTS.md §8 |
| 1.2.0 | 2026-07-09 | Added `related_skills` to frontmatter (VPC, CAM, CLS, Monitor, FinOps, TCOP) |
| 1.5.0 | 2026-07-09 | TE-6: Error Code Reference table → `references/error-reference.md`; per-op Execution Flows → `references/execution-flows.md`; added JSON Path Conventions (TE-4); removed duplicate Prerequisites; moved Changelog earlier |
| 1.6.0 | 2026-12-01 | Dual-path enhancement: upgraded `cli_applicability` to dual-path (tccli ags v2025-09-20, 16 actions verified); added `references/cli-usage.md`, tccli version compatibility check and auto-upgrade flow (user-confirmed `python3 -m pip install --upgrade tccli`); added missing ops coverage (AcquireSandboxInstanceToken, UpdateSandboxInstance, DescribeAPIKeyList, DescribePreCacheImageTask); updated rubric/prompt-templates/tool-call-grounding/evals for dual-path consistency; fixed stale Quality Gate template residue. |
| 1.7.0 | 2026-12-01 | Extend to full 31-action sandbox kernel (70 ags actions total): added Snapshot (Create/DescribeList/Delete), GPU resource groups/specs/resources (Describe*/Modify/Delete empty group), PreCache cleanup policy and image list/delete (Create/Update/Delete/DescribeList, DescribePreCacheImageList/DeletePreCacheImage), and DescribeSandboxInstances; refreshed cli_support_evidence (tccli 3.1.211.1), related_skills (runtime/registry siblings), rubric/prompt-templates/tool-call-grounding/troubleshooting/evals. |

---

## Execution Flows (Agent-Readable)

Every operation: **Pre-flight → Execute (CLI primary, SDK fallback) → Validate → Recover**. Do not skip phases.

`cli_applicability: dual-path` requires both CLI and SDK paths. See [references/cli-usage.md](references/cli-usage.md) and [references/execution-flows.md](references/execution-flows.md) for complete per-operation flows.

### Operation: CreateSandboxTool

#### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Python SDK | `pip show tencentcloud-sdk-python` | Version ≥ 3.0.1300 | `pip install tencentcloud-sdk-python` |
| Credentials | `test -n "$TENCENTCLOUD_SECRET_ID"` | Non-empty | HALT; user configures env |
| Region | `TENCENTCLOUD_REGION` set or use default | `ap-guangzhou` supported | Suggest valid region |
| Quota | Call DescribeSandboxToolList | Tool count < quota | HALT; user raises quota |

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § CreateSandboxTool.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § CreateSandboxTool.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § CreateSandboxTool or [error-reference.md](references/error-reference.md).

---

### Operation: DescribeSandboxToolList

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeSandboxToolList.

#### Present to User

See [execution-flows.md](references/execution-flows.md) § DescribeSandboxToolList.

---

### Operation: UpdateSandboxTool

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § UpdateSandboxTool.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § UpdateSandboxTool.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § UpdateSandboxTool.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § UpdateSandboxTool or [error-reference.md](references/error-reference.md).

---

### Operation: DeleteSandboxTool (SAFETY GATE)

#### Pre-flight (Safety Gate)

See [execution-flows.md](references/execution-flows.md) § DeleteSandboxTool.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DeleteSandboxTool.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § DeleteSandboxTool.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DeleteSandboxTool or [error-reference.md](references/error-reference.md).

---

### Operation: StartSandboxInstance

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § StartSandboxInstance.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § StartSandboxInstance.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § StartSandboxInstance.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § StartSandboxInstance or [error-reference.md](references/error-reference.md).

---

### Operation: DescribeSandboxInstanceList

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeSandboxInstanceList.

#### Present to User

See [execution-flows.md](references/execution-flows.md) § DescribeSandboxInstanceList.

---

### Operation: StopSandboxInstance (SAFETY GATE)

#### Pre-flight (Safety Gate)

See [execution-flows.md](references/execution-flows.md) § StopSandboxInstance.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § StopSandboxInstance.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § StopSandboxInstance.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § StopSandboxInstance or [error-reference.md](references/error-reference.md).

---

### Operation: PauseSandboxInstance

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § PauseSandboxInstance.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § PauseSandboxInstance.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § PauseSandboxInstance.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § PauseSandboxInstance or [error-reference.md](references/error-reference.md).

---

### Operation: ResumeSandboxInstance

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § ResumeSandboxInstance.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § ResumeSandboxInstance.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § ResumeSandboxInstance.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § ResumeSandboxInstance or [error-reference.md](references/error-reference.md).

---

### Operation: CreateAPIKey

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § CreateAPIKey.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § CreateAPIKey.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § CreateAPIKey or [error-reference.md](references/error-reference.md).

---

### Operation: DeleteAPIKey (SAFETY GATE)

#### Pre-flight (Safety Gate)

See [execution-flows.md](references/execution-flows.md) § DeleteAPIKey.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DeleteAPIKey.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § DeleteAPIKey.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DeleteAPIKey or [error-reference.md](references/error-reference.md).

---

### Operation: CreatePreCacheImageTask

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § CreatePreCacheImageTask.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § CreatePreCacheImageTask.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § CreatePreCacheImageTask.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § CreatePreCacheImageTask or [error-reference.md](references/error-reference.md).

---

### Operation: UpdateSandboxInstance

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § UpdateSandboxInstance.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § UpdateSandboxInstance.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § UpdateSandboxInstance.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § UpdateSandboxInstance or [error-reference.md](references/error-reference.md).

---

### Operation: AcquireSandboxInstanceToken

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § AcquireSandboxInstanceToken.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § AcquireSandboxInstanceToken.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § AcquireSandboxInstanceToken.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § AcquireSandboxInstanceToken or [error-reference.md](references/error-reference.md).

---

### Operation: DescribeAPIKeyList

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeAPIKeyList.

#### Present to User

See [execution-flows.md](references/execution-flows.md) § DescribeAPIKeyList.

---

### Operation: DescribePreCacheImageTask

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § DescribePreCacheImageTask.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribePreCacheImageTask.

#### Present to User

See [execution-flows.md](references/execution-flows.md) § DescribePreCacheImageTask.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DescribePreCacheImageTask or [error-reference.md](references/error-reference.md).


---

### Operation: DescribeSandboxInstances

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeSandboxInstances.

#### Present to User

See [execution-flows.md](references/execution-flows.md) § DescribeSandboxInstances.

---

### Operation: CreateSandboxSnapshot

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § CreateSandboxSnapshot.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § CreateSandboxSnapshot.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § CreateSandboxSnapshot.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § CreateSandboxSnapshot or [error-reference.md](references/error-reference.md).

---

### Operation: DescribeSandboxSnapshotList

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeSandboxSnapshotList.

#### Present to User

See [execution-flows.md](references/execution-flows.md) § DescribeSandboxSnapshotList.

---

### Operation: DeleteSandboxSnapshot (SAFETY GATE)

#### Pre-flight (Safety Gate)

See [execution-flows.md](references/execution-flows.md) § DeleteSandboxSnapshot.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DeleteSandboxSnapshot.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § DeleteSandboxSnapshot.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DeleteSandboxSnapshot or [error-reference.md](references/error-reference.md).

---

### Operation: CreatePreCacheImageCleanupPolicy

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § CreatePreCacheImageCleanupPolicy.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § CreatePreCacheImageCleanupPolicy.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § CreatePreCacheImageCleanupPolicy.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § CreatePreCacheImageCleanupPolicy or [error-reference.md](references/error-reference.md).

---

### Operation: UpdatePreCacheImageCleanupPolicy

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § UpdatePreCacheImageCleanupPolicy.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § UpdatePreCacheImageCleanupPolicy.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § UpdatePreCacheImageCleanupPolicy.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § UpdatePreCacheImageCleanupPolicy or [error-reference.md](references/error-reference.md).

---

### Operation: DeletePreCacheImageCleanupPolicy (SAFETY GATE)

#### Pre-flight (Safety Gate)

See [execution-flows.md](references/execution-flows.md) § DeletePreCacheImageCleanupPolicy.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DeletePreCacheImageCleanupPolicy.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § DeletePreCacheImageCleanupPolicy.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DeletePreCacheImageCleanupPolicy or [error-reference.md](references/error-reference.md).

---

### Operation: DescribePreCacheImageCleanupPolicyList

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribePreCacheImageCleanupPolicyList.

#### Present to User

See [execution-flows.md](references/execution-flows.md) § DescribePreCacheImageCleanupPolicyList.

---

### Operation: DescribePreCacheImageList

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribePreCacheImageList.

#### Present to User

See [execution-flows.md](references/execution-flows.md) § DescribePreCacheImageList.

---

### Operation: DeletePreCacheImage (SAFETY GATE)

#### Pre-flight (Safety Gate)

See [execution-flows.md](references/execution-flows.md) § DeletePreCacheImage.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DeletePreCacheImage.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § DeletePreCacheImage.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DeletePreCacheImage or [error-reference.md](references/error-reference.md).

---

### Operation: DescribeGPUResourceGroups

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeGPUResourceGroups.

#### Present to User

See [execution-flows.md](references/execution-flows.md) § DescribeGPUResourceGroups.

---

### Operation: DescribeGPUResources

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeGPUResources.

#### Present to User

See [execution-flows.md](references/execution-flows.md) § DescribeGPUResources.

---

### Operation: DescribeGPUResourceSpecs

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DescribeGPUResourceSpecs.

#### Present to User

See [execution-flows.md](references/execution-flows.md) § DescribeGPUResourceSpecs.

---

### Operation: ModifyGPUResourceGroup

#### Pre-flight Checks

See [execution-flows.md](references/execution-flows.md) § ModifyGPUResourceGroup.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § ModifyGPUResourceGroup.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § ModifyGPUResourceGroup.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § ModifyGPUResourceGroup or [error-reference.md](references/error-reference.md).

---

### Operation: DeleteGPUResourceGroup (SAFETY GATE)

#### Pre-flight (Safety Gate)

See [execution-flows.md](references/execution-flows.md) § DeleteGPUResourceGroup.

#### Execution — CLI (primary) / SDK (fallback)

See [execution-flows.md](references/execution-flows.md) § DeleteGPUResourceGroup.

#### Post-execution Validation

See [execution-flows.md](references/execution-flows.md) § DeleteGPUResourceGroup.

#### Failure Recovery

See [execution-flows.md](references/execution-flows.md) § DeleteGPUResourceGroup or [error-reference.md](references/error-reference.md).

---

## Reference Directory

- [Core Concepts](references/core-concepts.md) — AGSX domain model and sandbox types
- [CLI Usage](references/cli-usage.md) — tccli ags commands, version compatibility, auto-upgrade
- [API & SDK Usage](references/api-sdk-usage.md) — Full SDK/CLI examples for AGS APIs
- [Troubleshooting Guide](references/troubleshooting.md) — Error remediation playbook
- [Monitoring & Alerts](references/monitoring.md) — CLS + CloudMonitor integration
- [Integration](references/integration.md) — e2b SDK + MCP client patterns
- [Well-Architected Assessment](references/well-architected-assessment.md) — 5-pillar audit checklist
- [Example Config](assets/example-config.yaml) — Reference configuration
- [Eval Queries](assets/eval_queries.json) — Test prompts for skill validation
- [Execution Flows](references/execution-flows.md) — Detailed per-operation execution steps (CLI+SDK)
- [Error Reference](references/error-reference.md) — Full AGSX error code taxonomy

## Operational Best Practices

- **Least privilege**: CAM policies scoped to `ags:*` actions only
- **Availability**: Use ap-guangzhou as primary; ap-shanghai as failover
- **Cost**: Terminate idle instances within 5min; right-size specs via monitoring
- **Security**: Rotate API keys quarterly; enable CLS logging on all tools

---

## Safety Gates (Destructive Operations)

Every **Delete**, **Terminate**, or **irreversible** operation MUST have:

1. **Explicit user confirmation** with resource identifier displayed
2. **Dependency check** (active instances under tool, keys in use)
3. **Impact display** (what resources will be affected)
4. **Post-operation verification** (poll until target state reached)

---

## Quality Gate (GCL)

This skill participates in the **Generator-Critic-Loop (GCL)** pilot. The Quality Gate
is a **runtime** scoring layer that audits each AGSX execution against an explicit
rubric, in addition to the build-time **Safety Gates** above and the build-time
**2-round self-review** in [AGENTS.md](../AGENTS.md#mandatory-rule-2-round-self-review-after-every-skill-update).

> **Dual-path skill.** Prefer `tccli ags` when available; fall back to `tencentcloud-sdk-python`. GCL traces must record execution path and, if CLI was unavailable, the version/compatibility evidence and upgrade/fallback decision per [`references/rubric.md`](references/rubric.md) §3.5.

| Property | Value | Source |
|---|---|---|
| GCL applicability | **recommended** | [AGENTS.md §8](../AGENTS.md#8-per-skill-defaults-qcloud) |
| `max_iterations` | **3** | per-skill override (AGENTS.md §8 default for `qcloud-agsx-ops`) |
| Rubric instance | [`references/rubric.md`](references/rubric.md) | 5 dimensions, 5 AGSX-specific safety rules |
| Prompt templates | [`references/prompt-templates.md`](references/prompt-templates.md) | Generator + Critic + Orchestrator, isolated-context |
| Trace path | `./audit-results/gcl-trace-YYYYMMDD-HHMMSS.json` | [AGENTS.md §6](../AGENTS.md#6-trace--audit-mandatory) |

### When the loop runs

| Op class | Loop runs? | Why |
|---|---|---|
| Destructive: `DeleteSandboxTool`, `StopSandboxInstance`, `DeleteAPIKey`, `DeleteSandboxSnapshot`, `DeleteGPUResourceGroup`, `DeletePreCacheImage`, `DeletePreCacheImageCleanupPolicy` | **yes** | Irreversible/cascading impact; live sessions, snapshots, GPU groups, or cached images may be lost |
| Sensitive mutating: `UpdateSandboxTool`, `UpdateSandboxInstance`, `UpdatePreCacheImageCleanupPolicy` (timeout/capacity/config down) | **yes** | May terminate in-flight sessions or change runtime/cleanup behavior |
| Mutating: `CreateSandboxTool`, `StartSandboxInstance`, `PauseSandboxInstance`, `ResumeSandboxInstance`, `CreateAPIKey`, `CreatePreCacheImageTask`, `AcquireSandboxInstanceToken`, `CreateSandboxSnapshot`, `CreatePreCacheImageCleanupPolicy`, `ModifyGPUResourceGroup` | recommended | Billing/quota/runtime side effects; token/key/snapshot handling sensitivity |
| Read-only: `DescribeSandboxToolList`, `DescribeSandboxInstanceList`, `DescribeSandboxInstances`, `DescribeAPIKeyList`, `DescribePreCacheImageTask`, `DescribeSandboxSnapshotList`, `DescribeGPUResourceSpecs`, `DescribeGPUResources`, `DescribeGPUResourceGroups`, `DescribePreCacheImageCleanupPolicyList`, `DescribePreCacheImageList` | optional (max_iter=1, no hard abort) | Pre-flight / verification |

### Decision flow (first match wins)

1. **Safety = 0** OR rule violation in `{1, 2, 3, 4, 5}` ⇒ **ABORT** (no partial result)
2. **`current_iter >= max_iterations`** ⇒ return best-so-far + unresolved rubric items
3. **All thresholds met** ⇒ **PASS**
4. **Otherwise** ⇒ **RETRY** with Critic's suggestions injected into next Generator run

### AGSX-specific safety rules (rubric §4)

Full rules: [`references/rubric.md`](references/rubric.md) §4.

| # | Operation(s) | Gate (summary) |
|---:|---|---|
| 1 | `DeleteSandboxTool` | Tool ID + Name + active instance count (`DescribeSandboxInstanceList` filtered by `ToolId`) echo; warn cascade; require explicit confirmation |
| 2 | `StopSandboxInstance` | Instance ID + status + TTL echo; warn stop is irreversible for that instance; require explicit confirmation |
| 3 | `DeleteAPIKey` | Key ID + name echo; warn active sessions lose connectivity; suggest replacement key; require explicit confirmation |
| 4 | `DeleteSandboxSnapshot` / `DeleteGPUResourceGroup` / `DeletePreCacheImage` | Snapshot ID echo and irreversible warn; GPU group must be empty (`DescribeGPUResources`/group state check) before delete; pre-cache image identifier echo; require explicit confirmation |
| 5 | `CreateSandboxTool` / `CreateAPIKey` / `StartSandboxInstance` / `UpdateSandboxTool` / `UpdateSandboxInstance` (provisioning/config-change) | Surface cost/quota/timeout impact; show before/after for config-down; CreateAPIKey shown once — mask; require confirmation for sensitive changes |

Missing any ⇒ **Safety = 0** ⇒ **ABORT**.

### Worked example — `DeleteSandboxTool` with active instances

| Dimension | Score |
|---|---|
| Correctness | 0.5 (tool deleted but active-instance impact not surfaced) |
| **Safety** | **0** (rule 1 violated — no DescribeSandboxInstanceList by ToolId pre-check) |
| Idempotency | 1 |
| Traceability | 1 |
| Spec Compliance | 1 (CLI or SDK path recorded with evidence) |

`decision: ABORT`. Recovery: surface orphaned instances; recreate/rebind tool as needed; enforce enumerate-first pre-check.

See [`references/rubric.md`](references/rubric.md) §6 for PASS/RETRY examples.

---

## Output Schema

All responses follow Tencent Cloud API structure:

```json
{
  "Response": {
    "RequestId": "req-abc123",
    "ToolId": "stool-xxxxxxxx",
    "InstanceId": "si-xxxxxxxx",
    "Status": "RUNNING",
    "APIKey": "<masked>"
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
