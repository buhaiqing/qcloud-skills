# AGS Registry Proactive Inspection

> **delegate-from:** `qcloud-proactive-inspection` — read-only discovery/collection for **agsregistry**.
> Do **not** mutate resources. Architecture scoring → `qcloud-well-architected-review`.

## Discovery [inspection-readonly]

| Resource | Primary API |
|----------|-------------|
| Registries | `DescribeRegistryList` (paginate Offset/Limit) |
| Records | `DescribeRegistryRecordList` per registry |
| Record versions | `DescribeRegistryRecordVersionList` per registry/record |
| Audit logs | `DescribeRegistryAuditLogList` with time range |

SDK fallback: see product `references/api-sdk-usage.md` or `references/cli-usage.md`.

## Collection

| Signal | Source |
|--------|--------|
| Registry inventory | `DescribeRegistryList` response fields |
| Record/version growth | `DescribeRegistryRecordList`, `DescribeRegistryRecordVersionList` TotalCount |
| Approval/sync/delete activity | `DescribeRegistryAuditLogList` ActionFilter/time range |
| Sync failures | `SyncRegistryRecord` responses in workflows (if observed) / audit evidence |

## Detection rules

| Rule ID | Check | Warning | Critical |
|---------|-------|---------|----------|
| agsregistry-001 | Approval without preview evidence | Process gap in audit trail | Wrong version approved in production |
| agsregistry-002 | Presigned URL masking gap | URL exposed in logs/traces | Bearer-capable artifact URL leaked |
| agsregistry-003 | Sync failures unresolved | Repeated FAILED SyncStatus | Downstream artifacts stale/broken |
| agsregistry-004 | Stale record versions | High version count, no cleanup | Governance/cost drift |

## Output to orchestrator

Return `{{output.inspection_findings}}` per [inspection-output-schema.md](../../qcloud-proactive-inspection/references/inspection-output-schema.md).

| Field | Value |
|-------|-------|
| `skill_id` | `qcloud-ags-registry-ops` |
| `product` | `agsregistry` |
| Finding `id` | `agsregistry-NNN` (matches rule ID) |

Mask credentials and presigned URLs in `trace.commands`.

## References

- [qcloud-proactive-inspection/SKILL.md](../../qcloud-proactive-inspection/SKILL.md)
- Product `SKILL.md` § Trigger & Scope
