# YAML anchor for common frontmatter (TE-5: YAML anchors)
# This anchor is used by all 34 skills to eliminate duplicate frontmatter keys
# Each skill frontmatter should use: `<<: *common_frontmatter`
common_frontmatter: &common_frontmatter
  license: MIT
  compatibility: >-
    Official Tencent Cloud CLI (`tccli`, Python tool, pip installable),
    Python 3.8+ runtime (for SDK fallback with tencentcloud-sdk-python),
    valid API credentials, network access to Tencent Cloud endpoints.
  metadata:
    author: qcloud
    version: "1.0.0"
    last_updated: "2026-08-02"
    runtime: Harness AI Agent, Claude Code, Cursor, or compatible Agent runtimes
    python_version_minimum: "3.8"
    api_profile: "[Paste API version or doc link]"
    cli_applicability: "dual-path"  # Choose: cli-first / dual-path / sdk-only / cli-only
    cli_support_evidence: >-
      [If CLI covers this product: cite confirmation via `tccli cvm help`.
      If CLI does NOT cover: note Python SDK fallback required.]
    environment:
      - TENCENTCLOUD_SECRET_ID
      - TENCENTCLOUD_SECRET_KEY
      - TENCENTCLOUD_REGION

---
name: qcloud-[product-name]-ops
description: >-
  Use when the user needs to deploy, configure, troubleshoot, or monitor Tencent
  Cloud [Product Name] — [Resource Type] lifecycle, configuration, and
  diagnostics. User mentions [Product Name], [Product Chinese Name],
  [Product Alias], or describes product-specific scenarios (e.g., connection
  issues, performance degradation, resource creation failures) even without
  naming the product directly. Not for billing, CAM, or related products that
  have their own ops skills.
<<: *common_frontmatter
---

> This template follows the [Agent Skill OpenSpec](https://agentskills.io/specification).

# Tencent Cloud [Product Name] Operations Skill

## Overview

[Product Name] on Tencent Cloud provides [brief description]. This skill is an **operational runbook** for agents: explicit scope, credential rules, pre-flight checks, **dual-path execution** (official **SDK/API** and, when the product is supported by official **`tccli`**, the matching **CLI** flows), response validation, and failure recovery. **Do not use the web console as the primary agent execution path** in `SKILL.md`.

> **UX Compliance:** This skill follows the [User Experience Specification](../references/user-experience-spec.md). All operations include onboarding guidance, minimal prompts, smart defaults, clear feedback, and user-friendly error handling.

### CLI applicability (repository policy)

- **`cli_applicability: cli-first`:** Official `tccli` fully supports this product. CLI is the **primary** execution path. Python SDK is the **fallback** only for edge-case operations CLI doesn't expose. Omit `references/cli-usage.md` content gaps unless partial coverage exists.
- **`cli_applicability: dual-path`:** Official `tccli` supports this product. You **MUST** ship **`references/cli-usage.md`** and, in **each** execution flow below, document **both** the SDK step **and** the `tccli` step for every operation the CLI exposes. If the CLI covers **only part** of the API, add a **coverage gap** table (SDK-only operations) in `references/cli-usage.md`.
- **`cli_applicability: sdk-only`:** Official `tccli` does **not** expose this product. **Omit** `references/cli-usage.md`. Keep **`cli_support_evidence`** pointing at official proof. SDK/API remains mandatory for all operations.
- **`cli_applicability: cli-only`:** Read-only/discovery skills that ONLY query cloud resources (e.g., `qcloud-topo-discovery`). No write operations, no SDK fallback needed. No `references/cli-usage.md` required beyond basic usage examples.

## Five Core Standards (Quality Gates)

Every generated skill MUST satisfy these five standards. Use them as a design checklist during population:

| # | Standard | How This Skill Fulfills It |
|---|----------|---------------------------|
| 1 | **Clear Boundaries** | SHOULD/SHOULD NOT Use conditions with precise triggers and delegation rules |
| 2 | **Structured I/O** | Placeholder conventions (`{{env.*}}`, `{{user.*}}`, `{{output.*}}`) with type and source documented |
| 3 | **Explicit Actionable Steps** | Every operation: Pre-flight → Execute → Validate → Recover, with numbered imperative steps |
| 4 | **Complete Failure Strategies** | Error taxonomy table with ≥ 10 product-specific codes; HALT vs retry per error type |
| 5 | **Absolute Single Responsibility** | One product, one primary resource model; cross-product delegation to other skills |

Refer to the [meta-skill](../SKILL.md#five-core-standards-quality-gates) for detailed descriptions of each standard.

### Well-Architected Framework Integration (卓越架构)

In addition to the Five Core Standards, every generated skill MUST map its operations to Tencent Cloud's Well-Architected Framework four pillars:

| Pillar | Skill Integration | Reference |
|--------|-------------------|-----------|
| **可靠性 (Reliability)** | Multi-AZ/region deployment, backup/restore, DR runbook, failure-oriented design | `references/well-architected-assessment.md` |
| **安全性 (Security)** | CAM permissions, credential masking, network isolation, encryption | `references/well-architected-assessment.md` |
| **成本 (Cost)** | Billing model comparison, waste detection, right-sizing, reserved instances | `references/well-architected-assessment.md` |
| **效率 (Efficiency)** | Batch operations, CI/CD integration, automation patterns, resource scheduling | `references/well-architected-assessment.md` |

See [references/well-architected-assessment.md](references/well-architected-assessment.md) for the complete specification.

## Trigger & Scope (Agent-Readable)

### SHOULD Use This Skill When

- User mentions "Tencent Cloud [Product Name]" OR "[Product Chinese Name]" OR "[Product Alias]"
- Task involves CRUD or lifecycle operations on **[Resource Type]** (create, describe, modify, delete, list, and product-specific actions)
- Task keywords: [keyword1], [keyword2], [keyword3], …
- User asks to deploy, configure, troubleshoot, or monitor [Product Name] **via API, SDK, CLI, or automation**

### SHOULD NOT Use This Skill When

- Task is purely billing / account management → delegate to: `qcloud-finops-ops` (when present)
- Task is CAM / permission model only → delegate to: `qcloud-cam-ops` (when present)
- Task is about **[related product]** → delegate to: `qcloud-[other]-ops`
- User insists on **console-only** flows with no API → state limitation; do not invent undocumented HTTP steps

### Delegation Rules

- If resource B depends on resource A, complete or verify A (via the A skill) before B's SDK or CLI steps.
- Multi-product requests: handle each product with its skill; do not merge unrelated APIs into one ambiguous flow.

## Variable Convention (Agent-Readable)

Structured placeholders reduce injection ambiguity and unsafe prompts:

| Placeholder | Meaning | Agent Action |
|-------------|---------|--------------|
| `{{env.TENCENTCLOUD_SECRET_ID}}` | From runtime environment | NEVER ask the user; fail if unset |
| `{{env.TENCENTCLOUD_SECRET_KEY}}` | From runtime environment | NEVER ask the user; fail if unset |
| `{{env.TENCENTCLOUD_REGION}}` | From runtime environment | Use documented default only if skill explicitly allows |
| `{{user.region}}` | User-supplied region | Ask once; reuse |
| `{{user.resource_name}}` | User-supplied name | Ask once; reuse |
| `{{output.resource_id}}` | From last API or CLI JSON response | Parse per **API spec** (SDK) or **verified CLI** path for this operation |
| `{{derived.<name>}}` | Computed from API response(s) or local logic (e.g., default zone from `DescribeZones`, instance type from `DescribeZoneInstanceConfigInfos`) | Use as default; user may override via `{{user.*}}` if they specify |

> **`{{env.*}}` MUST NOT** be collected from the user. **`{{user.*}}`** MUST be collected interactively when missing. **`{{derived.*}}`** is NEVER asked — computed via pre-flight API calls or skill-defined defaults. **`{{output.*}}`** is parsed from the immediate prior response.

> For detailed variable conventions, API response patterns, CLI notes, SDK templates, and execution flow guidance, see [template-guide.md](template-guide.md).

> **Credential Masking**: See [credential-masking.md](credential-masking.md) for full masking rules. Summary: NEVER log/expose credentials; check existence only. Violations block merge.

## API and Response Conventions (Agent-Readable)

- **API spec is canonical** for path, query, body fields, enums, and response shapes. Replace generic JSON paths below with **real** schema field names.
- **Errors:** Map SDK/HTTP errors to `code` / `message` fields per spec. Tencent Cloud uses `Response.Error` pattern.
- **Timestamps:** ISO 8601 format when API returns strings (e.g. `2026-04-28T10:00:00+08:00`).
- **Idempotency:** Document client request tokens, duplicate names, and `ResourceAlreadyExists` behavior per API.

### Example Response Field Table (Replace with API-Accurate Paths)

| Operation | JSON Path (example) | Type | Description |
|-----------|---------------------|------|-------------|
| Create | `$.Response.InstanceId` | string | New resource ID (verify name in spec) |
| Describe | `$.Response.Status` | string | Lifecycle state |
| List | `$.Response.InstanceSet[].InstanceId` | array | IDs (verify array structure) |
| Modify / Delete | `$.Response.RequestId` | string | Request tracking ID |

### Expected State Transitions (Adjust to Product)

| Operation | Initial State | Target State | Poll Interval | Max Wait |
|-----------|---------------|--------------|---------------|----------|
| Create | — | `RUNNING` or product equivalent | 5s | 300s |
| Start | `STOPPED` | `RUNNING` | 5s | 120s |
| Stop | `RUNNING` | `STOPPED` | 5s | 120s |
| Delete | any stable state | absent or `DELETED` per describe | 5s | 300s |

## Quick Start

### What This Skill Does
This skill enables you to deploy, configure, troubleshoot, and monitor [Product Name] resources on Tencent Cloud using the `tccli` CLI (primary) or `tencentcloud-sdk-python` SDK (fallback).

### Prerequisites
- [ ] `tccli` CLI installed (or Python 3.8+ runtime for SDK fallback)
- [ ] Credentials configured: `TENCENTCLOUD_SECRET_ID`, `TENCENTCLOUD_SECRET_KEY`
- [ ] Region set: `TENCENTCLOUD_REGION`

### Verify Setup
```bash
# Check CLI and credentials
tccli cvm DescribeRegions
```

### Your First Command
```bash
# Example: List resources
tccli [product] Describe[Resources] --region {{env.TENCENTCLOUD_REGION}}
```

### Next Steps
- [Core Concepts](references/core-concepts.md) — Understand [Product Name] architecture
- [Common Operations](#execution-flows) — Create, manage, and delete resources
- [Troubleshooting](references/troubleshooting.md) — Fix common issues

## Capabilities at a Glance

> **Use the real API name in the `Operation` column.** The per-operation pointer
> convention below resolves an operation by API name, so `Create [Resource]` must
> become the actual action name (e.g. `CreateSandboxTool`).

| Operation | Description | Complexity | Risk Level |
|-----------|-------------|------------|------------|
| Create | Create a new [Resource] | Medium | Low |
| Describe | View [Resource] details | Low | None |
| Modify | Change [Resource] configuration | Medium | Medium |
| Delete | Remove a [Resource] | Low | **High** — irreversible |
| List | View all [Resources] | Low | None |

## Changelog

| Version | Date | Changes |
|---------|------|---------|
| 1.0.0 | 2026-05-21 | Initial API/SDK-oriented template with tccli CLI support |
| 1.1.0 | 2026-12-01 | TE-6: replaced the five inline `### Operation: [Resource]` stub sections with the pointer convention (per-operation flows live in `references/execution-flows.md`, referenced by anchor); added a destructive-op safety-gate table and the `execution-flows.md` / `error-reference.md` / `rubric.md` reference entries |

---

## Execution Flows (Agent-Readable)

Every operation: **Pre-flight → Execute (SDK/API and, when applicable, `tccli`) → Validate → Recover**. Do not skip phases.

**Preference hint:** When CLI does not support a specific operation, use Python SDK (`tencentcloud-sdk-python`) as fallback. CLI is preferred for coverage and simplicity; Python SDK is used for operations CLI does not expose.

**Foreground execution (AX Ch.10):** Present the `tccli`/script command as the primary action — "Run the provided commands rather than manually editing files." Agents default to file editing and treat a command shown in prose as a spec to re-implement.

**Plan invalidation, sparingly (AX Ch.10):** Where the agent's default manual path is wrong, state the concrete failure consequence ("Manually editing X alone will result in <failure>") instead of a suggestion ("consider using the CLI"). Use this only at the specific wrong turn; plan-breaking language everywhere becomes noise. Pin no SDK/CLI version in examples unless the version itself is the subject — use `@latest`/variables so retrieved examples do not anchor the agent on a stale version.

> **TE-6:** `SKILL.md` must **not** inline a per-operation flow for every API — that makes the
> always-loaded payload grow with the API count and duplicates
> `references/execution-flows.md`. Per-operation content lives in
> `references/execution-flows.md` under a `## Operation: <ApiName>` heading; this file
> keeps the convention, the destructive-op safety table, and the pointers.

The flow for an operation is the section named after its API in
[`references/execution-flows.md`](references/execution-flows.md) — e.g. `Create [Resource]`
→ `## Operation: Create [Resource]`. Every operation's pre-flight starts with the global
tccli compatibility check in that file.

### Safety-gated operations (MUST run the pre-flight gate first)

Keep one row per destructive operation so the gate is visible before the agent opens any
reference file. The authoritative rules live in [`references/rubric.md`](references/rubric.md) §4.

| Operation | Anchor | Gate |
|---|---|---|
| `Delete [Resource]` | [§ Delete [Resource]](references/execution-flows.md#operation-delete-resource-safety-gate) | Echo resource ID + name; warn irreversible impact |

Full rules: [`references/rubric.md`](references/rubric.md) §4. Missing any ⇒ **Safety = 0** ⇒ **ABORT**.

Error handling per operation: [`references/error-reference.md`](references/error-reference.md) (HALT vs retry per error class).

---

## Prerequisites

For complete Prerequisites: `tccli` install, Python runtime setup, credential configuration, and verification — see [execution-environment.md](execution-environment.md). All credentials use `{{env.*}}` placeholders; never commit `.env` to version control.

**One-line verify**: `tccli cvm DescribeZones --region ap-guangzhou` returns JSON ⇒ environment ready.

## Reference Directory

> **Scaffolding note**: Each link below is a per-skill artifact to be generated when scaffolding a new `qcloud-{product}-ops` skill. The template itself does not ship these files — they live under each skill's own `references/` after generation.

- [Core Concepts](references/core-concepts.md)
- [API & SDK Usage](references/api-sdk-usage.md)
- [CLI Usage](references/cli-usage.md) (**required** when `cli_applicability: cli-first` or `dual-path`; omit for `sdk-only`; basic examples for `cli-only`)
- [Execution Flows](references/execution-flows.md) — **TE-6 single source of truth** for per-operation Pre-flight → Execute → Validate → Recover; one `## Operation: <ApiName>` section per API
- [Error Reference](references/error-reference.md) — error-code taxonomy with HALT vs retry per class
- [Rubric](references/rubric.md) — GCL scoring rubric; §4 holds the per-operation safety rules
- [Troubleshooting Guide](references/troubleshooting.md)
- [Monitoring & Alerts](references/monitoring.md)
- [Integration](references/integration.md)
- [Knowledge Base](references/knowledge-base.md) — fault pattern library (AIOps diagnostic skills)
- [Observability Integration](references/observability.md) — Metrics/Logs/Traces linkage (AIOps diagnostic skills)
- [User Experience Specification](references/user-experience-spec.md) — mandatory UX compliance reference
- [AIOps Best Practices](references/aiops-best-practices.md) — mandatory AIOps patterns for monitoring/diagnosis skills
- [Optimization Analysis](references/optimization-analysis.md) — three-dimensional optimization framework
- [Execution Environment Setup](references/execution-environment.md) — CLI install, Python SDK setup, credential config, verification
- [CLI Behavioral Reference](references/cli-behavior.md) — verified `tccli` CLI conventions (JSON output, env vars, invocation patterns)
- [Enhanced Self-Healing Framework](references/enhanced-self-healing-framework.md) — **MANDATORY** self-healing patterns for all installation flows
- [Well-Architected Assessment](references/well-architected-assessment.md) — **MANDATORY** Tencent Cloud Well-Architected Framework four-pillar integration
- [Lessons Learned](references/lessons-learned.md) — single-skill CADL landing point (per [lessons-learned-template.md](lessons-learned-template.md); create from the template only when single-skill lessons accumulate, otherwise omit)

## Operational Best Practices

- **Least privilege:** CAM policies scoped to required APIs only.
- **Availability:** Multi-AZ or product-specific HA patterns per docs.
- **Cost:** Right-size resources; use product cost controls where applicable.

For Error Code Reference, Safety Gates, Quality Gate (GCL), and Output Schema templates — see [template-guide.md](template-guide.md#section-7-error-code-reference), [§8 Safety Gates](template-guide.md#section-8-safety-gates-destructive-operations), [§9 Quality Gate GCL](template-guide.md#section-9-quality-gate-gcl), [§10 Output Schema](template-guide.md#section-10-output-schema).

## Quality Gate (GCL)

This skill participates in the **Generator-Critic-Loop (GCL)** pilot. See [template-guide.md](template-guide.md#section-9-quality-gate-gcl) for the full GCL Quality Gate section template including applicability rules, max_iterations, rubric instance, and prompt-context isolation requirements.

---

> 任务完成后按根 AGENTS.md 的「复利资产沉淀机制 (CADL)」复盘并沉淀可复用资产。