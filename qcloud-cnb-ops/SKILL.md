---
name: qcloud-cnb-ops
description: >-
  Use when the user needs to operate, troubleshoot, or automate Tencent Cloud
  Cloud Native Build (CNB) — repositories, Issues, pull requests, .cnb.yml
  pipelines and build logs, artifact registries, cloud-native workspaces,
  missions, or NPC roles on cnb.cool. User mentions CNB, Cloud Native Build,
  云原生构建, cnb.cool, .cnb.yml, NPC, 云原生开发, 任务集, CNB CLI, CNB
  pipeline, CNB registry, CNB issue, CNB 流水线, CNB 构建流水线, CNB build
  pipeline. Not for CODING DevOps pipelines (use
  `qcloud-cicd-ops`), Tencent Cloud CAM (use `qcloud-cam-ops`), or TKE cluster
  operations (use `qcloud-tke-ops`).
license: MIT
compatibility: >-
  CNB CLI (`cnb`, npm @cnbcool/cnb-cli, Node.js LTS) or direct HTTPS calls to
  the CNB OpenAPI (https://api.cnb.cool), a valid CNB access token (CNB_TOKEN
  env var or `cnb login`), and network access to the CNB platform host
  (cnb.cool or the private deployment host).
metadata:
  author: qcloud
  version: "1.1.0"
  last_updated: "2026-12-30"
  runtime: Harness AI Agent, Claude Code, Cursor, or compatible Agent runtimes
  python_version_minimum: "3.8"
  api_profile: "https://api.cnb.cool"
  cli_applicability: "cli-first"
  cli_support_evidence: >-
    Verified 2026-12-30: `tccli cnb help` returns "Invalid choice" (tccli
    3.1.211.1) and `tccli help` lists no `cnb` service; tencentcloud-sdk-python
    ships no `tencentcloud.cnb` module. CNB provides its own OpenAPI service
    (https://api.cnb.cool/swagger.json — 214 paths / 284 operations) and the
    official CLI `cnb` (@cnbcool/cnb-cli 1.26.33, 34 modules, `cnb --help`).
    CLI is the primary path; raw OpenAPI HTTPS is the fallback.
  environment:
    - CNB_TOKEN
    - CNB_API_ENDPOINT
  related_skills:
    - qcloud-cicd-ops
    - qcloud-cam-ops
    - qcloud-tke-ops
    - qcloud-scf-ops
  gcl: required
  gcl_max_iter: 2
  product_name: cnb
---

> This skill follows the [Agent Skill OpenSpec](https://agentskills.io/specification).

# Tencent Cloud CNB (Cloud Native Build) Operations Skill

## Overview

Tencent Cloud CNB (Cloud Native Build, cnb.cool) is an AI-native
Git platform on Tencent Cloud. It combines code hosting, Issues and pull
requests, declarative `.cnb.yml` pipelines, cloud-native development
workspaces, artifact registries, missions, knowledge bases, and NPC (AI role in
Issue/PR comments) on one platform.

This skill is an **operational runbook** for agents: explicit scope, token
rules, pre-flight checks, **CLI-first execution** (`cnb` CLI wraps the whole
OpenAPI), response validation, and failure recovery. **Do not use the web
console as the primary agent execution path**.

- Product page: https://cnb.cool
- Docs: https://docs.cnb.cool/zh/ (LLM index: https://docs.cnb.cool/zh/llms.txt)
- OpenAPI: https://api.cnb.cool (Swagger JSON: https://api.cnb.cool/swagger.json)

> **UX Compliance:** This skill follows the [User Experience Specification](../qcloud-skill-generator/references/user-experience-spec.md). All operations include onboarding guidance, minimal prompts, smart defaults, clear feedback, and user-friendly error handling.

### CLI applicability (repository policy)

- **`cli_applicability: cli-first`:** The official CNB CLI (`cnb`,
  `@cnbcool/cnb-cli`) covers the full CNB OpenAPI surface and is the **primary**
  execution path. Raw OpenAPI HTTPS (`Authorization: Bearer $CNB_TOKEN`) is the
  fallback for environments without Node.js. `tccli` and
  `tencentcloud-sdk-python` do **not** cover CNB (no `cnb` service/module).

## Five Core Standards (Quality Gates)

| # | Standard | How This Skill Fulfills It |
|---|----------|---------------------------|
| 1 | **Clear Boundaries** | SHOULD/SHOULD NOT use conditions with CNB keywords; CODING DevOps delegates to `qcloud-cicd-ops`, CAM to `qcloud-cam-ops`, deploy targets to TKE/SCF skills |
| 2 | **Structured I/O** | `{{env.CNB_TOKEN}}` (never asked, never echoed), `{{user.repo}}` / `{{user.number}}` / `{{user.sn}}`, `{{output.*}}` from CLI JSON output |
| 3 | **Explicit Actionable Steps** | Every operation: Pre-flight → Execute (`cnb` CLI) → Validate → Recover, numbered |
| 4 | **Complete Failure Strategies** | 14 CNB-specific error rules (HTTP/envelope/CLI), HALT vs RETRY vs FIX per row |
| 5 | **Absolute Single Responsibility** | CNB platform operations only; no Tencent Cloud resource CRUD (delegate to product skills) |

- **Token Efficiency (TE-1/TE-3/TE-4/TE-6)**: query `cnb <module> --help` and the
  live Swagger instead of copying API tables; error tables are 6-column compact
  form; JSON paths centralized in the Output Schema.

### Well-Architected Framework Integration

| Pillar | Skill Integration | Reference |
|--------|-------------------|-----------|
| **Reliability** | Build status/log diagnosis, retry policy, branch protection, release tags | `references/well-architected-assessment.md` |
| **Security** | Token scope and masking, role permissions (Guest→Owner), secret repos, security scan findings | `references/well-architected-assessment.md` |
| **Cost** | Build minutes / workspace CPU-hour awareness, registry package cleanup, charge module | `references/well-architected-assessment.md` |
| **Efficiency** | Pipeline trigger automation, cached builds, issue/PR batch triage, knowledge-base queries | `references/well-architected-assessment.md` |

## Trigger & Scope (Agent-Readable)

### SHOULD Use This Skill When

- User mentions "CNB", "Cloud Native Build", "云原生构建", "cnb.cool", ".cnb.yml", "NPC"
- Task involves CNB **repositories, branches, tags, commits, Issues, pull requests, releases**
- Task involves CNB **pipelines** (`.cnb.yml`), build triggering, build status, build logs, build stages
- Task involves CNB **artifact registries** (docker/helm/maven/npm/pypi/... packages), **cloud-native workspaces**, **missions**, or **knowledge bases**

### SHOULD NOT Use This Skill When

- Task is **CODING DevOps / codepipeline** pipelines or Tencent Cloud code repositories → delegate to: `qcloud-cicd-ops`
- Task is **Tencent Cloud CAM** users, policies, roles, access keys → delegate to: `qcloud-cam-ops`
- Task is **TKE** cluster, node pool, or Kubernetes workload operations → delegate to: `qcloud-tke-ops`
- Task is **SCF** serverless function deployment → delegate to: `qcloud-scf-ops`
- Task is a **Tencent Cloud product resource** CRUD (CVM/COS/CLB/CDB/...) → delegate to the owning product skill; CNB is a standalone platform, not a tccli-managed resource

### Delegation Rules

- `.cnb.yml` flow that **deploys to TKE/SCF**: build/diagnose in CNB here, then
  hand the deployment step to `qcloud-tke-ops` / `qcloud-scf-ops`.
- CNB pipeline authenticates to Tencent Cloud via OIDC or a CAM sub-account key
  (docs: `/zh/build/oidc.md`); permission design → `qcloud-cam-ops`.
- Multi-platform CI/CD request (CODING + CNB): handle CNB here, CODING in
  `qcloud-cicd-ops`; do not merge the two platforms' API calls.

## Variable Convention (Agent-Readable)

| Placeholder | Meaning | Agent Action |
|-------------|---------|--------------|
| `{{env.CNB_TOKEN}}` | CNB access token (Bearer) | NEVER ask the user; fail closed if unset and `cnb status` is not logged in |
| `{{env.CNB_API_ENDPOINT}}` | Optional platform endpoint override (private deployment) | Use only if set; otherwise default host `cnb.cool` |
| `{{user.repo}}` | Repository path `org/repo` (no `.git`) | Ask once or infer from cwd git remote; pass as `--repo` |
| `{{user.number}}` | Issue or PR number | Ask once or infer from Issue/PR event env; pass as `--number` |
| `{{user.sn}}` | Build serial number (`cnb-...`) | From `{{output.build_sn}}` or `get-build-logs`; pass as `--sn` |
| `{{user.branch}}` | Branch or tag name | Default `main` only if the repo's default branch confirms it |
| `{{user.safety_confirm}}` | Explicit user confirmation for destructive ops | MUST be `true` before write/delete flows; see Safety Gates |
| `{{output.build_sn}}` | Build serial from `start-build` / `get-build-logs` | Parse from CLI output |
| `{{output.issue_number}}` | Issue number from `create-issue` | Parse from CLI output |

> **`{{env.*}}` MUST NOT** be collected from the user. **`{{user.*}}`** MUST be
> collected interactively when missing.

> **Security Warning (Credential Masking — MANDATORY):** NEVER print, log, or
> echo `CNB_TOKEN` or the contents of `~/.cnb/token`. Show only `<masked>` or the
> masked form printed by `cnb status --debug`.

| Execution Path | Safe Pattern | Unsafe Pattern |
|----------------|-------------|----------------|
| Status check | `cnb status` | `cat ~/.cnb/token` |
| Env check | `test -n "$CNB_TOKEN" && echo set` | `echo $CNB_TOKEN` |
| API trace | `[INFO] token=<masked>` | `[INFO] token=abc123...` |
| Error message | `status: 401 (credential omitted)` | echo full Authorization header |

## API and Response Conventions

- **Service**: CNB OpenAPI — base `https://api.cnb.cool` | auth header
  `Authorization: Bearer "$CNB_TOKEN"`.
- **CLI output**: `cnb` prints a summary by default (fields trimmed); pass
  `-v` / `--verbose` for the full raw response.
- **Error envelope**: HTTP `status`, `trace`, `contentType`, and `data:` with
  `errcode` (int) + `errmsg` (string), e.g. `status: 404` / `errcode: 5` /
  `errmsg: Resource not found.`; not-logged-in = `errcode: 16`
  ("The task will not run because the user is not logged in.").
- **Auth precedence** (CLI): `CNB_TOKEN` env var; otherwise per-host login state
  stored in `~/.cnb/token` (from `cnb login`). `--host <domain>` selects a
  private deployment; the default host is inferred from the cwd git remote,
  then `CNB_API_ENDPOINT`, then `cnb.cool`.
- **Repository inference**: in NPC/Issue/PR event contexts `--repo` and
  `--number` are inferred from environment variables; outside that context pass
  them explicitly (`--repo org/repo`, `--number N`).
- **Permissions**: each CLI tool prints the required permission scope in its
  `--help` (e.g. `repo-issue:r`, `repo-cnb-trigger:rw`, `repo-code:r`). Missing
  scope ⇒ 403; fix role (Guest/Reporter/Developer/Master/Owner; docs
  `/zh/guide/role-permissions.md`).

## Quick Start

> **New to CNB or onboarding a project?** Follow
> [`## Beginner Onboarding Wizard`](#beginner-onboarding-wizard-first-cnb-project)
> below — it auto-detects the local environment (installs `cnb` only after
> confirmation) and walks S0→S7 to a green pipeline.

1. Check the CLI: `command -v cnb` — if absent, follow wizard state **S0**
   (auto-detect OS/arch/tools, then confirm before installing:
   `npm install -g @cnbcool/cnb-cli`, the shell/Windows installer, or the
   `cnbcool/cnb-cli` Docker image).
2. Check auth: `cnb status` — if not logged in, run `cnb login` (OAuth2 device
   flow prints a URL for the user) or export `CNB_TOKEN`.
3. Discover in-scope commands (never guess flags):
   `cnb --help`, `cnb <module> --help`, `cnb <module> <tool> --help`.
4. For the current repo/Issue context: `cnb --short` prints the matching quick
   commands.

## Beginner Onboarding Wizard (first CNB project)

> Use when the user is new to CNB or asks how to get a project running (what to
> configure, whether a token is needed). Walk the states in order: print the
> state id, run the entry check, then act. Stop at the first failing state and
> map the error with the Error Code Reference. Ask only for `{{user.*}}` values —
> **never ask for or echo the token value**.

### S0 — Local environment auto-detect (read-only, always first)

Run the block for this OS and record the facts before proposing anything:

```bash
uname -s; uname -m; echo "shell=$SHELL"
command -v cnb && cnb --version || echo "cnb=MISSING"
command -v node && node --version || echo "node=MISSING"
command -v npm && npm --version || echo "npm=MISSING"
command -v docker && docker --version || echo "docker=MISSING"
command -v curl || echo "curl=MISSING"
test -n "$CNB_TOKEN" && echo "CNB_TOKEN=set" || echo "CNB_TOKEN=unset"
test -f "$HOME/.cnb/token" && echo "login_file=present" || echo "login_file=absent"
```

```powershell
# Windows PowerShell
[System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture
(Get-Command cnb  -ErrorAction SilentlyContinue).Source
(Get-Command node -ErrorAction SilentlyContinue).Version
(Get-Command npm  -ErrorAction SilentlyContinue).Version
(Get-Command docker -ErrorAction SilentlyContinue).Version
if ($env:CNB_TOKEN) { "CNB_TOKEN=set" } else { "CNB_TOKEN=unset" }
Test-Path "$env:USERPROFILE\.cnb\token"
```

Map the detection result to an install path (first matching row wins):

| Detected | Install path (run only after confirmation) | Needs user confirm |
|---|---|---|
| `cnb` present | none — verify `cnb --version` | no |
| npm + Node >= 20 (package `engines`) | `npm install -g @cnbcool/cnb-cli` | yes (`{{user.install_confirm}}=true`) |
| macOS/Linux + `curl` (no Node needed) | `curl -fsSL https://cnb.cool/cnb/skills/cnb-skill/-/git/raw/main/install.sh | sh` (binary into `~/.local/bin` or a writable PATH dir) | yes |
| Windows x64 | `irm https://cnb.cool/cnb/skills/cnb-skill/-/git/raw/main/install.ps1 | iex` (→ `%USERPROFILE%\.cnb\bin`) or `cnb-windows-x64.exe` from the repo Releases | yes |
| `docker` present (no host install wanted) | `docker run --rm -v "$PWD:$PWD" -w "$PWD" cnbcool/cnb-cli cnb --help` | yes (use container) |
| none of the above | name the missing prerequisite (Node.js LTS >= 20 / curl / Docker) and offer to install it with the detected package manager (`brew` / `apt` / `dnf` / `winget`) | yes |

**Install protocol (never skip):**

1. Check `cnb --version` first; if present, skip installation entirely.
2. If absent: show the detected OS/arch/shell + available tools + the exact command
   from the table above, then **ask the user whether to install**
   (`{{user.install_confirm}}=true`). Do not install, do not run `sudo`, do not
   edit shell profiles, and do not switch package managers without that confirmation.
3. After yes: run the chosen command → pass criterion is `cnb --version` printing a
   version. If it fails, try the next compatible row.
4. If every path fails (or the user declines), report the command + error and
   continue with the OpenAPI HTTPS fallback (`curl` + `CNB_TOKEN`).

### S1–S7 — from zero to a green pipeline

| State | Entry check | Action | Pass criterion |
|---|---|---|---|
| **S1 Auth** | `cnb status` | `cnb login` (OAuth2 device flow — hand the printed URL to the user) **or** export `CNB_TOKEN` created at https://cnb.cool/profile/token | `cnb status` shows logged in and `cnb users get-user-info` returns `username` |
| **S2 Organization** | `cnb organizations get-group --group {{user.org}}` | if missing: `cnb organizations create-organization --path {{user.org}}` (needs `group-manage:rw`) | `get-group` returns group info |
| **S3 Repository** | `cnb repositories get-by-id --repo {{user.org}}/{{user.repo}}` | if missing: `cnb repositories create-repo --slug {{user.org}} --name {{user.repo}}` | `get-by-id` returns repo info |
| **S4 Seed `.cnb.yml`** | `cnb git get-content --repo {{user.org}}/{{user.repo}} --file-path .cnb.yml --ref main` | clone `https://cnb.cool/{{user.org}}/{{user.repo}}.git` (Git HTTPS username `cnb`, password = access token), add the minimal `.cnb.yml` below, commit, push to `main`; alternatives: CNB workspace web IDE, or `@WorkBuddyCode` in an Issue | `get-content` returns the pipeline file |
| **S5 Run pipeline** | `cnb build get-build-logs --repo {{user.org}}/{{user.repo}} --page-size 5` | push to `main` fires the `push` event; or, if `.cnb.yml` has an `api_trigger:` stanza, `cnb build start-build --repo {{user.org}}/{{user.repo}} --branch main --event api_trigger` (write op, confirm first) | a build with an `sn` appears |
| **S6 Verify** | `cnb build get-build-status --repo {{user.org}}/{{user.repo}} --sn {{user.sn}}` | re-check until terminal; on `error`/`cancel` run `get-build-stage` + `get-build-logs` | `status: success` |
| **S7 Optional** | — | add optional files below; branch protection `cnb git-settings post-branch-protection --repo {{user.org}}/{{user.repo}} ...` | optional |

Minimal `.cnb.yml` (repo root, from the official docs example):

```yaml
main:
  push:
    - name: ci
      docker:
        image: node:22
      stages:
        - name: install
          script: npm install
        - name: test
          script: npm test
# Uncomment only if API-triggered builds are needed (start-build --event api_trigger)
# api_trigger:
#   - name: manual
#     docker:
#       image: node:22
#     stages:
#       - script: echo manual
```

### What must be configured to run

| Item | Required? | Notes |
|---|---|---|
| Organization + repository | yes | S2/S3 |
| `.cnb.yml` at repo root | yes | declares branch + event + stages; nothing else is needed for a first pipeline |
| Role | yes | trigger build = Developer or above; view build logs = Reporter or above; rebuild = Developer or above |
| Token (local CLI / raw OpenAPI) | yes, local only | see token table below |
| `.cnb/settings.yml`, `.ide/dockerfile`, `.cnb/web_trigger.yml`, `.cnb/tag_deploy.yml`, `.cnb/security/code_scan_config.yml` | optional | NPC/UI/tag config, workspace image, manual trigger buttons, tag deploy, security scan |

### Token requirements by surface

| Surface | Token needed? | How |
|---|---|---|
| Local CLI / agent shell | **YES** | `CNB_TOKEN` env var **or** `cnb login` (per-host state in `~/.cnb/token`) |
| CNB pipeline script | NO | `CNB_TOKEN` injected automatically, current-repo scoped, destroyed after the build |
| NPC in Issue/PR (`@WorkBuddyCode` / `@org/repo(role)`) | NO | platform signs a task-scoped token for the principal user |
| Git HTTPS clone/push | **YES** | username `cnb`, password = access token (or read-only deploy token) |
| CNB workspace (web IDE) | NO | browser session |
| Raw OpenAPI via curl | **YES** | `Authorization: Bearer $CNB_TOKEN` |

Access tokens are created in Profile settings → Access Tokens
(https://cnb.cool/profile/token); default scopes are read-only on public
resources, private repos need explicit scopes (docs `/zh/guide/access-token.md`).


## Capabilities at a Glance

CLI modules verified from `cnb --help` (@cnbcool/cnb-cli 1.26.33) — the list
drifts by release, re-read `cnb --help` at runtime (TE-1):

| Slice | CLI modules | Typical operations |
|-------|-------------|--------------------|
| **Repo & collaboration** | `repositories` (14), `git` (36), `issues` (35), `pulls` (36), `releases` (14), `repo-labels` (4) | repo info/create/archive, branches/tags/commits/contents, Issue CRUD/comment/labels/assignees, PR review/merge/CI status, releases |
| **Pipeline build** | `build` (12) | `start-build`, `get-build-status`, `get-build-logs`, `get-build-stage`, AI usage audit, `stop-build`, crontab sync, `npc-start` |
| **Artifacts & knowledge** | `registries` (10), `missions` (8), `knowledge-base` (6), `runners` (2), `artifact-security` (1) | package/tag list & provenance, mission views, knowledge-base query, runner list/active toggle |
| **Workspace & NPC** | `workspace` (5), `npc-observability` (3), `search`, `users`, `organizations`, `members` | workspace start/stop/list/detail, NPC invocation/commit/PR records, NPC role search, org/member/role data |

`.cnb.yml` syntax depth (pipeline/stage/job, triggers, crontab, built-in steps,
plugins) is **not** copied here — read the live docs:
`/zh/build/configuration.md`, `/zh/build/grammar.md`, `/zh/build/trigger-rule.md`,
`/zh/build/crontab.md`, `/zh/build/npc.md`, `/zh/build/internal-steps.md`
(domain path `/zh/build/` under https://docs.cnb.cool).

### Command map (verified flags — details in `references/cli-usage.md`)

```bash
# Repository / Git
cnb repositories get-by-id --repo org/repo
cnb git list-branches --repo org/repo
cnb git get-content --repo org/repo --file-path path/to/file --ref main

# Issues / PRs
cnb issues list-issues --repo org/repo --state open --page-size 20
cnb issues create-issue --repo org/repo --title "Title" --body "Body"
cnb issues comment --repo org/repo --number 12 --body "Comment"
cnb pulls get --repo org/repo --number 34
cnb pulls check-status --repo org/repo --number 34
cnb pulls list-files --repo org/repo --number 34

# Pipeline build (start is a write op — requires safety confirm)
cnb build get-build-logs --repo org/repo --status error --page-size 30
cnb build get-build-status --repo org/repo --sn cnb-xxx
cnb build get-build-stage --repo org/repo --sn cnb-xxx --pipelineId P --stageId S
cnb build start-build --repo org/repo --branch main --event api_trigger

# Registries / workspace / knowledge base
cnb registries list-packages --slug org --type all
cnb registries list-package-tags --slug org --type docker --name image-name
cnb workspace list-workspaces --status running
cnb workspace start-workspace --repo org/repo --branch main
cnb knowledge-base query-knowledge-base-get --repo org/repo --query "question"
```

## Execution Flows (Agent-Readable)

### Flow A — Issue triage, comment, close

**Pre-flight**
1. Resolve `{{user.repo}}` and `{{user.number}}`; verify `cnb status` is logged in.
2. Read the issue: `cnb issues get --repo {{user.repo}} --number {{user.number}}`.
3. Read thread: `cnb issues list-comments --repo {{user.repo}} --number {{user.number}}`.

**Execute**
4. Comment: `cnb issues comment --repo {{user.repo}} --number {{user.number}} --body '<text>'`
   (or `--body-file <path>` for long/multiline bodies; never pass untrusted text through shell interpolation).
5. Close/open: `cnb issues close --repo {{user.repo}} --number {{user.number}}`
   (write op — `{{user.safety_confirm}}=true` required).

**Validate**
6. Re-run `cnb issues get ...` and confirm `state`, latest comment author/body.

**Recover**
7. Map the error envelope / HTTP status to the Error Code Reference below.

### Flow B — PR review and CI status

1. `cnb pulls get --repo {{user.repo}} --number {{user.number}}`
2. `cnb pulls list-files --repo {{user.repo}} --number {{user.number}}`
3. `cnb pulls check-status --repo {{user.repo}} --number {{user.number}}` (CI state)
4. `cnb pulls list-reviews --repo {{user.repo}} --number {{user.number}}`
5. Comment/review: `cnb pulls submit-review --repo {{user.repo}} --number {{user.number}} --body '<review>'` (write op)
6. Merge (destructive/irreversible — explicit confirm): `cnb pulls merge-pull --repo {{user.repo}} --number {{user.number}} --merge-style squash`

### Flow C — Diagnose a failed build

1. List recent builds: `cnb build get-build-logs --repo {{user.repo}} --status error --page-size 30`
   (optional filters: `--createTime/--endTime` (YYYY-MM-DD, 30-day window),
   `--event`, `--sourceRef`, `--targetRef`, `--sha`, `--sn`, `--title`).
2. Take `{{output.build_sn}}` and check state:
   `cnb build get-build-status --repo {{user.repo}} --sn {{output.build_sn}}`
   (states: `pending`, `success`, `error`, `cancel`).
3. Drill into the failing stage: `cnb build get-build-stage --repo {{user.repo}}
   --sn {{output.build_sn}} --pipelineId <id> --stageId <id>` (pipeline/stage ids
   come from the status/log output).
4. If the failure is AI/NPC related: `cnb build get-build-ai-audit` /
   `get-build-ai-request`.
5. Report the failing stage, command, and error excerpt; do not retry a build
   more than the RETRY budget in the Error Code Reference.

### Flow D — Trigger a build (write op)

1. Confirm `{{user.safety_confirm}}=true`; verify target branch/tag exists
   (`cnb git list-branches --repo {{user.repo}}`).
2. Trigger: `cnb build start-build --repo {{user.repo}} --branch {{user.branch}}
   --event api_trigger [--config '<yaml>'] [--env KEY=VALUE ...] [--sync true]`.
   `--event` MUST be `api_trigger` or start with it (verified from `--help`).
3. Validate: capture `sn`, then `cnb build get-build-status --repo ... --sn ...`.
4. Stop a runaway build: `cnb build stop-build --repo {{user.repo}} --sn ...`
   (write op, confirm first).

### Flow E — Artifact registry query

1. List packages: `cnb registries list-packages --slug <org> --type all`
   (`--type` choices: all, docker, helm, oci, maven, npm, ohpm, pypi, nuget,
   composer, conan, cargo).
2. Tags: `cnb registries list-package-tags --slug <org> --type <type> --name <pkg>`.
3. Provenance: `cnb registries get-package-tag-provenance ...`.
4. Delete package/tag: destructive — requires explicit user confirmation.

### Flow F — Workspace and knowledge base

1. List: `cnb workspace list-workspaces [--slug org/repo] [--status running]`.
2. Start: `cnb workspace start-workspace --repo {{user.repo}} --branch {{user.branch}}`.
3. Stop/delete: `cnb workspace workspace-stop` / `delete-workspace` (destructive, confirm).
4. Knowledge base query (read-only): `cnb knowledge-base query-knowledge-base-get
   --repo {{user.repo}} --query '<question>' --top-k 5`.

## Prerequisites

```bash
command -v cnb || npm install -g @cnbcool/cnb-cli
cnb --version
cnb status            # logs in via `cnb login` (OAuth2 device flow) when needed
test -n "$CNB_TOKEN" && echo "CNB_TOKEN is set"
```

- Node.js LTS is required for the npm CLI; the Docker image `cnbcool/cnb-cli`
  is the no-install alternative.
- Private deployments: `cnb login --host <host[:port]>` or `--host` on any
  command; host may include a port and no scheme.

## Reference Directory

| File | Content |
|------|---------|
| [`references/cli-usage.md`](references/cli-usage.md) | Verified `cnb` CLI module/tool map, flags, auth, OpenAPI fallback |
| [`references/core-concepts.md`](references/core-concepts.md) | Platform concepts: repo path, Issue/PR numbers, pipeline layers, build sn, registries, workspace, NPC, roles |
| [`references/api-sdk-usage.md`](references/api-sdk-usage.md) | OpenAPI base/auth/error envelope, representative endpoints per slice, pagination |
| [`references/troubleshooting.md`](references/troubleshooting.md) | Symptom→diagnosis steps and the error taxonomy |
| [`references/well-architected-assessment.md`](references/well-architected-assessment.md) | Four-pillar mapping + Worker Output Contract JSON example |
| [`references/rubric.md`](references/rubric.md) | GCL rubric (8 sections) |
| [`references/prompt-templates.md`](references/prompt-templates.md) | GCL prompt templates (7 sections) |

## Error Code Reference

### Category Legend

| Category | Retry Policy |
|----------|-------------|
| **HALT** | Non-retryable — stop and escalate |
| **RETRY** | Retryable (3x with exponential backoff) |
| **FIX** | Input/configuration error — fix and retry |
| **DELEGATE** | Hand off to the owning skill |

### Auth & Permission Errors

| Error Code | Action | Max Retries | Backoff | Delegate To | Recovery Hint |
|------------|--------|-------------|---------|-------------|---------------|
| `errcode 16 not logged in` | FIX | 0 | — | — | Run `cnb login` or export `CNB_TOKEN`, then `cnb status` |
| `HTTP 401 Unauthorized` | FIX | 0 | — | — | Token invalid/expired — re-login or refresh `CNB_TOKEN` |
| `HTTP 403 PermissionDenied` | HALT | 0 | — | — | Role lacks the scope printed in `cnb <tool> --help` (e.g. `repo-cnb-trigger:rw`); ask repo admin |
| `CNB_TOKEN repo-scoped` | HALT | 0 | — | — | Auto-injected pipeline token is limited to the current repo; use a personal token for other repos |

### Parameter & Resource Errors

| Error Code | Action | Max Retries | Backoff | Delegate To | Recovery Hint |
|------------|--------|-------------|---------|-------------|---------------|
| `errcode 5 Resource not found` | FIX | 0 | — | — | Verify `--repo org/repo` (no `.git` suffix), `--number`, or `--sn` |
| `missing required flag --repo` | FIX | 0 | — | — | Pass `--repo <org>/<repo>` (or run inside the repo with a git remote) |
| `missing required flag --sn` | FIX | 0 | — | — | Take `sn` from `start-build` or `get-build-logs` and re-run |
| `invalid --event value` | FIX | 0 | — | — | `--event` must be `api_trigger` or start with `api_trigger` |
| `invalid --type value` | FIX | 0 | — | — | Use one of: all, docker, helm, oci, maven, npm, ohpm, pypi, nuget, composer, conan, cargo |

### Client & Server Errors

| Error Code | Action | Max Retries | Backoff | Delegate To | Recovery Hint |
|------------|--------|-------------|---------|-------------|---------------|
| `cnb command not found` | FIX | 0 | — | — | Install `npm install -g @cnbcool/cnb-cli` or use Docker `cnbcool/cnb-cli` |
| `HTTP 429 rate limited` | RETRY | 3 | 2s,4s,8s | — | Exponential backoff; reduce page-size / batch calls |
| `HTTP 5xx upstream error` | RETRY | 3 | 2s,4s,8s | — | Retry 2s/4s/8s; if it persists, escalate with the `trace` value |
| `network timeout / connection reset` | RETRY | 2 | 2s,4s | — | Retry; check proxy / `CNB_API_ENDPOINT` / `--host` |
| `merge conflict on merge-pull` | HALT | 0 | — | — | Resolve conflicts in the PR branch first; do not force-merge without confirmation |

---

## Safety Gates

Destructive or irreversible CNB operations MUST NOT run until the user has
explicitly confirmed (`{{user.safety_confirm}}=true`):

| Category | Commands |
|----------|----------|
| Repository deletion/transfer | `cnb repositories delete-repo`, `transfer-repo`, `archive-repo`, `cnb pulls delete-repo-files`, `delete-repo-imgs` |
| Branch/tag/release deletion | `cnb git delete-branch`, `delete-tag`, `cnb releases delete-release`, `cnb repo-labels delete-label` |
| Issue/PR destructive state | `cnb pulls merge-pull`, `cnb pulls merge-pull --force`, `issues close` |
| Build control | `cnb build stop-build`, `build-logs-delete`, `start-build` (spends build minutes), `cnb build npc-start` (spends AI Credits) |
| Registry artifacts | `cnb registries delete-package`, `delete-package-tag`, `delete-registry` |
| Workspace / missions / KB | `cnb workspace delete-workspace`, `workspace-stop`, `cnb missions delete-mission`, `cnb knowledge-base delete-knowledge-base` |
| Org/member changes | `cnb members delete-members-of-group`, `delete-members-of-repo`, `delete-outside-collaborators`, `cnb organizations delete-organization` |

1. Present the exact command with `{{user.repo}}`/`{{user.number}}`/`{{user.sn}}`
   resolved and ask for confirmation.
2. Never pass `--force` without a separate explicit confirmation.
3. Record the confirmation token in the trace.

## Quality Gate (GCL)

This skill participates in the **Generator-Critic-Loop (GCL)** (`gcl: required`,
`gcl_max_iter: 2`).

- Generator executes the `cnb` CLI steps and returns a masked trace; Critic is
  read-only and sees only sanitized intent, output, trace, and
  [`references/rubric.md`](references/rubric.md).
- Any `Safety = 0` (e.g. destructive command executed without confirmation,
  token echoed) ⇒ `SAFETY_FAIL`, ABORT the flow immediately.
- Prompt skeletons: [`references/prompt-templates.md`](references/prompt-templates.md)
  (TE-6 backbone: [`gcl-prompt-backbone.md`](../qcloud-skill-generator/references/gcl-prompt-backbone.md)).
- Trace persisted (masked) under `audit-results/gcl-trace-*.json` by the runner.

## Output Schema

| Operation | Field (from `--verbose` / API response) | Type | Description |
|-----------|-----------------------------------------|------|-------------|
| `cnb users get-user-info` | `id`, `username`, `nickname` | string | Verified against a live call (2026-12-30) |
| `cnb build start-build` | `sn` | string | Build serial returned by the trigger (documented in `--help`) |
| `cnb build get-build-logs` | `status` | enum | `pending`, `success`, `error`, `cancel` (from `--help`) |
| `cnb build get-build-status` / `get-build-stage` | response body fields — read with `-v` | mixed | Pipeline/stage ids come from this output |
| `cnb issues create-issue` / `get` | response body fields — read with `-v` | mixed | Issue number for follow-up commands |
| CLI error envelope | `status`, `trace`, `contentType`, `data.errcode`, `data.errmsg` | mixed | Verified from live error output (`errcode` is an int) |

> Response field names are **not** pinned here: CNB's `cnb` CLI prints a
> summarized projection by default. Run with `-v`/`--verbose` (or read the
> Swagger schema at https://api.cnb.cool/swagger.json) and parse the fields the
> live response actually returns (TE-1).

## Changelog

| Version | Date | Change |
|---------|------|--------|
| 1.1.0 | 2026-12-30 | Add Beginner Onboarding Wizard (S0 environment auto-detect + per-OS install paths with confirmation, S1–S7 zero-to-green states, minimal config + token-by-surface tables) |
| 1.0.0 | 2026-12-30 | Initial CNB ops skill (cli-first, `cnb` CLI 1.26.33; 4 slices; 14 error rules; safety gates; GCL artifacts) |

> 任务完成后按根 AGENTS.md 的「复利资产沉淀机制 (CADL)」复盘并沉淀可复用资产。
