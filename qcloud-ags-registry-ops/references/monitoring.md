# Monitoring & Observability

## Audit Trail (Primary)

AGS Registry operations should be audited via `DescribeRegistryAuditLogList`.

```bash
tccli ags DescribeRegistryAuditLogList --region ap-guangzhou \
  --RegistryId "reg-xxx" --Limit 20 --Offset 0 \
  --ActionFilter "ApproveRegistryRecord"
```

### Recommended Audit Queries

- Approval actions: `ActionFilter=ApproveRegistryRecord|RejectRegistryRecord|CancelRegistryRecord`
- Deletions: `ActionFilter=DeleteRegistry|DeleteRegistryRecord`
- Sync failures: filter by time range and inspect sync-related actions/events
- Actor tracking: set `Actor` to a specific operator identity

## CLS (Cloud Log Service)

If AGS control-plane or related runtime logs are delivered to CLS, use `qcloud-cls-ops` for log querying. Do not invent AGS-specific CLS logset/topic names; confirm actual delivery configuration in the account.

Example investigation pattern:

- Use `DescribeRegistryAuditLogList` for control-plane audit evidence.
- Use CLS for application/runtime logs around package consumption or downstream deployment.

## Cloud Monitor

Do not invent CloudMonitor namespace names for AGS Registry. For metrics/alarms, use `qcloud-monitor-ops` and confirm product namespace/metric availability in the target account. Registry health is primarily observed through:

- `DescribeRegistry*` API state and counts
- `SyncRegistryRecord` `SyncStatus` / `ErrorCode` / `ErrorMessage`
- `DescribeRegistryAuditLogList` for mutation/approval events

## Alert Recommendations

| Signal | Source | Severity | Action |
|---|---|---|---|
| Repeated `SyncRegistryRecord` FAILED | Sync response / audit | Warning | Inspect ErrorCode/ErrorMessage and remote descriptor |
| Unexpected DeleteRegistryRecord events | Audit log | Critical | Verify actor, scope (record vs version), and recovery plan |
| Approval without preview evidence (process gap) | Audit/process review | High | Enforce PreviewRegistryRecord gate |
| Presigned URL leakage report | Security review | Critical | Rotate affected artifacts/process, audit access |
