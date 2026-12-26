# PostgreSQL Execution Flows (TE-6)

This file contains detailed per-operation execution flows.

---

## Operation: Create Instance

#### Pre-flight Checks

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| CLI | `tccli version` | Exit code 0 | Install CLI |
| Credentials | Check env vars | Non-empty | HALT; configure env |
| Region | `tccli postgres DescribeDBInstanceAttribute` | Valid region returned | Suggest valid region |
| Spec availability | Query DescribeDBInstances for version | Requested spec on sale | Show available specs |
| Quota/Price | `InquiryPriceCreateDBInstances` | Price returned | HALT; check limits |

#### Execution — CLI (Primary Path)

**Monthly (prepaid):**
```bash
tccli postgres CreateDBInstances \
  --region "{{env.TENCENTCLOUD_REGION}}" \
  --Zone "{{user.zone}}" \
  --DBVersion "{{user.db_version}}" \
  --DBNodeSet '[{"Role":"Primary","Zone":"{{user.zone}}"},{"Role":"Standby","Zone":"{{user.zone}}"}]' \
  --Memory 4 \
  --Storage 100 \
  --Period 1 \
  --DBInstanceCount 1 \
  --InstanceChargeType "prepaid"
```

**Hourly (postpaid):**
```bash
tccli postgres CreateDBInstances \
  --region "{{env.TENCENTCLOUD_REGION}}" \
  --Zone "{{user.zone}}" \
  --DBVersion "{{user.db_version}}" \
  --DBNodeSet '[{"Role":"Primary","Zone":"{{user.zone}}"},{"Role":"Standby","Zone":"{{user.zone}}"}]' \
  --Memory 4 \
  --Storage 100 \
  --DBInstanceCount 1 \
  --InstanceChargeType "postpaid"
```

Parameters:
- `DBVersion`: 14, 15, 16 (verify available versions via `tccli postgres DescribeDBVersions`)
- `Memory`/`Storage`: Memory in GB, Storage in GB
- `DBNodeSet`: Primary + Standby nodes; Zone indicates placement
- `DBInstanceCount`: Number of instances to create (default 1)
- `Period`: months (1-12, 24, 36) — for prepaid only
- `InstanceChargeType`: `prepaid` or `postpaid`
- `AutoVoucher`: 1=use vouchers (optional)

#### Execution — Python SDK (Fallback)


#### Post-execution Validation

1. Parse `{{output.deal_names}}` from response (`$.Response.DealNames`)
2. Poll DescribeDBInstances until status=running:
```bash
for i in $(seq 1 120); do
  STATUS=$(tccli postgres DescribeDBInstances --Filters '[{"Name":"db-instance-id","Values":["{{user.instance_id}}"]}]' | jq -r '.Response.DBInstanceSet[0].DBInstanceStatus')
  [ "$STATUS" = "running" ] && break
  sleep 5
done
```
3. Report instance ID, VIP, port, version to user

#### Failure Recovery

| Error Code | Action | Max Retries | Backoff | Delegate To | Recovery Hint |
|------------|--------|-------------|---------|-------------|---------------|
| `InvalidParameterValue.SpecNotOnSale` | HALT | 0 | — | — | Use DescribeDBVersions and DescribeProductConfig to list available specs |
| `InvalidParameterValue.ZoneClosed` | HALT | 0 | — | — | Choose a different AZ |
| `InvalidParameterValue.PostPaidInstanceBeyondLimit` | HALT | 0 | — | — | Delete unused instances or switch to prepaid |
| `InvalidParameterValue.PasswordRuleFailed` | HALT | 0 | — | — | Use 8-32 chars with letters, digits, special chars |
| `InternalError.TradeError` | RETRY | 0 | — | — | Retry 3x with 5s backoff; escalate if persistent |
| `LimitExceeded.TooManyRequests` | RETRY | 0 | — | — | Retry 3x with exponential backoff |
| `AuthFailure` | HALT | 0 | — | — | HALT; check credentials and permissions |

---

## Operation: Describe Instance

#### Pre-flight Checks
- Instance ID `{{user.instance_id}}` must be known

#### Execution

```bash
tccli postgres DescribeDBInstances \
  --Filters '[{"Name":"db-instance-id","Values":["{{user.instance_id}}"]}]'
```

SDK fallback:

#### Present to User

| Field | JSON Path | Description |
|-------|-----------|-------------|
| DBInstanceId | `$.Response.DBInstanceSet[0].DBInstanceId` | Instance ID |
| DBInstanceName | `$.Response.DBInstanceSet[0].DBInstanceName` | Display name |
| DBInstanceStatus | `$.Response.DBInstanceSet[0].DBInstanceStatus` | running/creating/isolated/deleted |
| DBVersion | `$.Response.DBInstanceSet[0].DBVersion` | Engine version (14, 15, 16) |
| Memory | `$.Response.DBInstanceSet[0].Memory` | Memory in GB |
| Storage | `$.Response.DBInstanceSet[0].Storage` | Storage in GB |
| Zone | `$.Response.DBInstanceSet[0].Zone` | Availability zone |
| Vip | `$.Response.DBInstanceSet[0].Vip` | Internal IP |
| Vport | `$.Response.DBInstanceSet[0].Vport` | Port (default 5432) |
| CreateTime | `$.Response.DBInstanceSet[0].CreateTime` | Creation time |
| NetworkAccess | `$.Response.DBInstanceSet[0].NetworkAccess` | Network information |
| DBNodes | `$.Response.DBInstanceSet[0].DBNodes` | Node information |

---

## Operation: Modify Instance Spec (SAFETY GATE)

#### Pre-flight Checks (Safety Gate)

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Instance exists | DescribeDBInstances | Status=running | HALT |
| Current spec | DescribeDBInstances.Memory/Storage | Known current | Cannot compare |
| Price | InquiryPriceUpgrade | Price returned | HALT |
| Storage shrink forbidden | Compare target Storage vs current Storage | Target Storage >= current Storage | HALT; reject before API call (CBS cannot shrink PG storage) |
| Memory/spec change restart warning | Compute requested Memory/Storage delta | Any Memory change documented | Show current spec -> target spec and warn: spec change triggers a restart (30–60s downtime, brief failover); connections may be briefly interrupted |
| Memory reduction pressure check | If Memory reduced, fetch QCE/POSTGRES `memory_usage` 7-day p95 (or equivalent metric window) | Signal surfaced to user | If data unavailable, warn uncertainty; in all reductions surface memory pressure and warn increased OOM/eviction and performance risk |
| Explicit confirmation | User confirmation | Explicit confirmation obtained (with instance id/name) | HALT until confirmed |

#### Execution

```bash
tccli postgres UpgradeDBInstance \
  --DBInstanceId "{{user.instance_id}}" \
  --Memory 8 \
  --Storage 200
```

SDK fallback:

#### Post-execution Validation

1. Poll DescribeDBInstances until status=running
2. Verify Memory and Storage fields reflect new values
3. Inform user of updated spec

#### Failure Recovery

| Error Code | Action | Max Retries | Backoff | Delegate To | Recovery Hint |
|------------|--------|-------------|---------|-------------|---------------|
| `InvalidParameterValue.IllegalInstanceStatus` | HALT | 0 | — | — | Wait for instance to be in running state |
| `LimitExceeded.TooManyRequests` | RETRY | 3 | exponential | — | Retry 3x with exponential backoff |
| `FailedOperation.OperationNotAllowedInInstanceLocking` | HALT | 0 | — | — | Wait for lock release; retry 3x with 30s backoff |

## Operation: Delete Instance (SAFETY GATE)

> **Destructive operation — irreversible after deletion.**

#### Pre-flight (Safety Gate)

- **MUST** obtain explicit confirmation: "Are you sure you want to delete instance `{{user.instance_name}}` (`{{user.instance_id}}`)? This is irreversible."
- **MUST** remind user to take a backup first
- **MUST** check deletion protection status

#### Execution

**Step 1: Isolate (postpaid)**
```bash
tccli postgres IsolateDBInstance \
  --DBInstanceId "{{user.instance_id}}"
```

**Step 2: Offline delete (after isolation)**
```bash
tccli postgres DeleteDBInstance \
  --DBInstanceId "{{user.instance_id}}"
```

#### Post-execution Validation

1. Poll DescribeDBInstances until status=deleted or 404
2. Confirm to user: "Instance `{{user.instance_name}}` has been permanently deleted."

#### Failure Recovery

| Error Code | Action | Max Retries | Backoff | Delegate To | Recovery Hint |
|------------|--------|-------------|---------|-------------|---------------|
| `InvalidParameterValue.NotFoundInstance` | HALT | 0 | — | — | Verify instance ID |
| `InvalidParameterValue.IllegalInstanceStatus` | HALT | 0 | — | — | Wait for instance to reach running or isolated state |
| `FailedOperation.DeletionProtectionEnabled` | HALT | 0 | — | — | Disable deletion protection first |

---

## Operation: Backup Instance

#### Execution — Manual Backup

```bash
tccli postgres CreateBackup \
  --DBInstanceId "{{user.instance_id}}" \
  --BackupType "physical" \
  --BackupName "manual-backup-$(date +%Y%m%d)"
```

BackupType: `physical` (recommended) or `logical`.

#### Check Backup Status

```bash
tccli postgres DescribeDBBackups \
  --DBInstanceId "{{user.instance_id}}" \
  --Limit 5 \
  --Offset 0
```

#### Execution — Manual Backup (SDK Fallback)


#### Post-execution Validation

1. Capture `{{output.backup_id}}` from response
2. Poll backup status:
```bash
for i in $(seq 1 60); do
  STATUS=$(tccli postgres DescribeDBBackups --DBInstanceId "{{user.instance_id}}" --Limit 1 | jq -r '.Response.BackupList[0].State')
  [ "$STATUS" = "success" ] && break
  [ "$STATUS" = "failed" ] && echo "Backup failed" && exit 1
  sleep 10
done
```

3. Add timeout guard: if loop exhausts 60 iterations, report "[ERROR] Backup timed out after 600s".

---

## Operation: Restore Instance (SAFETY GATE)

> **Reliability Pillar — Emergency Recovery:** Warn user: restore overwrites current data; suggest pre-restore backup.

#### Pre-flight (Safety Gate)

- **MUST** warn user: restore is destructive to current data
- **MUST** confirm: target instance `{{user.instance_id}}`, backup ID `{{user.backup_id}}`

#### Execution

```bash
# List available backups
tccli postgres DescribeDBBackups --DBInstanceId "{{user.instance_id}}"

# Restore from backup
tccli postgres RestoreDBInstance \
  --DBInstanceId "{{user.instance_id}}" \
  --BackupId "{{user.backup_id}}"
```

#### Post-execution Validation

1. Poll DescribeDBInstances until status=running
2. Verify data access

---

## Operation: Account Management (SAFETY GATE)

#### Create Account

#### Pre-flight (Safety Gate)

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Echo identity inputs | Collect from user/request | Account name, host pattern (e.g. `%`/specific CIDR or host), and `Type` (`Normal`/`Admin`/`SuperAdmin`) surfaced | HALT until all are explicit |
| SuperAdmin + any-host risk | Inspect `Type` and host pattern | If `Type=SuperAdmin` combined with any-host default/wildcard (e.g. host pattern `%` or equivalent open pattern), warn explicitly | HALT/warn; require explicit acknowledgment before proceeding |
| Privilege impact | User confirmation | Warn: new account can read/write the database per granted privileges; require explicit confirmation | HALT until confirmed |

```bash
tccli postgres CreateAccount \
  --DBInstanceId "{{user.instance_id}}" \
  --UserName "{{user.account_name}}" \
  --Password "{{user.password}}" \
  --Type "Normal" \
  --DBName "postgres"
```

#### Reset Password

#### Pre-flight (Safety Gate)

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Echo account name | Confirm target account | Account name echoed to user | HALT until echoed |
| Immediate effect warning | User acknowledgement | Warn: password change takes immediate effect and drops all active connections using the old password | HALT until acknowledged |
| postgres superuser warning | If account is `postgres` | Warn: for the `postgres` superuser there is NO Tencent Cloud admin recovery path (if lost you must rebuild the instance from backup) | HALT until acknowledged |
| Explicit confirmation | User confirmation | Require explicit confirmation that includes the account name | HALT until confirmed |

```bash
tccli postgres ResetAccountPassword \
  --DBInstanceId "{{user.instance_id}}" \
  --UserName "{{user.account_name}}" \
  --Password "{{user.new_password}}"
```

#### Modify Account Privileges (REVOKE ALL)

> **Irreversible in effect:** There is no `UNDROP` for privileges. A `REVOKE ALL` without a matching `GRANT` leaves the account unable to run the application's queries.

#### Pre-flight (Safety Gate)

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Echo target account | `DescribeAccounts` | Account name + host pattern surfaced | HALT until resolved |
| BEFORE privilege snapshot | `DescribeAccounts` (privilege fields) before the change | Snapshot captured | HALT; never run a revoke without the BEFORE side |
| AFTER privilege diff | Compute BEFORE vs requested privileges | Diff shown to the user | HALT; show the diff first |
| Running-application warning | User acknowledgement | Warn: applications connecting with this account will fail authentication/authorization on the next query | HALT until acknowledged |
| Explicit confirmation | User confirmation | Explicit confirmation obtained with the account name | HALT until confirmed |

```bash
tccli postgres ModifyAccountPrivileges \
  --DBInstanceId "{{user.instance_id}}" \
  --UserName "{{user.account_name}}" \
  --DatabasePrivileges "{{user.database_privileges}}"
```

SDK fallback: use the SDK template for `ModifyAccountPrivileges` (see `references/sdk-code-examples.md`).

#### Post-execution Validation

1. Re-run `DescribeAccounts` and confirm the privilege set matches the approved AFTER state
2. Verify the application can still authenticate with this account before closing the task

#### Failure Recovery

| Error Code | Action | Max Retries | Backoff | Delegate To | Recovery Hint |
|------------|--------|-------------|---------|-------------|---------------|
| `InvalidParameterValue.NotFoundInstance` | HALT | 0 | — | — | Verify instance ID |
| `InvalidParameterValue.IllegalInstanceStatus` | HALT | 0 | — | — | Wait for the instance to reach running state |
| `LimitExceeded.TooManyRequests` | RETRY | 3 | exponential | — | Retry 3x with exponential backoff |

#### List Accounts

```bash
tccli postgres DescribeAccounts \
  --DBInstanceId "{{user.instance_id}}"
```

#### Failure Recovery

| Error Code | Action | Max Retries | Backoff | Delegate To | Recovery Hint |
|------------|--------|-------------|---------|-------------|---------------|
| `InvalidParameterValue.PasswordRuleFailed` | HALT | 8 | — | — | Use 8-32 chars with letters, digits, and special characters |
| `InvalidParameterValue.NotFoundInstance` | HALT | 0 | — | — | Verify instance ID |

---

## Operation: Parameter Management

#### Describe Parameters

```bash
tccli postgres DescribeInstanceParameters \
  --DBInstanceId "{{user.instance_id}}"
```

#### Modify Parameters

```bash
tccli postgres ModifyDBInstanceParameters \
  --DBInstanceId "{{user.instance_id}}" \
  --ParamList '[{"Name":"max_connections","Value":"200"},{"Name":"work_mem","Value":"4096"}]'
```

Common parameters: `max_connections`, `work_mem` (KB), `shared_buffers` (KB), `maintenance_work_mem` (KB), `effective_cache_size` (KB), `log_min_duration_statement` (ms).

---

## Operation: Slow Log Diagnosis

```bash
# Get slow log list (7-day max range)
tccli postgres DescribeSlowQueryList \
  --DBInstanceId "{{user.instance_id}}" \
  --StartTime "2026-05-24 00:00:00" \
  --EndTime "2026-05-31 00:00:00"

# Get slow log details
tccli postgres DescribeSlowQueryDetail \
  --DBInstanceId "{{user.instance_id}}" \
  --StartTime "2026-05-24 00:00:00" \
  --EndTime "2026-05-31 00:00:00"
```

---

## Operation: SSL/TLS Management

```bash
# Check SSL status
tccli postgres DescribeDBInstanceSSL \
  --DBInstanceId "{{user.instance_id}}"

# Enable SSL
tccli postgres ModifyDBInstanceSSL \
  --DBInstanceId "{{user.instance_id}}" \
  --SSLEnabled 1

# Disable SSL
tccli postgres ModifyDBInstanceSSL \
  --DBInstanceId "{{user.instance_id}}" \
  --SSLEnabled 0
```

---

## Operation: Read-only Replicas

#### Create Read-only Replica

```bash
tccli postgres CreateReadOnlyGroup \
  --MasterDBInstanceId "{{user.instance_id}}" \
  --ReadOnlyGroupName "my-ro-group" \
  --MinDelayEliminate 1 \
  --DelayThreshold 10 \
  --ReplayLatencyEliminate 1 \
  --ReadOnlyMaxDelayTime 10
```

---

## Operation: Security Group Management

```bash
# Describe security group
tccli postgres DescribeDBInstanceSecurityGroups \
  --DBInstanceId "{{user.instance_id}}"

# Modify security group bindings
tccli postgres ModifyDBInstanceSecurityGroups \
  --DBInstanceId "{{user.instance_id}}" \
  --SecurityGroupIds '["sg-xxxxx"]'
```

