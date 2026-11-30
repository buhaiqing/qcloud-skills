# Tool-Call Grounding — AGSX Skill Integration

> **Scope**: `qcloud-agsx-ops` SKILL.md tool-call grounding guidance.  
> **Primary path**: `tccli ags` (dual-path, verified tccli 3.1.100.1, ags v2025-09-20).  
> **Fallback**: `tencentcloud-sdk-python` (`tencentcloud.ags.v20250920`).

---

## 1. Execution Path Grounding

| Check | Pass | Fail Action |
|---|---|---|
| `tccli --version` | Version printed | Report missing; offer install/upgrade (confirm) |
| `tccli ags help` | AGS actions listed | Ask confirmation, run `python3 -m pip install --upgrade tccli`, re-verify; fallback SDK |
| Credentials | env vars set | HALT (never ask for secret values) |

## 2. AGS Actions → Grounding Map

| Action | Type | Key Params | Key Output | Safety |
|---|---|---|---|---|
| DescribeSandboxToolList | read | Region, Limit, Offset | ToolSet[] | none |
| CreateSandboxTool | create | ToolName, ToolType, DefaultTimeout | ToolId | low |
| UpdateSandboxTool | update | ToolId, ... | RequestId | medium (diff) |
| DeleteSandboxTool | delete | ToolId | RequestId | **high** (confirm+dependency) |
| StartSandboxInstance | create | ToolId, ToolName, Timeout | InstanceId | low |
| DescribeSandboxInstanceList | read | InstanceIds/ToolId | InstanceSet[] | none |
| StopSandboxInstance | stop | InstanceId | RequestId | **high** |
| UpdateSandboxInstance | update | InstanceId, ... | RequestId | medium |
| PauseSandboxInstance | update | InstanceId | RequestId | low |
| ResumeSandboxInstance | update | InstanceId | RequestId | low |
| AcquireSandboxInstanceToken | read/sensitive | InstanceId | Token fields | mask token |
| CreateAPIKey | create | Name | ApiKey (once) | mask secret |
| DescribeAPIKeyList | read | Region | APIKeySet[] | none |
| DeleteAPIKey | delete | KeyId | RequestId | **high** |
| CreatePreCacheImageTask | create | Image, ImageRegistryType | RequestId | low |
| DescribePreCacheImageTask | read | Image, ImageDigest, ImageRegistryType | Status | none |

## 3. State Dependencies

```
CreateSandboxTool (ToolId)
  ├─ StartSandboxInstance (InstanceId)
  │   ├─ AcquireSandboxInstanceToken
  │   ├─ PauseSandboxInstance / ResumeSandboxInstance
  │   ├─ UpdateSandboxInstance
  │   └─ StopSandboxInstance
  └─ DeleteSandboxTool (requires no active instances)

CreateAPIKey (KeyId, ApiKey once)
  ├─ DescribeAPIKeyList
  └─ DeleteAPIKey (warn active sessions)

CreatePreCacheImageTask
  └─ DescribePreCacheImageTask
```

## 4. Hallucination Guards

- **Wrong product/CLI**: do not use `tccli ags` when compatibility check failed without recording upgrade/fallback evidence; do not invent non-existent actions.
- **Param hallucination**: validate param names via `tccli ags <Action> --help` / `--generate-cli-skeleton` or SDK model fields.
- **State hallucination**: never Stop/Delete before confirming resource exists and dependency checks pass.
- **Secret leakage**: never log raw `ApiKey`, `E2B_API_KEY`, or instance token; mask as `ak-****<last4>` or `<masked>`.

## 5. Trace Fields (minimum)

Record: execution path (CLI/SDK), tccli version, `tccli ags help` evidence when relevant, command/request (masked), response RequestId/resource IDs, polling tail, and fallback reason.
