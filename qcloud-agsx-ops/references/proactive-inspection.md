# AGSX Proactive Inspection

> **delegate-from:** `qcloud-proactive-inspection` — read-only discovery/collection for **agsx**.
> Do **not** mutate resources. Architecture scoring → `qcloud-well-architected-review`.

## Discovery [inspection-readonly]

| Resource | Primary API |
|----------|-------------|
| Inventory | `tccli ags DescribeSandboxInstanceList` (paginate `--Limit 100`) |

SDK fallback: see product `references/api-sdk-usage.md` or `references/cli-usage.md`.

## Collection

| Signal | Source |
|--------|--------|
| Utilization | `GetMonitorData` via `qcloud-monitor-ops` or product metrics |
| Config state | `tccli ags DescribeSandboxToolList` response fields (tool type, status, network config) |

## Detection rules

| Rule ID | Check | Warning | Critical |
|---------|-------|---------|----------|
| agsx-001 | Idle sandbox instance | Zero usage 7d | Cost with no jobs |
| agsx-002 | GPU resource group at quota | >90% capacity | At limit |

## Output to orchestrator

Return `{{output.inspection_findings}}` per [inspection-output-schema.md](../../qcloud-proactive-inspection/references/inspection-output-schema.md).

| Field | Value |
|-------|-------|
| `skill_id` | `qcloud-agsx-ops` |
| `product` | `agsx` |
| Finding `id` | `agsx-NNN` (matches rule ID) |

Mask credentials in `trace.commands`.

## References

- [qcloud-proactive-inspection/SKILL.md](../../qcloud-proactive-inspection/SKILL.md)
- Product `SKILL.md` § Trigger & Scope
