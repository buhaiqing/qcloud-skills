# CNB Core Concepts

## Platform identity

- **CNB (Cloud Native Build)** — Tencent Cloud product 1785, public
  platform at `cnb.cool`, OpenAPI at `https://api.cnb.cool`, docs at
  `https://docs.cnb.cool/zh/`.
- Editions: **Community (SaaS)** and **Enterprise** (deployed into a customer
  VPC; `--host` / `CNB_API_ENDPOINT` select the platform).
- Distinct from **CODING DevOps** (`qcloud-cicd-ops` owns that) and from
  tccli-managed Tencent Cloud products.

## Resource path model

| Entity | Identifier | Example |
|---|---|---|
| Organization / group | `slug` | `my-org` |
| Repository | `org/repo` (no `.git`) | `my-org/demo` |
| Issue / Pull | integer `number` | `12` |
| Build | serial `sn` | `cnb-xxx` (from `start-build` / `get-build-logs`) |
| Pipeline / stage | `pipelineId`, `stageId` (inside a build) | from build status/log output |
| Registry | `slug` | group path |

Most `cnb` tools take `--repo <org>/<repo>`; in Issue/PR event contexts (NPC
pipelines) `--repo` and `--number` default to environment variables.

## Code hosting

- Git repositories with branches, tags, commits, compare, branch locks, commit
  annotations/assets, LFS.
- `.cnb/settings.yml` customizes repo UI (NPC roles, auto-tag, workspace button).
- `.cnb/ISSUE_TEMPLATE/` holds issue templates (YAML/Markdown).
- Secret repositories store credentials with strict access control (no local clone).

## Issues and pull requests

- Issues: title/body, state (`open`/`closed`), labels, assignees, priority
  (`-2P` … `P3`), start/end dates, comments, revisions, custom properties,
  attachments/images.
- Pulls: files/commits, comments, reviews (line-level comments), labels,
  assignees, reviewers, commit statuses, merge styles (`merge`, `squash`,
  `rebase`, `fast_forward`).
- NPC: `@WorkBuddyCode` or `@group/repo(role)` mentions in Issue/PR comments
  trigger pipeline events (`issue.comment@npc`, `pull_request.comment@npc`). The
  NPC runs in the Issue/PR repository with a task-scoped token (time-, repo-,
  role-limited; max role Developer) and is billed as cloud-native development
  CPU-hours plus AI Credits. See docs `/zh/build/npc.md`.

## Pipelines (`.cnb.yml`)

- Pipeline-as-code: `.cnb.yml` at the repository root, three layers
  **Pipeline → Stage → Job**, declarative, cross-repo `include`/file references
  supported.
- Events: Git events (push, tag, PR), page/manual events, API triggers
  (`api_trigger` prefix — required for `cnb build start-build --event`), cron
  (`crontab`), Issue events, NPC events.
- Builds run in Docker images specified per job; default environment variables
  include `CNB_*` (branch, PR, token, etc.).
- Build states: `pending`, `success`, `error`, `cancel`.
- Full syntax reference lives in the official docs, not here:
  - `/zh/build/configuration.md` — `.cnb.yml` basics
  - `/zh/build/grammar.md` — pipeline/stage/job grammar
  - `/zh/build/trigger-rule.md` — triggers
  - `/zh/build/crontab.md` — scheduled pipelines
  - `/zh/build/internal-steps.md` — built-in steps
  - `/zh/build/env.md` / `/zh/build/build-in-env.md` — env vars
  - `/zh/build/oidc.md` — OIDC federation to Tencent Cloud

## Cloud-native development (workspace)

- Per user + repo branch cloud container environment (`cnb workspace start-workspace`).
- Default dev image `cnbcool/default-dev-env`, customizable via `.ide/dockerfile`
  or `.cnb.yml`.
- Auto-recycled on heartbeat loss; max lifetime default 18h.

## Artifact registries

- Package types: docker, helm, oci, maven, npm, ohpm, pypi, nuget, composer,
  conan, cargo (from `cnb registries list-packages --type` choices).
- Tag listing, tag provenance, artifact security overview (SCA scan).

## Missions and knowledge base

- **Missions**: cross-repo Issue/PR boards with views (table/board).
- **Knowledge base**: repo-scoped RAG index queried via
  `cnb knowledge-base query-knowledge-base-get` (or docs `/zh/ai/knowledge-base.md`).

## Roles and permissions

- Platform roles: Guest, Reporter, Developer, Master, Owner — docs
  `/zh/guide/role-permissions.md`.
- CLI help prints the required scope per tool (`repo-code:r`, `repo-issue:rw`,
  `repo-cnb-trigger:rw`, `registry-package:r`, `group-resource:r`, …).
- Token sources: personal access token (docs `/zh/guide/access-token.md`),
  deploy token (read-only, docs `/zh/guide/deploy-key.md`), pipeline-injected
  `CNB_TOKEN` (current-repo scoped).

## Environment variables

| Variable | Purpose |
|---|---|
| `CNB_TOKEN` | Bearer token for OpenAPI / CLI (auto-injected in pipelines) |
| `CNB_API_ENDPOINT` | Optional platform host override (private deployment) |
| `CNB_BRANCH`, `CNB_REPO_SLUG`, Issue/PR event vars | Injected in pipeline/NPC contexts; used to infer `--repo` / `--number` |
