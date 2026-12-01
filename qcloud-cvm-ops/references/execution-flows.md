# CVM Execution Flows (TE-6)

Detailed per-operation execution flows for `qcloud-cvm-ops`.

---

## Execution Flows (Agent-Readable)

Every operation: **Pre-flight → Execute (CLI and SDK) → Validate → Recover**. Do not skip phases.

> **SDK Templates:** Init/poll/error boilerplate → [sdk-templates.md](sdk-templates.md); Code examples → [sdk-code-examples.md](sdk-code-examples.md)

---

## Operation: RunInstances (Create CVM) (SAFETY GATE)

### Pre-flight Checks (Safety Gate)

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| CLI install | `tccli version` | Exit 0 | Install: `pip install tccli` |
| Credentials | Check `TENCENTCLOUD_SECRET_ID/KEY` env | Non-empty | HALT; configure env |
| Region | `tccli cvm DescribeZones --Region {{env.TENCENTCLOUD_REGION}}` | Valid zone set | HALT; set valid region |
| ClientToken | Inspect the request | Non-empty unique token | HALT; generate one (`$(date +%s%N)`) — prevents duplicate provisioning on retry |
| Zone/type matrix | `tccli cvm DescribeZoneInstanceConfigInfos` | Requested type available in target zone | HALT; pick a supported zone/type pair |
| VPC exists | Delegate to `qcloud-vpc-ops` DescribeVpcs | VPC in region | HALT; create VPC first |
| Subnet exists | Delegate to `qcloud-vpc-ops` DescribeSubnets | Subnet inside the VPC | HALT; create Subnet first |
| Security Group | Delegate to `qcloud-vpc-ops` DescribeSecurityGroups | SG exists | HALT; create SG first |
| Explicit confirmation | Prompt user | User confirmed cost + zone + type | HALT; show estimated hourly cost first |
| Image available | `tccli cvm DescribeImages --ImageId {{user.image_id or derived.default_image_id}}` | `IMAGE_AVAILABLE` | If both unset: `tccli cvm DescribeImages` (filter `ImageType=PUBLIC,Os=CentOS,Architecture=x86_64`) → use first as `{{derived.default_image_id}}`. HALT if none found. |
| Quota | `tccli cvm DescribeAccountQuota` | Instance quota > 0 | HALT; raise quota |

### Execution — CLI (`tccli`) (Primary Path)

```bash
# Create single instance
# {{user.*} fall back to {{derived.*} when user did not specify. Example:
#   {{user.zone}}            -> {{derived.default_zone}}          (DescribeZones)
#   {{user.instance_type}}   -> {{derived.default_instance_type}} (DescribeZoneInstanceConfigInfos)
#   {{user.image_id}}        -> {{derived.default_image_id}}      (DescribeImages, ImageType=PUBLIC)
tccli cvm RunInstances \
  --Region "{{env.TENCENTCLOUD_REGION}}" \
  --Placement '{"Zone":"{{user.zone or derived.default_zone}}"}' \
  --InstanceType "{{user.instance_type or derived.default_instance_type}}" \
  --ImageId "{{user.image_id or derived.default_image_id}}" \
  --InstanceName "{{user.instance_name}}" \
  --SystemDisk '{"DiskType":"CLOUD_PREMIUM","DiskSize":50}' \
  --InternetAccessible '{"InternetChargeType":"TRAFFIC_POSTPAID_BY_HOUR","PublicIpAssigned":true}' \
  --SecurityGroupIds "[\"{{user.security_group_id}}\"]" \
  --VpcId "{{user.vpc_id}}" \
  --SubnetId "{{user.subnet_id}}" \
  --ClientToken "$(date +%s%N)" \
  --InstanceChargeType "POSTPAID_BY_HOUR" > /tmp/response.json

# Capture instance ID from response
INSTANCE_ID=$(jq -r '.Response.InstanceIdSet[0]' /tmp/response.json)
```

### Execution — Python SDK (Fallback Path)

> See [SDK Templates](references/sdk-templates.md) for common init/poll/error boilerplate.


### Post-execution Validation

1. Capture `{{output.instance_id}}` from `$.Response.InstanceIdSet[0]`
2. Poll DescribeInstances until `RUNNING`:

```bash
for i in $(seq 1 60); do
  STATUS=$(tccli cvm DescribeInstances --Region {{env.TENCENTCLOUD_REGION}} --InstanceIds "[\"{{output.instance_id}}\"]" | jq -r '.Response.InstanceSet[0].Status')
  [ "$STATUS" = "RUNNING" ] && echo "✅ Instance running" && break
  sleep 5
done
```

3. Report instance ID, public IP, and private IP to user

### Failure Recovery

| Error Code | Action | Max Retries | Backoff | Delegate To | Recovery Hint |
|------------|--------|-------------|---------|-------------|---------------|
| `InvalidParameter.ImageIdMalformed` | FIX | 0 | — | — | Fix image ID format to `img-xxx`; use DescribeImages to find valid images |
| `InvalidParameterValue.InstanceTypeUnsupported` | HALT | 0 | — | — | Check zone-instance type matrix via DescribeZoneInstanceConfigInfos |
| `ResourceInsufficient.CvmInstanceQuotaIsFull` | HALT | 0 | — | — | HALT. Request quota increase or delete unused instances |
| `QuotaExceeded.SecurityGroupLimit` | HALT | 0 | — | — | HALT. Use existing SG or request quota increase |
| `InvalidVpc.NotFound` | HALT | 0 | — | qcloud-vpc-ops | HALT. Delegate to qcloud-vpc-ops |
| `RequestLimitExceeded` | RETRY | 3 | exponential | — | Back off and retry |
| `InternalError` | RETRY | 3 | 2s,4s,8s | — | Retry; HALT with RequestId if persists |

## Operation: DescribeInstances

### Execution — CLI

```bash
# Describe single instance
tccli cvm DescribeInstances \
  --Region "{{env.TENCENTCLOUD_REGION}}" \
  --InstanceIds "[\"{{user.instance_id}}\"]"

# Describe all instances (paginated)
tccli cvm DescribeInstances \
  --Region "{{env.TENCENTCLOUD_REGION}}" \
  --Offset 0 --Limit 100
```

### Execution — Python SDK (Fallback Path)

> See [SDK Templates](references/sdk-templates.md) for common init/poll/error boilerplate.


### Present to User

| Field | Path | Notes |
|-------|------|-------|
| InstanceId | `$.Response.InstanceSet[0].InstanceId` | Primary identifier |
| InstanceName | `$.Response.InstanceSet[0].InstanceName` | Display name |
| Status | `$.Response.InstanceSet[0].Status` | RUNNING/STOPPED/SHUTDOWN |
| CPU | `$.Response.InstanceSet[0].CPU` | Core count |
| Memory | `$.Response.InstanceSet[0].Memory` | GB |
| PrivateIp | `$.Response.InstanceSet[0].PrivateIpAddresses[0]` | VPC internal IP |
| PublicIp | `$.Response.InstanceSet[0].PublicIpAddresses[0]` | External IP (if assigned) |
| CreatedTime | `$.Response.InstanceSet[0].CreatedTime` | ISO timestamp |
| InstanceType | `$.Response.InstanceSet[0].InstanceType` | e.g., S5.SMALL1 |

## Operation: StartInstances

### Pre-flight

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Instance exists | DescribeInstances | Instance found | HALT |
| Instance state | DescribeInstances | `STOPPED` | Warn if already RUNNING |

### Execution — CLI

```bash
tccli cvm StartInstances \
  --Region "{{env.TENCENTCLOUD_REGION}}" \
  --InstanceIds "[\"{{user.instance_id}}\"]"
```

### Execution — Python SDK (Fallback Path)


### Validation

Poll until `RUNNING` (5s interval, 120s max).

## Operation: StopInstances (SAFETY GATE)

### Pre-flight (Safety Gate)

- **MUST** warn: stopping instance interrupts service
- **MUST** confirm: `{{user.instance_id}}`, `{{user.instance_name}}`
- Check for critical processes (optional suggestion to user)
- **If `StopType=HARD`**: block on production instance (name matches `^(prod|prd|live)-` or tag `Role=production`); require user to re-confirm with literal `"yes, force stop prod"` — HARD is equivalent to pulling power

### Execution — CLI

```bash
tccli cvm StopInstances \
  --Region "{{env.TENCENTCLOUD_REGION}}" \
  --InstanceIds "[\"{{user.instance_id}}\"]" \
  --StopType "SOFT"  # or "HARD" for forced stop
```

### Execution — Python SDK (Fallback Path)


### Validation

Poll until `STOPPED`.

## Operation: RebootInstances

### Execution — CLI

```bash
tccli cvm RebootInstances \
  --Region "{{env.TENCENTCLOUD_REGION}}" \
  --InstanceIds "[\"{{user.instance_id}}\"]" \
  --RebootType "SOFT"  # or "HARD"
```

### Execution — Python SDK (Fallback Path)

## Operation: ResetInstance (Re-image) (SAFETY GATE)

> **⚠️ Destructive — re-images the instance OS.** This is NOT a restart. All data on the system disk is replaced. Use with extreme caution.

### Pre-flight (Safety Gate — per rubric Rule 5)

- **MUST** confirm: `{{user.instance_id}}`, `{{user.instance_name}}` echoed by Agent
- **MUST** verify `ImageId` differs from current image (`DescribeInstances` → `OsPublicIdsSet` or `OsName`)
- **MUST** verify instance state is `STOPPED` or `SHUTDOWN`
- **MUST** warn: system disk will be wiped; all data on system disk is lost
- **MUST** suggest: snapshot of system disk before re-imaging
- **MUST NOT** proceed if instance is `RUNNING`

### Execution — CLI

```bash
# Pre-flight: verify instance state and image
tccli cvm DescribeInstances \
  --Region "{{env.TENCENTCLOUD_REGION}}" \
  --InstanceIds "[\"{{user.instance_id}}\"]" | jq -r '.Response.InstanceSet[0].Status, .Response.InstanceSet[0].OsPublicIdsSet[0]'

# Commit re-image (API: ResetInstance, singular)
tccli cvm ResetInstance \
  --Region "{{env.TENCENTCLOUD_REGION}}" \
  --InstanceId "{{user.instance_id}}" \
  --ImageId "{{user.image_id}}"
```

### Execution — Python SDK (Fallback Path)


### Validation

Poll DescribeInstances until `RUNNING`, then confirm new OS matches `{{user.image_id}}`.

## Operation: TerminateInstances (Delete) (SAFETY GATE)

### Pre-flight (Safety Gate)

- **MUST** obtain explicit confirmation: irreversible deletion of `{{user.instance_id}}` (`{{user.instance_name}}`)
- **MUST** warn: attached CBS disks may be deleted (check `DeleteWithInstance` flag)
- **MUST** suggest: create snapshot before deletion for backup
- **MUST NOT** proceed without clear user assent
- **DryRun**: for batch (n>1), run `--DryRun` first and abort if it returns error; for single, run `--DryRun` first as a sanity gate
- **Dependency check**: query CBS disks (`DescribeDisks`), CLB backend targets (`DescribeTargets`), and ASG membership (`DescribeAutoScalingInstances`) before commit

### Execution — CLI

```bash
# DryRun sanity check (run before any commit)
tccli cvm TerminateInstances \
  --Region "{{env.TENCENTCLOUD_REGION}}" \
  --InstanceIds "[\"{{user.instance_id}}\"]" \
  --DryRun

# Commit only after DryRun passes and user confirmed
tccli cvm TerminateInstances \
  --Region "{{env.TENCENTCLOUD_REGION}}" \
  --InstanceIds "[\"{{user.instance_id}}\"]"
```

### Execution — Python SDK (Fallback Path)


### Validation

1. Run DryRun first: `DryRun=true`; abort if it returns error
2. Poll DescribeInstances until:
- Empty response (instance removed)
- Status `TERMINATED` or 404

## Operation: ModifyInstanceAttribute

### Execution — CLI

```bash
# Modify instance name
tccli cvm ModifyInstanceAttribute \
  --Region "{{env.TENCENTCLOUD_REGION}}" \
  --InstanceId "{{user.instance_id}}" \
  --InstanceName "{{user.new_instance_name}}"

# Modify security groups
tccli cvm ModifyInstanceAttribute \
  --Region "{{env.TENCENTCLOUD_REGION}}" \
  --InstanceId "{{user.instance_id}}" \
  --SecurityGroupIds "[\"sg-new1\",\"sg-new2\"]"
```

## Operation: ModifyInstanceSpec (Change Instance Type)

> **⚠️ Requires instance in `STOPPED` state.** Changing instance type (CPU/memory) is a cold migration — the instance must be stopped before modification.

### Pre-flight

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Instance exists | DescribeInstances | Instance found | HALT |
| Instance state | DescribeInstances | `STOPPED` | HALT; stop instance first |
| Current spec | DescribeInstances → `$.InstanceType` | Known | Continue |
| Target differs | User-provided value | Different from current | HALT; target same as current |

### Execution — CLI

```bash
tccli cvm ModifyInstanceSpec \
  --Region "{{env.TENCENTCLOUD_REGION}}" \
  --InstanceId "{{user.instance_id}}" \
  --InstanceType "{{user.new_instance_type}}"
```

### Execution — Python SDK (Fallback Path)


### Validation

Poll DescribeInstances until `STOPPED` (spec change completes while stopped), then confirm `$.InstanceType` matches `{{user.new_instance_type}}`.

### Failure Recovery

| Error Code | Action | Max Retries | Backoff | Delegate To | Recovery Hint |
|------------|--------|-------------|---------|-------------|---------------|
| `InvalidParameterValue.InstanceTypeNotSupported` | HALT | 0 | — | — | Check zone-instance type matrix via DescribeZoneInstanceConfigInfos |
| `InvalidInstanceState.InstanceIsRunning` | HALT | 0 | — | — | HALT; instance must be STOPPED |
| `TradeError.PriceError` | HALT | 0 | — | — | HALT; check billing eligibility for target type |
| `RequestLimitExceeded` | RETRY | 3 | exponential | — | Back off and retry |
| `InternalError` | RETRY | 3 | 2s,4s,8s | — | Retry; HALT with RequestId if persists |

## Operation: ResizeInstanceDisk (CBS Disk Expansion) (SAFETY GATE)

### Pre-flight (Safety Gate)

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Instance running | DescribeInstances | `RUNNING` | Stop instance first |
| Disk type supports resize | DescribeDisks | `CLOUD_PREMIUM`/`CLOUD_SSD` | HALT; some types limited |
| Disk type resizable | DescribeDisks `DiskType` | Not `LOCAL_BASIC`/`LOCAL_SSD`/`LOCAL_NVME`/`LOCAL_PRO` | HALT; local disks are physical and cannot be resized |
| Target size > current | Check current disk size | `DiskSize` >= current | HALT; CBS cannot shrink — session is rejected before the API call |
| System vs data disk | Inspect target `DiskId` | Target is the intended disk | HALT; size the system disk and each data disk separately |
| Explicit confirmation | Prompt user | User confirmed current → target size | HALT; show current → target first |

### Execution — CLI

```bash
tccli cvm ResizeInstanceDisks \
  --Region "{{env.TENCENTCLOUD_REGION}}" \
  --InstanceId "{{user.instance_id}}" \
  --DataDisks "[{\"DiskId\":\"{{user.disk_id}}\",\"DiskSize\":{{user.new_disk_size}}}]"
```

### Execution — Python SDK (Fallback Path)

## Operation: CreateSnapshot (Backup)

> **Note on CBS API Namespace:** The `CreateSnapshot` and disk-related operations below use the CBS (Cloud Block Storage) API namespace (`tccli cbs`) rather than the CVM API. These operations are within CVM scope because CBS disks are directly attached storage for CVM instances and are essential to the instance lifecycle (backup, restore, resize). Standalone CBS management (e.g., creating independent disks not attached to instances) is also covered by this skill since CBS is tightly coupled with CVM operations.

### Pre-flight

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Disk attached | DescribeDisks | Disk in `ATTACHED` state | HALT |
| Quota | DescribeSnapshotQuota | Quota available | HALT |

### Execution — CLI

```bash
tccli cbs CreateSnapshot \
  --Region "{{env.TENCENTCLOUD_REGION}}" \
  --DiskId "{{user.disk_id}}" \
  --SnapshotName "backup-{{user.instance_id}}-$(date +%Y%m%d-%H%M%S)"
```

### Validation

Poll DescribeSnapshots until `SUCCESS` status.

### Execution — Python SDK (Fallback Path)

## Operation: CreateImage (Custom Image)

### Pre-flight

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Instance exists | DescribeInstances | Instance found | HALT |
| Instance state | DescribeInstances | `RUNNING` or `SHUTDOWN` | HALT; imaging `PENDING`/`REBOOTING` is unsafe |
| Image name unique | DescribeImages | No duplicate | Warn; proceed if intentional |

### Execution — CLI

```bash
tccli cvm CreateImage \
  --Region "{{env.TENCENTCLOUD_REGION}}" \
  --InstanceId "{{user.instance_id}}" \
  --ImageName "{{user.image_name}}" \
  --ImageDescription "Custom image created at $(date +%Y%m%d)"
```

### Execution — Python SDK (Fallback Path)

## Operation: AttachDisks (Attach CBS Disks)

> **Note:** Uses CBS API namespace (`tccli cbs`). Attaches existing CBS disks to a running CVM instance.

### Pre-flight

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Instance exists | DescribeInstances | Instance found | HALT |
| Instance state | DescribeInstances | `RUNNING` | HALT; start instance first |
| Disks exist | DescribeDisks | All found | HALT; verify disk IDs |
| Disk state | DescribeDisks | `NOT_ATTACHED` | HALT; disk already attached |

### Execution — CLI

```bash
tccli cbs AttachDisks \
  --Region "{{env.TENCENTCLOUD_REGION}}" \
  --InstanceId "{{user.instance_id}}" \
  --DiskIds "[\"{{user.disk_id}}\"]"
```

### Execution — Python SDK (Fallback Path)


### Validation

Poll DescribeDisks until disk `Attached` status and `InstanceId` matches `{{user.instance_id}}`.

### Failure Recovery

| Error Code | Action | Max Retries | Backoff | Delegate To | Recovery Hint |
|------------|--------|-------------|---------|-------------|---------------|
| `InvalidDisk.NotSupported` | HALT | 0 | — | — | HALT; disk type not attachable to this instance |
| `InvalidDisk.DiskAttached` | HALT | 0 | — | — | HALT; disk already attached to an instance |
| `InvalidInstance.NotSupported` | HALT | 0 | — | — | HALT; instance does not accept more disks |
| `RequestLimitExceeded` | RETRY | 3 | exponential | — | Back off and retry |
| `InternalError` | RETRY | 3 | 2s,4s,8s | — | Retry; HALT with RequestId if persists |

## Operation: DetachDisk (Detach CBS Disk) (SAFETY GATE)

> **⚠️ Service interruption:** Detaching a data disk may cause I/O errors if the disk is in use. Unmount the filesystem before detaching.

### Pre-flight (Safety Gate)

| Check | Method | Expected | On Failure |
|-------|--------|----------|------------|
| Instance exists | DescribeInstances | Instance found | HALT |
| Disk exists | DescribeDisks | Disk found | HALT |
| Disk attached to instance | DescribeDisks | `InstanceId` matches `{{user.instance_id}}` | HALT; disk not attached to this instance |
| Warn unmount | Prompt user | User confirms filesystem unmounted | HALT; unmount first |

### Execution — CLI

```bash
tccli cbs DetachDisk \
  --Region "{{env.TENCENTCLOUD_REGION}}" \
  --InstanceId "{{user.instance_id}}" \
  --DiskId "{{user.disk_id}}"
```

### Execution — Python SDK (Fallback Path)


### Validation

Poll DescribeDisks until disk `NOT_ATTACHED` state and `InstanceId` is absent.

### Failure Recovery

| Error Code | Action | Max Retries | Backoff | Delegate To | Recovery Hint |
|------------|--------|-------------|---------|-------------|---------------|
| `InvalidDisk.NotSupported` | HALT | 0 | — | — | HALT; disk type does not support detach |
| `InvalidDisk.DiskBusy` | HALT | 0 | — | — | HALT; unmount filesystem, wait for I/O to drain |
| `InvalidDisk.NotAttached` | HALT | 0 | — | — | HALT; disk not attached to specified instance |
| `RequestLimitExceeded` | RETRY | 3 | exponential | — | Back off and retry |
| `InternalError` | RETRY | 3 | 2s,4s,8s | — | Retry; HALT with RequestId if persists |
