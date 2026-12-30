# CNB Troubleshooting

## First-line checks

```bash
command -v cnb || npm install -g @cnbcool/cnb-cli
cnb --version
cnb status                 # token present / expired / source
cnb status --debug         # token source + masked token
cnb --short                # quick commands for current repo/event
```

| Symptom | Likely cause | Fix |
|---|---|---|
| `cnb: command not found` | CLI not installed | `npm install -g @cnbcool/cnb-cli` or use the `cnbcool/cnb-cli` Docker image |
| `errcode 16` / not logged in | no `CNB_TOKEN`, no `~/.cnb/token` | `cnb login` (OAuth2 device flow) or export `CNB_TOKEN` |
| `HTTP 401` | expired / invalid token | re-login; for pipelines confirm `CNB_TOKEN` is injected |
| `HTTP 403` | role lacks the permission scope printed in `cnb <tool> --help` | ask repo/org admin for the role; do not loop-retry |
| `errcode 5` / `HTTP 404` | wrong `--repo` (includes `.git`?), `--number`, `--sn`, `--slug` | re-check the identifier from the list command |
| `missing required flag --repo` | command outside repo/event context | pass `--repo org/repo` |
| `--event` rejected by `start-build` | event not `api_trigger*` | use `--event api_trigger` |
| `HTTP 429` | rate limit | back off exponentially; reduce page-size / parallel calls |
| `HTTP 5xx` | platform error | retry; escalate with the `trace` value printed by the CLI |
| build status `error` / `cancel` | pipeline failed or was stopped | `get-build-stage` on the failing stage; read `get-build-logs` for that `sn` |
| redirect / host mismatch on private deployment | wrong `--host` | `--host host[:port]` or set `CNB_API_ENDPOINT` |
| permission denied in NPC comment flow | NPC token is current-repo scoped and role capped at Developer | use a personal token for cross-repo operations |

## Build failure diagnosis order

1. `cnb build get-build-logs --repo <org>/<repo> --status error --page-size 30`
2. Pick `sn`; `cnb build get-build-status --repo <org>/<repo> --sn <sn>` → `status`
3. `cnb build get-build-stage --repo <org>/<repo> --sn <sn> --pipelineId <p> --stageId <s>`
4. Repeat per failing stage; quote the failing command/step and error excerpt.
5. AI-related failures: `cnb build get-build-ai-audit` / `get-build-ai-request`.

## Configuration syntax questions

Do not guess `.cnb.yml` fields. Read the official docs at runtime:
- https://docs.cnb.cool/zh/build/configuration.md (`.cnb.yml` basics)
- https://docs.cnb.cool/zh/build/grammar.md (pipeline/stage/job grammar)
- https://docs.cnb.cool/zh/build/trigger-rule.md (events)
- https://docs.cnb.cool/zh/build/crontab.md (scheduled pipelines)
- https://docs.cnb.cool/zh/build/npc.md (NPC roles/events)
- https://docs.cnb.cool/zh/build/internal-steps.md (built-in steps)

## Error taxonomy (detail)

| Class | Detection | Action |
|---|---|---|
| Auth | `errcode 16`, HTTP 401 | re-auth; HALT if still failing |
| Permission | HTTP 403, missing scope | HALT; request role change |
| Input | `missing required flag`, invalid enum | FIX flags and retry once |
| Resource | `errcode 5`, HTTP 404 | FIX identifiers |
| Rate limit | HTTP 429 | RETRY with backoff (3x) |
| Platform | HTTP 5xx, timeout | RETRY (2–3x) then escalate with trace |
| Pipeline failure | build status `error`/`cancel` | diagnose stage; do not blind-retry |
