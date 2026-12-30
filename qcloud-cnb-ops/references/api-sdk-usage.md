# CNB OpenAPI Usage

CNB exposes its own HTTP OpenAPI — **not** a `tccli` service and **not** part of
`tencentcloud-sdk-python`. The `cnb` CLI is the primary path (see
[`cli-usage.md`](cli-usage.md)); this file documents the raw HTTP fallback and
the response/error contract.

## Service

| Item | Value |
|---|---|
| Base URL | `https://api.cnb.cool` (docs page + Swagger UI at the same origin) |
| Swagger JSON | `https://api.cnb.cool/swagger.json` (Swagger 2.0; 214 paths / 284 operations / 34 distinct operation tag labels, verified 2026-12-30) |
| Auth | Header `Authorization: Bearer <CNB_TOKEN>` (`securityDefinitions.BearerAuth`) |
| Content type | JSON; errors come as `application/vnd.cnb.api+json` |
| Platforms | Public `cnb.cool`; private deployments use their own host (`--host` / `CNB_API_ENDPOINT`) |

## Error envelope

```json
{"errcode": 5, "errmsg": "Resource not found."}
```

`errcode 16` = not logged in ("The task will not run because the user is not
logged in."). HTTP status accompanies the envelope; the `cnb` CLI prints
`status:`, `trace:` (trace id for escalation), `contentType:`, and `data:` with
`errcode` / `errmsg`.

| HTTP | Typical cause | Handling |
|---|---|---|
| 401 | missing/invalid token | re-auth (`cnb login` or refresh `CNB_TOKEN`) |
| 403 | token scope lacks the required permission (printed as the permission line in `cnb <tool> --help`) | check role / scope; do not retry |
| 404 | wrong `--repo`, `--number`, `--sn`, `--slug` | fix identifiers |
| 429 | rate limit | exponential backoff |
| 5xx | platform error | retry, then escalate with `trace` |

## Path conventions (from Swagger)

- Repository-scoped resources live under `/{repo}/-/…` where `{repo}` is
  `org/repo`; organization-scoped under `/{slug}/-/…`; user-scoped under
  `/user/…` or `/users/{username}/…`.
- Pagination: `page` (≥1) and `page_size` (or `page-size` in CLI).
- Issue/PR numbers are path parameters (`/issues/{number}`).

## Representative endpoints by slice

### Repositories and Git

| Method | Path | Purpose |
|---|---|---|
| GET | `/{repo}` | repository info |
| PATCH | `/{repo}` | update repository |
| GET | `/{repo}/-/git/branches` | list branches |
| POST | `/{repo}/-/git/branches` | create branch |
| GET | `/{repo}/-/git/contents/{file_path}` | file content |
| GET | `/{repo}/-/git/commits` | commit list |
| GET | `/{repo}/-/git/compare/{base_head}` | compare commits |
| GET | `/{repo}/-/git/tags` | tag list |

### Issues

| Method | Path | Purpose |
|---|---|---|
| GET | `/{repo}/-/issues` | list issues |
| POST | `/{repo}/-/issues` | create issue |
| GET | `/{repo}/-/issues/{number}` | issue detail |
| PATCH | `/{repo}/-/issues/{number}` | update issue (state/title/body) |
| GET | `/{repo}/-/issues/{number}/comments` | list comments |
| POST | `/{repo}/-/issues/{number}/comments` | post comment |
| POST | `/{repo}/-/issues/{number}/labels` | add labels |

### Pull requests

| Method | Path | Purpose |
|---|---|---|
| GET | `/{repo}/-/pulls` | list PRs |
| POST | `/{repo}/-/pulls` | create PR |
| GET | `/{repo}/-/pulls/{number}` | PR detail |
| GET | `/{repo}/-/pulls/{number}/files` | changed files |
| GET | `/{repo}/-/pulls/{number}/commit-statuses` | CI status |
| GET | `/{repo}/-/pulls/{number}/reviews` | reviews |
| POST | `/{repo}/-/pulls/{number}/reviews` | submit review |
| PUT | `/{repo}/-/pulls/{number}/merge` | merge PR |

### Build / pipeline

| Method | Path | Purpose |
|---|---|---|
| POST | `/{repo}/-/build/start` | trigger a build (`event` must be `api_trigger`) |
| GET | `/{repo}/-/build/status/{sn}` | build status |
| GET | `/{repo}/-/build/logs` | build history (filters: date range, status, event, ref) |
| GET | `/{repo}/-/build/logs/stage/{sn}/{pipelineId}/{stageId}` | stage detail |
| POST | `/{repo}/-/build/stop/{sn}` | stop a build |
| POST | `/{repo}/-/build/crontab/sync/{branch}` | sync crontab |
| GET | `/{repo}/-/build/logs/ai-audit/{sn}/{pipelineId}` | AI usage audit |

### Registries / workspace / knowledge base / missions

| Method | Path | Purpose |
|---|---|---|
| GET | `/{slug}/-/packages` | list packages |
| GET | `/{slug}/-/packages/{type}/{name}/-/tags` | list tags |
| GET | `/{slug}/-/packages/{type}/{name}/-/tag/{tag}/provenance` | tag provenance |
| GET | `/workspace/list` | list workspaces |
| POST | `/{repo}/-/workspace/start` | start workspace |
| POST | `/workspace/stop` | stop workspace |
| GET | `/{repo}/-/knowledge/base/query` | query knowledge base |
| GET | `/{slug}/-/missions` | list missions |
| POST | `/{slug}/-/missions` | create mission |

## Fallback recipes

```bash
# List open issues (fallback when `cnb` CLI is not installed)
curl -sS -H "Authorization: Bearer $CNB_TOKEN" \
  "https://api.cnb.cool/<org>/<repo>/-/issues?page=1&page_size=20&state=open"

# Query build status for a serial
curl -sS -H "Authorization: Bearer $CNB_TOKEN" \
  "https://api.cnb.cool/<org>/<repo>/-/build/status/<sn>"

# Trigger a build
curl -sS -X POST -H "Authorization: Bearer $CNB_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"branch":"main","event":"api_trigger"}' \
  "https://api.cnb.cool/<org>/<repo>/-/build/start"
```

## MCP alternative

`npx -y @cnbcool/cnb-cli@latest mcp` exposes `cnb_run` (arbitrary `cnb` argv),
`cnb_guide` (on-demand `.cnb.yml`/diagnosis guidance), `cnb_status`, `cnb_login`,
`cnb_logout`. Use when the runtime has no local CLI install.
