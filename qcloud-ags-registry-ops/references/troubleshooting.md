# Troubleshooting Playbook

## Symptom -> Cause -> Fix

### CreateRegistryRecord fails with InvalidParameter.RecordSource / MissingParameter.RecordSource

| Possible Cause | Diagnostic | Fix |
|---|---|---|
| No source provided | Request missing MCPSource/AgentSource/SkillSource/FileSource/CustomDescriptors | Provide exactly the intended source object |
| Wrong source type | DescriptorType does not match source | Align DescriptorType and source type |

### MCP/Agent/Skill source validation fails

| Error | Diagnostic | Fix |
|---|---|---|
| `InvalidParameter.MCPSource` / `MissingParameter.MCPSourceDescriptors` | MCP descriptors missing or malformed | Provide valid MCP descriptors JSON or URL_IMPORT source |
| `InvalidParameter.AgentSource` / `MissingParameter.AgentSourceEndpointURL` | Agent endpoint missing/invalid | Provide valid Agent Card/AGUI endpoint |
| `InvalidParameter.SkillSource` / `MissingParameter.SkillSourceSkillMd` | SKILL.md missing for MANUAL | Provide SKILL.md text, or use TAR_PACKAGE upload flow |

### SyncRegistryRecord returns SyncStatus FAILED

| Possible Cause | Diagnostic | Fix |
|---|---|---|
| Remote source unreachable/invalid | `ErrorCode` / `ErrorMessage` in response | Fix remote descriptor URL/auth/content; retry sync |
| Wrong target version/label | ResolvedVersionId unexpected | Specify correct VersionId/Label and recheck record |

**Do not report success when SyncStatus is FAILED.** Surface ErrorCode/ErrorMessage and RequestId.

### ApproveRegistryRecord rejected or wrong version approved risk

| Possible Cause | Diagnostic | Fix |
|---|---|---|
| No preview before approval | Missing PreviewRegistryRecord evidence | Run PreviewRegistryRecord; confirm ResolvedVersionId and Comment |
| Wrong VersionId | DescribeRegistryRecordVersionList shows different target | Use correct VersionId; obtain explicit confirmation |

### Presigned URL expired or leaked

| Symptom | Diagnostic | Fix |
|---|---|---|
| Upload/download fails with expired URL | `ExpireTime` passed | Re-request GetSkillPackageUploadURL/DownloadURL |
| URL found in logs | Trace/audit review | Treat as incident: rotate artifact/process, mask URLs, review access |

### DeleteRegistryRecord removed more than intended

| Possible Cause | Diagnostic | Fix |
|---|---|---|
| VersionId omitted | Whole record deleted | Always confirm scope: whole record vs specific VersionId before delete |
| No pre-check confirmation | Missing confirmation trace | Enforce safety gate; restore from source/artifact if available |

## tccli ags unavailable / version incompatible

| Possible Cause | Diagnostic | Fix |
|---|---|---|
| tccli not installed | `tccli --version` fails | Install: `python3 -m pip install tccli` (confirm with user) |
| tccli too old / ags missing | `tccli ags help` returns invalid/unknown | Ask confirmation, run `python3 -m pip install --upgrade tccli`, re-verify |
| Upgrade failed (no pip/network/permissions) | pip error | Report error; fall back to Python SDK path and record reason |
| Wrong credentials/region | Auth error | Check env vars and region; do not print secrets |

### tccli auto-upgrade policy

- **Always confirm before upgrade**: show current version, target command, and risk (local env change).
- **Verify after upgrade**: `tccli --version` and `tccli ags help`.
- **Fallback**: if upgrade cannot be completed, use SDK path (`tencentcloud-sdk-python`, `tencentcloud.ags.v20250920`).

## Escalation

- Ticket: https://console.cloud.tencent.com/workorder/category
- Provide: RequestId, RegistryId/RecordId/VersionId, region, timestamp (UTC), and masked command/response evidence.
