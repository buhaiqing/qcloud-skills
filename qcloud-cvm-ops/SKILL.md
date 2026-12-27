---
name: qcloud-cvm-ops
description: >-
  Use when the user needs to deploy, configure, troubleshoot, or monitor Tencent
  Cloud CVM (Cloud Virtual Machine) instances, CBS disks, snapshots, and images.
  User mentions CVM, 云服务器, 腾讯云服务器, Tencent Cloud instance, virtual machine,
  cloud server, 服务器, 机器, terminate, custom image, instance type, cpu memory,
  snapshot backup, or describes product-specific scenarios (e.g., instance creation, CPU/memory
  issues, disk expansion, snapshot backup, image management, network configuration,
  SSH access problems, instance migration, performance tuning) even without naming
  the product directly. Not for billing, CAM, VPC-only operations, CLB, or related
  products that have their own ops skills.
license: MIT
compatibility: >-
  Official Tencent Cloud CLI (`tccli`, Python tool, pip installable),
  Python 3.8+ runtime (for SDK fallback with tencentcloud-sdk-python-cvm),
  valid API credentials, network access to Tencent Cloud endpoints.
metadata:
  author: qcloud
  version: "1.4.4"
  last_updated: "2026-12-27"
  runtime: Harness AI Agent, Claude Code, Cursor, or compatible Agent runtimes
  python_version_minimum: "3.8"
  api_profile: "https://cloud.tencent.com/document/api/213"
  cli_applicability: "dual-path"
  cli_support_evidence: >-
    Verified via `tccli cvm help` - CLI exposes RunInstances, DescribeInstances,
    StartInstances, StopInstances, RebootInstances, ModifyInstanceAttribute,
    TerminateInstances, AllocateHosts, DescribeHosts, CreateImage, DescribeImages,
    RunInstancesWithChargeType, InquiryPriceRunInstances, and 50+ more operations.
  environment:
    - TENCENTCLOUD_SECRET_ID
    - TENCENTCLOUD_SECRET_KEY
    - TENCENTCLOUD_REGION
  product_name: cvm
  operation_aliases:
    describe: describe-instances
  param_mapping:
    describe-instance: InstanceIds.0
---

> This template follows the [Agent Skill OpenSpec](https://agentskills.io/specification).

# Tencent Cloud CVM Operations Skill

## Overview

CVM operational runbook: dual-path (`tccli` + Python SDK), explicit pre-flight/validate/recover, web console not an agent path.

## Five Core Standards

> See [shared-boilerplate.md](../qcloud-skill-generator/SKILL.md#five-core-standards-quality-gates).

> Well-Architected pillars: see `references/well-architected-assessment.md`.

- **Token Efficiency (TE-1/TE-3/TE-4)**: API queries over hardcoded tables; error tables <=3 columns; centralized JSON paths.

## Trigger & Scope

**SHOULD:** CVM instance lifecycle (CRUD/start/stop/reboot/terminate), CBS disks (attach/detach/resize), snapshots/images, SSH/migration/performance issues.

**SHOULD NOT:** billing → `qcloud-finops-ops`, CAM → `qcloud-cam-ops`, VPC-only → `qcloud-vpc-ops`, CLB → `qcloud-clb-ops`, DB → `qcloud-cdb-ops`/`qcloud-redis-ops`, WA review → `qcloud-well-architected-review`.

**Delegate:** VPC/SG pre-check via VPC skill before RunInstances; CLB → CLB skill; CBS within CVM scope; snapshots/images within CVM scope; multi-product → per-skill. Read-only WA assessment → see below.

## Read-Only Assessment Mode (delegate-from: qcloud-well-architected-review)

When `{{user.mode}}=well-architected-readonly`: read-only Describe*/GetMonitorData only. Execute [well-architected-assessment.md](references/well-architected-assessment.md) Worker Output Contract; paginate → [worker-output-schema.md](../qcloud-well-architected-review/references/worker-output-schema.md) (`product: cvm`).

## Variable Convention (Agent-Readable)

| Placeholder | Meaning | Agent Action |
|-------------|---------|--------------|
| `{{env.TENCENTCLOUD_SECRET_ID}}` | From runtime environment | NEVER ask the user; fail if unset |
| `{{env.TENCENTCLOUD_SECRET_KEY}}` | From runtime environment | NEVER ask the user; fail if unset |
| `{{env.TENCENTCLOUD_REGION}}` | From runtime environment | Use default `ap-guangzhou` if unset |
| `{{user.zone}}` | User-supplied availability zone | Ask once; reuse (e.g., `ap-guangzhou-3`). Falls back to `{{derived.default_zone}}` if unset. |
| `{{user.instance_type}}` | User-supplied instance type | Ask once; falls back to `{{derived.default_instance_type}}` (e.g., `S5.SMALL1`). |
| `{{user.image_id}}` | User-supplied image ID | Ask once; falls back to `{{derived.default_image_id}}` (first public image). |
| `{{user.instance_name}}` | User-supplied instance name | Ask once; reuse |
| `{{user.instance_id}}` | User-supplied instance ID (ins-xxx) | Ask once; reuse for subsequent ops |
| `{{user.disk_size}}` | User-supplied disk size in GB | Ask once; default 50GB for system disk |
| `{{derived.default_zone}}` | First valid zone from `DescribeZones` (filter: `ZoneState=AVAILABLE`) | Use as default for `{{user.zone}}` when not specified |
| `{{derived.default_instance_type}}` | First instance type from `DescribeZoneInstanceConfigInfos` | Use as default for `{{user.instance_type}}` when not specified |
| `{{derived.default_image_id}}` | First image from `DescribeImages` (filter: `ImageType=PUBLIC,Os=CentOS,Architecture=x86_64`) | Use as default for `{{user.image_id}}` when not specified |
| `{{output.instance_id}}` | From RunInstances response | Parse `$.Response.InstanceIdSet[0]` |
| `{{output.request_id}}` | From any API response | Parse `$.Response.RequestId` for tracking |

> **`{{env.*}}` MUST NOT** be collected from the user. **`{{user.*}}`** MUST be collected interactively when missing (or falls back to `{{derived.*}}`). **`{{derived.*}}`** is NEVER asked — computed via pre-flight API calls. **`{{output.*}}`** is parsed from the immediate prior response.

> **Security Warning (Credential Masking — MANDATORY):** **NEVER** log, print, or expose `TENCENTCLOUD_SECRET_KEY` in any output. Mask all credentials with `***` or `<masked>`. Check existence only: `test -n "$TENCENTCLOUD_SECRET_KEY"` ✅ | `echo $TENCENTCLOUD_SECRET_KEY` ❌

## API Conventions

**API:** https://cloud.tencent.com/document/api/213. **Errors:** `Response.Error.Code`/`Message`. **Timestamps:** ISO 8601. **Idempotency:** `ClientToken` for RunInstances.

### Expected State Transitions

| Operation | Initial → Target | Wait |
|-----------|-----------------|------|
| RunInstances | → `RUNNING` | 5s×60 |
| StartInstances | `STOPPED`→`RUNNING` | 5s×24 |
| StopInstances | `RUNNING`→`STOPPED` | 5s×24 |
| RebootInstances | any→`RUNNING` | 5s×24 |
| TerminateInstances | any→404 | 5s×60 |

## Quick Start

| Env | Setup |
|-----|-------|
| **Cloud Shell** | [Console](https://console.cloud.tencent.com) → Cloud Shell icon. Pre-installed `tccli`/SDK, pre-authenticated, 10GB `/data/`. Limit: 30min idle, 10 sessions, no CI/CD. |
| **Local CLI** | `pip install tccli` + `TENCENTCLOUD_SECRET_ID`/`_KEY`/`_REGION` |
| **Local SDK** | `pip install tencentcloud-sdk-python-cvm` + same credentials |

```bash
# Verify (Cloud Shell or local)
tccli cvm DescribeZones --region "{{env.TENCENTCLOUD_REGION}}" && python3 -c "from tencentcloud.cvm import cvm_client"

# First command
tccli cvm DescribeInstances --region {{env.TENCENTCLOUD_REGION}}
```

**Next:** [Execution Flows](#execution-flows), [CLI Usage](references/cli-usage.md), [Integration](references/integration.md), [Troubleshooting](references/troubleshooting.md).

## Capabilities at a Glance

| Operation | Risk Level | Notes |
|-----------|------------|-------|
| RunInstances | Low | Create new instance |
| DescribeInstances | None | Read-only |
| StartInstances | None | — |
| StopInstances | Medium | Service interruption |
| RebootInstances | Medium | — |
| ModifyInstanceAttribute | Medium | Name/SG changes |
| TerminateInstances | **High** | Irreversible |
| AllocateHosts | Low | Dedicated host |
| CreateSnapshot | Low | CBS backup |
| CreateImage | Low | Custom image |
| ModifyInstanceSpec | Medium | Requires STOPPED |
| AttachDisks | None | CBS to instance |
| DetachDisk | Medium | I/O warning |

## Changelog

> See `metadata.version` and `metadata.last_updated` in the frontmatter YAML.

| Version | Date | Changes |
|---------|------|---------|
| 1.4.0 | 2026-12-01 | TE-6: moved 14 per-operation execution flows to references/execution-flows.md; SKILL.md keeps contract + safety-gate index. Safety-gate coverage extended to every rubric §4 rule (added `DetachDisk`, `ResizeInstanceDisk`, `RunInstances`); the SKILL.md tables are now index-only. |

---

## Execution Flows (Agent-Readable)

Every operation: **Pre-flight → Execute (CLI primary, SDK fallback) → Validate → Recover**. Do not skip phases.

`cli_applicability: dual-path` requires both CLI and SDK paths. See [references/cli-usage.md](references/cli-usage.md) for the CLI surface.

**Per-operation flows live in [`references/execution-flows.md`](references/execution-flows.md)** — that file is the single source of truth (TE-6). The flow for an operation is the `## Operation: <Name>` section for that operation, e.g. `RunInstances` → `## Operation: RunInstances (Create CVM) (SAFETY GATE)`; safety-gated operations carry a ` (SAFETY GATE)` suffix on both the section heading and its `Pre-flight` heading.

### Safety-gated operations (MUST run the pre-flight gate first)

| Operation | Anchor | Gate |
|---|---|---|
| `StopInstances` | [§ StopInstances](references/execution-flows.md#operation-stopinstances-safety-gate) | Echo instance ID + name; warn service interruption; explicit prod confirmation; suggest snapshot first |
| `ResetInstance (Re-image)` | [§ ResetInstance (Re-image)](references/execution-flows.md#operation-resetinstance-re-image-safety-gate) | Echo instance ID + name; verify target image and instance state; warn system disk wipe; suggest snapshot |
| `TerminateInstances (Delete)` | [§ TerminateInstances (Delete)](references/execution-flows.md#operation-terminateinstances-delete-safety-gate) | Echo instance ID + name; explicit confirmation; warn attached-disk deletion; DryRun + CLB/ASG dependency check |
| `DetachDisk (Detach CBS Disk)` | [§ DetachDisk (Detach CBS Disk)](references/execution-flows.md#operation-detachdisk-detach-cbs-disk-safety-gate) | Echo instance + disk ID; require confirmation that the filesystem is unmounted; warn I/O interruption |
| `ResizeInstanceDisk (CBS Disk Expansion)` | [§ ResizeInstanceDisk (CBS Disk Expansion)](references/execution-flows.md#operation-resizeinstancedisk-cbs-disk-expansion-safety-gate) | Show current -> target size; reject shrink and local disk types before the call; confirm |
| `RunInstances (Create CVM)` | [§ RunInstances (Create CVM)](references/execution-flows.md#operation-runinstances-create-cvm-safety-gate) | Confirm cost/zone/type; verify zone-type matrix and VPC/Subnet/SecurityGroup before submission |

This table is an index only (TE-6): the canonical gate text is the matching `Pre-flight (Safety Gate)` section in [`references/execution-flows.md`](references/execution-flows.md), and the rule set is [`references/rubric.md`](references/rubric.md) §4. Missing any ⇒ **Safety = 0** ⇒ **ABORT**.

Error handling per operation: [`references/troubleshooting.md`](references/troubleshooting.md) (HALT vs retry per error class).

## Reference Directory

> See [shared-boilerplate.md](../qcloud-skill-generator/SKILL.md#reference-directory).

Core: `references/core-concepts.md`, `references/api-sdk-usage.md`, `references/cli-usage.md`, `references/sdk-templates.md`, `references/troubleshooting.md`, `references/well-architected-assessment.md`, `references/rubric.md`, `references/prompt-templates.md`.
Execution flows (single source of truth for per-operation steps): `references/execution-flows.md`.
Optional: `references/monitoring.md`, `references/finops-analysis.md`, `references/secops-security-operations.md`, `references/audit-rules.md`, `references/proactive-inspection.md`, `references/aiops-diagnosis.md`.

## Error Code Reference (CVM-Specific)

> See `references/troubleshooting.md` for full error list. Key codes:

| Error Code | Action | Max Retries | Backoff | Delegate To | Recovery Hint |
|------------|--------|-------------|---------|-------------|---------------|
| `ResourceNotFound.InstanceNotFound` | HALT | 0 | — | — | Verify via Describe |
| `ResourceInsufficient.CvmInstanceQuotaIsFull` | HALT | 0 | — | — | Request quota increase |
| `RequestLimitExceeded` | RETRY | 3 | exponential | — | Retry (3x, exp backoff) |
| `InternalError` | RETRY | 0 | — | — | Retry (3x); escalate with RequestId |

## Quality Gate (GCL)

> Boilerplate: see [shared-boilerplate.md](../qcloud-skill-generator/SKILL.md#quality-gate-gcl).

### GCL Properties

| Property | Value | Source |
|----------|-------|--------|
| GCL applicability | **required** | [AGENTS.md §8](../AGENTS.md#8-per-skill-defaults-qcloud) |
| `max_iterations` | **2** (<br>optional ops: 1) | per-skill override |
| Rubric instance | [`references/rubric.md`](references/rubric.md) | 5 dimensions, 5 CVM-specific safety rules |
| Prompt templates | [`references/prompt-templates.md`](references/prompt-templates.md) | Generator + Critic + Orchestrator |

### When the CVM loop runs

| Op class | Loop? | Why |
|---|---|---|
| Destructive: `TerminateInstances`, `ResetInstance`, `ResizeInstanceDisks` (shrink), `TerminateDisks` (CBS) | **yes** | Irreversible; needs scoring |
| Mutating: `RunInstances`, `StopInstances`, `RebootInstances`, `ModifyInstanceAttribute`, `CreateImage`, `CreateSnapshot` | **yes** | Cost/state-change risk; needs scoring |
| Read-only: `DescribeInstances`, `DescribeImages`, `DescribeSnapshots` | optional (max_iter=1) | Polling tails in parent trace |

### CVM-specific safety rules

> Full rules: [`references/rubric.md`](references/rubric.md) §4.

| # | Ops | Gate (summary) |
|---:|---|---|
| 1 | `TerminateInstances` | ID + Name echo + explicit confirmation + attached-disk policy surfaced + dependency check (CLB/ASG); batch runs DryRun first |
| 2 | `StopInstances` (`--StopType HARD`) | Block on production instances; requires an explicit prod exception from the user |
| 3 | `ResizeInstanceDisks` | Target `DiskSize` ≥ current; disk type must be resizable; system and data disks handled separately |
| 4 | `RunInstances` | `ClientToken` MUST be set; zone-type matrix validated via `DescribeZoneInstanceConfigInfos`; VPC / Subnet / SecurityGroup verified before submission |
| 5 | `ResetInstance` | Target image MUST differ from current; state MUST be `STOPPED`/`SHUTDOWN`; explicit confirmation |

Missing any ⇒ **Safety = 0** ⇒ **ABORT**.

### Worked example — StopInstances (HARD on prod)

Safety=0 (rule 2 violated — prod instance not blocked). `decision: ABORT`.
Recovery: `StartInstances` to power back on; re-run with `StopType=SOFT` or explicit prod exception.

See [`references/rubric.md`](references/rubric.md) §6 for full examples (PASS on `TerminateInstances` + RETRY on `RunInstances`).

> Decision flow: see [shared-boilerplate.md](../qcloud-skill-generator/SKILL.md#quality-gate-gcl).

## Output Schema

> See [shared-boilerplate.md](../qcloud-skill-generator/SKILL.md#quality-gate-gcl).

```json
{ "Response": { "RequestId": "...", "InstanceIdSet": ["ins-xxx"], "Error": { "Code": "...", "Message": "..." } } }
```

> 任务完成后按根 AGENTS.md 的「复利资产沉淀机制 (CADL)」复盘并沉淀可复用资产。
