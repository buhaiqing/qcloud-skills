---
name: qcloud-postgres-ops
description: >-
  Use when the user needs to deploy, configure, troubleshoot, or monitor Tencent
  Cloud PostgreSQL (TencentDB for PostgreSQL / 云数据库 PostgreSQL) — instance
  lifecycle, backup/restore, account management, parameter tuning, slow log  analysis, security groups, read-only instances, data migration, and
  performance diagnostics. User mentions PostgreSQL, Postgres, PG, 云数据库
  PostgreSQL, TencentDB PostgreSQL, or describes database connection issues,
  performance degradation, backup failures, or instance
  creation/modification/deletion scenarios even without naming the product
  directly. Not for basic VPC/CAM/billing operations which have their own ops
  skills.
license: MIT
compatibility: >-
  Official Tencent Cloud CLI (`tccli`, Python tool, pip installable),
  Python 3.8+ runtime (for SDK fallback with tencentcloud-sdk-python),
  valid API credentials, network access to Tencent Cloud endpoints.
metadata:
  author: qcloud
  version: "1.2.0"
  last_updated: "2026-12-01"
  runtime: Harness AI Agent, Claude Code, Cursor, or compatible Agent runtimes
  python_version_minimum: "3.8"
  api_profile: "https://cloud.tencent.com/document/api/409"
  cli_applicability: "dual-path"
  cli_support_evidence: >-
    Verified via `tccli postgres help` — actions covering instance lifecycle,
    backup, account, parameter, and security group operations. Python SDK
    fallback for edge cases.
  environment:
    - TENCENTCLOUD_SECRET_ID
    - TENCENTCLOUD_SECRET_KEY
    - TENCENTCLOUD_REGION
  product_name: postgres
  operation_aliases:
    describe: describe-db-instances
  param_mapping:
    describe-db-instance: InstanceId
---

> This skill follows the [Agent Skill OpenSpec](https://agentskills.io/specification).

# Tencent Cloud PostgreSQL Operations Skill

## Overview

TencentDB for PostgreSQL on Tencent Cloud provides fully managed PostgreSQL database services with single-node and multi-node (HA) architectures. This skill is an **operational runbook** for agents: explicit scope, credential rules, pre-flight checks, **dual-path execution** (official **`tccli` CLI** primary, **Python SDK** fallback), response validation, and failure recovery.

> **UX Compliance:** This skill follows the User Experience Specification. All operations include onboarding guidance, minimal prompts, smart defaults, clear feedback, and user-friendly error handling.

### CLI Applicability

- **`cli_applicability: dual-path`:** Official `tccli` supports PostgreSQL. CLI is the **primary** execution path. Python SDK is the **fallback** for edge cases.

## Five Core Standards

> See [shared-boilerplate.md](../qcloud-skill-generator/SKILL.md#five-core-standards-quality-gates).

> Well-Architected pillars (Reliability, Security, Cost, Efficiency): see `references/well-architected-assessment.md`.

- **Token Efficiency (TE-1/TE-3/TE-4)**: API queries over hardcoded tables; error tables <=3 columns; centralized JSON paths.

## Trigger & Scope (Agent-Readable)

### SHOULD Use This Skill When

- User mentions "TencentDB PostgreSQL", "云数据库 PostgreSQL", "PostgreSQL", "Postgres", "PG"
- Task involves CRUD or lifecycle operations on **DBInstance** (create, describe, modify, delete, list)
- Task keywords: postgresql, postgres, pg, 备份, 恢复, 慢查询, 只读实例, SSL, 迁移, 参数
- User asks to deploy, configure, troubleshoot, or monitor PostgreSQL instances **via API, SDK, CLI, or automation**

### SHOULD NOT Use This Skill When

- Task is purely billing / account management → delegate to: billing skills
- Task is CAM / permission model only → delegate to: `qcloud-cam-ops`
- Task is about self-hosted PostgreSQL (docker, k8s, manual install) → state limitation
- User asks for PostgreSQL SQL help (SELECT, INSERT, EXPLAIN, VACUUM) → this is for cloud ops only
- Task is about VPC / security group design (without referencing PostgreSQL) → delegate to: `qcloud-vpc-ops`
- Task is **architecture design review** / four-pillar Well-Architected assessment → delegate to: `qcloud-well-architected-review`
- Task is about other database products (MySQL, MariaDB, TDSQL) → delegate to their respective skills

### Delegation Rules

- If creating a PostgreSQL instance in a new VPC/subnet, delegate VPC setup to `qcloud-vpc-ops` first
- If configuring CAM policies for PostgreSQL access, delegate to `qcloud-cam-ops`
- If setting up monitoring alarms, delegate to `qcloud-monitor-ops` for alarm policy creation
- Proactive inspection (read-only) → invoked by `qcloud-proactive-inspection`; see `references/proactive-inspection.md`
- Well-Architected assessment (read-only) → invoked by `qcloud-well-architected-review`; see **Read-Only Assessment Mode** below

## Read-Only Assessment Mode (delegate-from: qcloud-well-architected-review)

> **delegate-to marker:** Read-only Well-Architected assessment for **PostgreSQL (TDSQL-C)**; return `{{output.product_assessment}}`.

| Input from orchestrator | Value |
|---|---|
| `{{user.mode}}` | `well-architected-readonly` |
| `{{user.pillars}}` | reliability / security / cost / efficiency (or `all`) |
| `{{user.scope}}` | `single-resource` or `account-wide` |

**Allowed:** `Describe*` and `GetMonitorData` only — **no** TerminateDBInstance/DropDB/DDL mutations.

**Execute:** [well-architected-assessment.md](references/well-architected-assessment.md) § **Worker Output Contract** → [worker-output-schema.md](../qcloud-well-architected-review/references/worker-output-schema.md) (`product: postgres`).

## Variable Convention

| Placeholder | Source | Meaning | Agent Action |
|-------------|--------|---------|--------------|
| `{{env.TENCENTCLOUD_SECRET_ID}}` | Environment | Secret ID | NEVER ask user; fail if unset |
| `{{env.TENCENTCLOUD_SECRET_KEY}}` | Environment | Secret Key | NEVER ask user; fail if unset |
| `{{env.TENCENTCLOUD_REGION}}` | Environment | Region (e.g. ap-guangzhou) | Use from env; ask if override needed |
| `{{user.instance_id}}` | User | PostgreSQL instance ID (postgres-xxxxx) | Ask once; reuse |
| `{{user.instance_name}}` | User | Display name for instance | Ask once |
| `{{user.zone}}` | User | Availability zone (e.g. ap-guangzhou-3) | Ask once; check via DescribeSpecInfo |
| `{{user.password}}` | User | Account password | Ask interactively (8-32 chars, letters+digits+special) |
| `{{user.db_version}}` | User | PostgreSQL engine version (e.g. 14, 15, 16) | Ask once; list available versions |
| `{{user.backup_id}}` | User | Backup ID for restore | Ask once |
| `{{output.instance_id}}` | API Response | New instance ID | Parse from DescribeDBInstances |
| `{{output.deal_id}}` | API Response | Order/deal ID | Parse from CreateDBInstance response |
| `{{output.vip}}` | API Response | Internal IP address | Parse from instance details |
| `{{output.vport}}` | API Response | Port number (default 5432) | Parse from instance details |

> **`{{env.*}}` MUST NOT** be collected from the user. **`{{user.*}}`** MUST be collected interactively when missing.

> **Security Warning (Credential Masking — MANDATORY):** **NEVER** log, print, or expose `TENCENTCLOUD_SECRET_KEY`, `SecretKey`, or any credential field value in console output, debug messages, error messages, or logs. Check existence only: `test -n "$TENCENTCLOUD_SECRET_KEY"` ✅.

## API and Response Conventions

- **API version:** `2017-03-12` (canonical for all operations)
- **API spec:** https://cloud.tencent.com/document/api/409
- **Errors:** PostgreSQL uses `Response.Error` pattern with business error codes
- **Timestamps:** ISO 8601 format (e.g. `2026-04-28T10:00:00+08:00`)
- **Async operations:** Use DescribeDBInstanceAttribute to poll instance status

### Response Fields

| Operation | Key Field | Description |
|-----------|-----------|-------------|
| Create | `$.Response.DealNames[0]` | Order ID for async tracking |
| Describe/List | `$.Response.DBInstanceSet[].DBInstanceId` | Instance IDs |
| Modify/Delete | `$.Response.RequestId` | Request tracking ID |

### State Transitions

| Operation | Initial → Target | Poll/Max |
|-----------|------------------|----------|
| Create | — → running | 5s/600s |
| Modify spec | running → running | 5s/600s |
| Isolate | running → isolated | 5s/120s |
| Delete | isolated → deleted | 5s/120s |
| Backup/Restore | running → running | 10s/600s |

## Quick Start

### Prerequisites
- [ ] `tccli` CLI installed (or Python 3.8+ runtime for SDK fallback)
- [ ] Tencent Cloud credentials configured: `TENCENTCLOUD_SECRET_ID`, `TENCENTCLOUD_SECRET_KEY`
- [ ] Region set: `TENCENTCLOUD_REGION`

### Verify Setup
```bash
tccli postgres DescribeDBInstances --Limit 5
```

### Your First Command
```bash
# List all PostgreSQL instances
tccli postgres DescribeDBInstances --Limit 20
```

### Next Steps
- [Core Concepts](references/core-concepts.md) — Architecture, states, versions
- [Common Operations](#execution-flows) — Create, manage, backup, restore
- [Troubleshooting](references/troubleshooting.md) — Fix common issues

## Capabilities at a Glance

| Operation | Risk Level | Notes |
|-----------|------------|-------|
| Create Instance | Low | Monthly/hourly |
| Describe Instance | None | Read-only |
| Modify Spec | Medium | Scale up/down |
| Delete Instance | **High** | Irreversible |
| Backup Instance | None | Manual/auto |
| Restore Instance | **High** | Data overwrite |
| Manage Accounts | Medium | Create/reset |
| Manage Parameters | Medium | Describe/modify |
| Slow Log Diagnosis | None | Read-only |
| SSL/TLS | Medium | Enable/disable |
| Read-only Replicas | Medium | Create/delete |
| Security Groups | Medium | Bind/modify |
| Data Migration | **High** | Data loss risk |
| Backup Download | None | — |

## Execution Flows (Agent-Readable)

Every operation: **Pre-flight → Execute (CLI primary, SDK fallback) → Validate → Recover**. Do not skip phases.

`cli_applicability: dual-path` requires both CLI and SDK paths. CLI is primary; use SDK when CLI is unavailable or incompatible.

> **SDK Templates:** Code examples → [references/sdk-code-examples.md](references/sdk-code-examples.md)

**Per-operation flows live in [`references/execution-flows.md`](references/execution-flows.md)** — that file is the single source of truth (TE-6). The flow for an operation is the `## Operation: <Name>` section for that operation, e.g. `Create Instance` → `## Operation: Create Instance`; safety-gated operations carry a ` (SAFETY GATE)` suffix on both the section heading and its `Pre-flight ... (Safety Gate)` heading.

### Safety-gated operations (MUST run the pre-flight gate first)

| Operation | Anchor | Gate |
|---|---|---|
| `Delete Instance` | [§ Delete Instance](references/execution-flows.md#operation-delete-instance-safety-gate) | Echo instance ID + name; explicit confirmation; retention-window warning; deletion-protection and dependency check |
| `Restore Instance` | [§ Restore Instance](references/execution-flows.md#operation-restore-instance-safety-gate) | Confirm target instance + backup ID; warn restore overwrites current data; surface the recovery point |
| `Modify Instance Spec` (`UpgradeDBInstance`) | [§ Modify Instance Spec](references/execution-flows.md#operation-modify-instance-spec-safety-gate) | Show current -> target spec; reject storage shrink; warn restart downtime; confirm |
| `Account Management` — Create Account | [§ Account Management](references/execution-flows.md#operation-account-management-safety-gate) | Surface account name, host pattern and `Type`; warn on SuperAdmin + any-host; confirm |
| `Account Management` — Reset Password | [§ Account Management](references/execution-flows.md#operation-account-management-safety-gate) | Echo account name; warn immediate effect on active connections; no superuser recovery path; confirm |
| `Account Management` — Modify Account Privileges | [§ Account Management](references/execution-flows.md#operation-account-management-safety-gate) | Show BEFORE/AFTER privilege diff; warn running applications will fail on the next query; confirm |

This table is an index only (TE-6): the canonical gate text is the matching `Pre-flight ... (Safety Gate)` section in [`references/execution-flows.md`](references/execution-flows.md), and the rule set is [`references/rubric.md`](references/rubric.md) §4. Missing any ⇒ **Safety = 0** ⇒ **ABORT**.

Error handling per operation: see [`references/troubleshooting.md`](references/troubleshooting.md) and each flow's Failure Recovery.

## Error Code Reference

> See `references/troubleshooting.md` for full list. Key codes:

| Error Code | Action | Max Retries | Backoff | Delegate To | Recovery Hint |
|------------|--------|-------------|---------|-------------|---------------|
| `NotFoundInstance` | HALT | 0 | — | — | Verify instance ID via DescribeDBInstances |
| `IllegalInstanceStatus` | HALT | 0 | — | — | Wait for running state |
| `DeletionProtectionEnabled` | HALT | 0 | — | — | Disable deletion protection first |
| `OperationNotAllowedInInstanceLocking` | RETRY | 0 | — | — | Retry 3x with 30s backoff |
| `RequestLimitExceeded` | RETRY | 3 | exponential | — | Retry 3x with exponential backoff |
| `InternalError` | RETRY | 0 | — | — | Retry 3x; escalate with RequestId |

## Quality Gate (GCL)

> Boilerplate: see [shared-boilerplate.md](../qcloud-skill-generator/SKILL.md#quality-gate-gcl).

> **PostgreSQL has no UNDROP.** A `DropDatabase` or `REVOKE ALL` is immediately effective — running apps fail on the next query with lazy auth errors that look like transient failures.

### When the PG loop runs

| Op class | Loop? | Why |
|---|---|---|
| Destructive: `IsolateDBInstance`, `DeleteDBInstance`, `RestoreDBInstance` (overwrite target) | **yes** | Irreversible; needs scoring |
| Sensitive mutating: `UpgradeDBInstance` (spec change), `ResetAccountPassword`, `ModifyAccountPrivileges` (`REVOKE ALL`) | **yes** | Restart/immediate connection drop/silent privilege loss; needs scoring |
| Mutating: `CreateDBInstances`, `CreateAccount`, `ModifyDBInstanceName` | **yes** | Cost/security/connectivity risk; needs scoring |
| Read-only: `DescribeDBInstances`, `DescribeAccounts`, `DescribeDBBackups`, `DescribeSlowLogData` | optional (max_iter=1) | Polling tails in parent trace |

### PG-specific safety rules

> Full rules: [`references/rubric.md`](references/rubric.md) §4. This table is a summary only — the canonical rule text lives there and in each gated flow's `Pre-flight ... (Safety Gate)` section.

| # | Ops | Gate (summary) |
|---:|---|---|
| 1 | `IsolateDBInstance` / `DeleteDBInstance` | ID + Name + Status echo + explicit confirmation + retention-window warning + dependency check (replicas / consumers / sessions); batch runs DryRun first |
| 2 | `RestoreDBInstance` | Source `BackupId` named + `DescribeDBBackups` re-confirms; explicit data-overwrite warning; surface the last successful backup time |
| 3 | `UpgradeDBInstance` | Show current → target spec; reject storage shrink before the API call; warn restart (30-60s downtime); surface memory pressure on memory reduction; explicit confirmation |
| 4 | `ResetAccountPassword` / `ModifyAccountPassword` | Account name echoed; warn immediate effect on active connections; superuser has no admin recovery path; explicit confirmation |
| 5 | `CreateAccount` (wildcard `Host`) / `ModifyAccountPrivileges` (`REVOKE ALL`) | Surface account name + host pattern + `Type`; warn on SuperAdmin + any-host; privileges: show BEFORE/AFTER diff and warn running apps will fail on the next query |

Missing any ⇒ **Safety = 0** ⇒ **ABORT**.

### Worked example — ModifyAccountPrivileges (REVOKE ALL) on running connections

Safety=0 (rule 5 violated — no BEFORE/AFTER privilege diff, no running-connection warning). `decision: ABORT`.
Recovery: Re-run with `DescribeAccounts` BEFORE/AFTER; warn that running apps will fail on next query.

See [`references/rubric.md`](references/rubric.md) §6 for full examples (PASS on `CreateDBInstances` + SAFETY_FAIL on `DeleteDBInstance`).

> Decision flow: see [shared-boilerplate.md](../qcloud-skill-generator/SKILL.md#quality-gate-gcl).

## Output Schema

> See [shared-boilerplate.md](../qcloud-skill-generator/SKILL.md#quality-gate-gcl).

```json
{ "Response": { "RequestId": "...", "DealNames": ["..."], "DBInstanceSet": [{ "DBInstanceId": "postgres-xxx", "DBInstanceStatus": "running",
        "DBVersion": "16",
        "Memory": 4,
        "Storage": 100,
        "Zone": "ap-guangzhou-3",
        "Vip": "10.0.0.10",
        "Vport": 5432
      }
    ]
  }
}
```

Error responses:
```json
{
  "Response": {
    "RequestId": "abc123",
    "Error": {
      "Code": "InvalidParameterValue.NotFoundInstance",
      "Message": "未找到实例"
    }
  }
}
```

## Reference Directory

> See [shared-boilerplate.md](../qcloud-skill-generator/SKILL.md#reference-directory).

Core: `references/core-concepts.md`, `references/api-sdk-usage.md`, `references/cli-usage.md`, `references/troubleshooting.md`, `references/well-architected-assessment.md`, `references/rubric.md`, `references/prompt-templates.md`.
Execution flows (single source of truth for per-operation steps): `references/execution-flows.md`.
Optional: `references/monitoring.md`, `references/aiops-self-healing.md`, `references/finops-cost-optimization.md`.
- [SecOps Security Operations](references/secops-security-operations.md) — Credential rotation, high-risk operations, compliance checklist

## Changelog

> See `metadata.version` and `metadata.last_updated` in the frontmatter YAML.

### 1.2.0 (2026-12-01)

- Moved 12 per-operation execution flows to `references/execution-flows.md` (TE-6); SKILL.md now keeps a compact Agent-Readable index with safety-gate anchors.
- `Reference Directory` now lists `references/execution-flows.md` as the single source of truth for per-operation steps.
- Safety-gate coverage extended to every rubric §4 rule: `Modify Instance Spec` (rule 3), `Create Account` and `Reset Password` (rules 4-5), plus a new `Modify Account Privileges (REVOKE ALL)` sub-flow (rule 5). The SKILL.md tables are now index-only.

### Operational Best Practices (Enhanced)

- **Least privilege:** CAM policies scoped to `postgres:*` on specific instances only
- **Availability:** Use multi-AZ deployment; deploy across 2+ AZs for production
- **Backup:** Enable auto-backup; test restore quarterly; use physical backup
- **AIOps:** Set up proactive health checks (daily); configure self-healing for disk/connections
- **FinOps:** Run idle detection weekly; right-size quarterly; compare costs before every create
- **Capacity:** Forecast disk/connections monthly; expand before hitting 80% threshold
- **Security:** Enable SSL, VPC isolation, strong passwords, and regular patching
- **Maintenance:** Set maintenance window during off-peak hours
- **Cost-aware creation:** Default to `postpaid` for dev/test; `prepaid` for prod with 12+ month commitment

> 任务完成后按根 AGENTS.md 的「复利资产沉淀机制 (CADL)」复盘并沉淀可复用资产。
