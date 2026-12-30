# CNB CLI Usage

> Verified 2026-12-30 against `@cnbcool/cnb-cli` 1.26.33 (`cnb --help`, module
> `--help`, tool `--help`). Tool counts and flags drift per release — re-read
> `cnb --help` / `cnb <module> --help` at run time (TE-1).

## Install and auth

```bash
npm install -g @cnbcool/cnb-cli     # or run the Docker image cnbcool/cnb-cli
cnb --version
cnb login                            # OAuth2 device authorization flow (prints a URL)
cnb login --host cnb.example.com     # private deployment (host may carry a port)
cnb status                           # token present / expired
cnb status --debug                   # token source + masked token
cnb logout [--host <domain>]
```

Auth precedence: `CNB_TOKEN` env var → per-host login state in `~/.cnb/token`.
Host precedence: `--host` → git remote host of cwd → `CNB_API_ENDPOINT` →
`cnb.cool`. Inside CNB pipelines `CNB_TOKEN` is injected automatically and is
scoped to the current repository unless a personal token is used.

## Global conventions

| Convention | Detail |
|---|---|
| Repo argument | `--repo <org>/<repo>` — no `.git` suffix; required for most tools |
| Issue/PR shortcuts | `cnb issues get|list-comments|comment|close|open`, `cnb pulls get|list-files|list-commits|list-comments|comment|list-labels|add-labels|check-status|list-reviews|submit-review|list-assignees` — `--repo` and `--number` are optional and default to current Issue/PR env vars inside NPC pipelines |
| Output | Default summary; `-v` / `--verbose` prints the full raw response |
| Multi-line body | `--body-file <path>` for issue/PR bodies; single-quoted `--body '<text>'` for short text |
| Discovery | `cnb --short` (quick commands for the current repo/event), `cnb <module> --help`, `cnb <module> <tool> --help` |
| Permissions | Each tool help starts with a permission line naming the required scope (e.g. `repo-issue:r`, `repo-cnb-trigger:rw`, `repo-code:r`) |
| Error output | `status:` (HTTP), `trace:` (trace id), `contentType:`, `data:` (`errcode`, `errmsg`) |

## Module map (34 modules, `cnb --help`)

| Module | Tools | Notes |
|---|---|---|
| `repositories` | 14 | `get-repos`, `get-by-id`, `create-repo`, `update-repo`, `delete-repo`, `archive-repo`, `transfer-repo`, `list-forks-repos`, pinned repos, group sub-repos |
| `git` | 36 | `list-branches`, `create-branch`, `delete-branch`, `list-tags`, `create-tag`, `list-commits`, `get-commit`, `get-content`, `get-raw`, `get-head`, `get-compare-commits`, branch locks, commit annotations/assets |
| `issues` | 35 | `list-issues`, `create-issue`, `get-issue`, `update-issue`, `list-issue-comments`, `post-issue-comment`, labels/assignees/revisions, shortcuts `get`, `list-comments`, `comment`, `close`, `open`, `list-labels`, `add-labels`, `list-assignees`, `add-assignees`, `upload-file`, `upload-image` |
| `pulls` | 36 | `list-pulls`, `post-pull`, `get-pull`, `patch-pull`, `merge-pull`, `list-pull-files`, `list-pull-commits`, `list-pull-reviews`, `post-pull-review`, `list-pull-commit-statuses`, shortcuts `get`, `list-files`, `list-commits`, `list-comments`, `comment`, `list-labels`, `add-labels`, `check-status`, `list-reviews`, `submit-review`, `list-assignees` |
| `releases` | 14 | `list-releases`, `post-release`, `get-latest-release`, `get-release-by-tag`, asset upload |
| `build` | 12 | `start-build`, `get-build-status`, `get-build-logs`, `get-build-stage`, `get-build-ai-audit`, `get-build-ai-request`, `get-build-ai-request-detail`, `build-logs-delete`, `build-runner-download-log`, `build-crontab-sync`, `stop-build`, `npc-start` |
| `registries` | 10 | `list-packages`, `get-package`, `list-package-tags`, `get-package-tag-detail`, `get-package-tag-provenance`, `delete-package`, `delete-package-tag`, `delete-registry`, `get-group-sub-registries` |
| `workspace` | 5 | `list-workspaces`, `start-workspace`, `get-workspace-detail`, `workspace-stop`, `delete-workspace` |
| `missions` | 8 | `get-group-sub-missions`, `create-mission`, `delete-mission`, view config/list |
| `knowledge-base` | 6 | `get-knowledge-base-info`, `query-knowledge-base-get`, `query-knowledge-base` (deprecated), `get-models`, `search-npc`, `delete-knowledge-base` |
| `members` / `organizations` | 26 / 17 | org list/get/update, member access levels, outside collaborators, branch protections |
| `users` / `search` / `skills` | 8 / 1 / 1 | `users get-user-info`; `skills list` (local skills) |
| `runners`, `artifact-security`, `npc-observability`, `repo-labels`, `repo-code-issue`, `repo-contributor`, `git-settings`, `activities`, `starring`, `followers`, `badge`, `assets`, `charge`, `ai`, `authentication`, `event`, `rank`, `mission-resources`, `security` | 1–11 each | supporting modules; read help for flags before use |

## Verified flag samples (from `cnb <module> <tool> --help`)

### Build

| Command | Required flags | Key optional flags | Permission |
|---|---|---|---|
| `cnb build get-build-logs` | `--repo` | `--createTime`, `--endTime` (YYYY-MM-DD, ≤30-day window), `--event`, `--page`, `--page-size`, `--sha`, `--sn`, `--sourceRef`, `--status` (`pending\|success\|error\|cancel`), `--targetRef`, `--title`, `--userId`, `--userName` | `repo-cnb-history:r` |
| `cnb build get-build-status` | `--repo`, `--sn` | — | `repo-cnb-trigger:r` |
| `cnb build get-build-stage` | `--repo`, `--sn`, `--pipelineId`, `--stageId` | — | `repo-cnb-trigger:r` |
| `cnb build start-build` | `--repo` | `--branch`, `--tag`, `--sha`, `--config` (YAML string), `--env KEY=VALUE` (repeatable), `--event` (must be `api_trigger` or prefixed), `--sync`, `--title`, `--data <json>` | `repo-cnb-trigger:rw` |
| `cnb build stop-build` | `--repo`, `--sn` | — | `repo-cnb-trigger:rw` |
| `cnb build npc-start` | `--repo` | `--npc` (`@WorkBuddyCode` or `@group/repo(role)`), `--userPrompt`, `--systemPrompt`, `--branch`, `--tag`, `--sha`, `--sandbox`, `--env`, `--sync`, `--title` | `repo-npc-start:r` |

### Issues / PRs

| Command | Required flags | Key optional flags |
|---|---|---|
| `cnb issues list-issues` | `--repo` | `--page`, `--page-size`, `--state` (`open\|closed`), `--keyword`, `--priority`, `--labels`, `--labels-operator` (`contains_any\|contains_all`), `--authors`, `--assignees`, `--closers`, `--created-time-begin/end`, `--updated-time-begin/end`, `--close-time-begin/end`, `--order-by` |
| `cnb issues create-issue` | `--repo` | `--title`, `--body`, `--body-file`, `--assignees` (repeatable), `--labels` (repeatable), `--priority` (`-2P..P3`), `--start-date`, `--end-date`, `--invisible`, `--work-mode` |
| `cnb issues comment` | — | `--repo`, `--number`, `--body`, `--body-file`, `--work-mode` |
| `cnb pulls get` / `list-files` / `check-status` | — | `--repo`, `--number` (optional in Issue/PR env context) |
| `cnb pulls merge-pull` | `--repo`, `--number` | `--merge-style` (`merge\|squash\|rebase\|fast_forward`), `--commit-title`, `--commit-message`, `--force` |
| `cnb pulls submit-review` | — | `--repo`, `--number`, `--body`, `--comments-*` (repeatable, aligned per comment) |

### Git / repositories / registries / workspace

| Command | Required flags | Notes |
|---|---|---|
| `cnb git list-branches` | `--repo` | `--page`, `--page-size`, `--query` |
| `cnb git create-branch` | `--repo` | `--name`, `--start-point` |
| `cnb git get-content` | `--repo`, `--file-path` | `--ref` (commit sha or branch) |
| `cnb repositories get-repos` | — | `--page`, `--page-size`, `--search`, `--filter-type`, `--role`, `--flags`, `--status`, `--order-by` |
| `cnb repositories create-repo` | `--slug` | `--name`, `--description`, `--visibility` |
| `cnb registries list-packages` | `--slug`, `--type` | `--type` choices: all, docker, helm, oci, maven, npm, ohpm, pypi, nuget, composer, conan, cargo; `--page`, `--page-size`, `--ordering`, `--name` |
| `cnb registries list-package-tags` | `--slug`, `--type`, `--name` | `--page`, `--page-size`, `--ordering`, `--tag-name` |
| `cnb workspace list-workspaces` | — | `--slug`, `--branch`, `--status` (`running\|closed`), `--start`, `--end`, `--page`, `--page-size` |
| `cnb workspace start-workspace` | `--repo` | `--branch` or `--ref` |
| `cnb knowledge-base query-knowledge-base-get` | `--repo`, `--query` | `--top-k` (default 5), `--score-threshold`, `--metadata-filtering-conditions` |

## OpenAPI fallback (no CLI / Node.js unavailable)

Base `https://api.cnb.cool`; every request carries
`Authorization: Bearer "$CNB_TOKEN"`. Use the paths from
https://api.cnb.cool/swagger.json (214 paths / 284 operations; 34 distinct
operation tag labels).

```bash
# Read a repository's issue list (fallback when `cnb` is unavailable)
curl -sS -H "Authorization: Bearer $CNB_TOKEN" \
  "https://api.cnb.cool/<org>/<repo>/-/issues?page=1&page_size=20"

# Trigger a build with an inline pipeline config
curl -sS -X POST -H "Authorization: Bearer $CNB_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"branch":"main","event":"api_trigger"}' \
  "https://api.cnb.cool/<org>/<repo>/-/build/start"
```

Representative paths per slice (verify against live Swagger before use):

| Slice | Path examples |
|---|---|
| Repos / Git | `GET /{repo}`, `GET /{repo}/-/git/branches`, `GET /{repo}/-/git/contents/{file_path}`, `GET /{repo}/-/git/commits` |
| Issues | `GET /{repo}/-/issues`, `POST /{repo}/-/issues`, `GET /{repo}/-/issues/{number}/comments`, `POST /{repo}/-/issues/{number}/comments` |
| Pulls | `GET /{repo}/-/pulls`, `GET /{repo}/-/pulls/{number}/files`, `GET /{repo}/-/pulls/{number}/commit-statuses`, `PUT /{repo}/-/pulls/{number}/merge` |
| Build | `POST /{repo}/-/build/start`, `GET /{repo}/-/build/status/{sn}`, `GET /{repo}/-/build/logs`, `GET /{repo}/-/build/logs/stage/{sn}/{pipelineId}/{stageId}` |
| Registries | `GET /{slug}/-/packages`, `GET /{slug}/-/packages/{type}/{name}/-/tags` |
| Workspace | `GET /workspace/list`, `POST /{repo}/-/workspace/start` |
| Knowledge base | `GET /{repo}/-/knowledge/base`, `GET /{repo}/-/knowledge/base/query` |
| Missions | `GET /{slug}/-/missions`, `POST /{slug}/-/missions` |

## Coverage gap table

| Surface | Status |
|---|---|
| `tccli` | Not available — no `cnb` service (`tccli cnb help` → Invalid choice) |
| `tencentcloud-sdk-python` | Not available — no `tencentcloud.cnb` module |
| CNB CLI (`@cnbcool/cnb-cli`) | Full OpenAPI coverage (all 34 modules) |
| CNB MCP (`npx @cnbcool/cnb-cli mcp`) | Wraps `cnb_run` / `cnb_guide` / `cnb_status` / `cnb_login` / `cnb_logout` |
