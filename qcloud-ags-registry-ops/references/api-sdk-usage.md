# API & SDK/CLI Usage

Primary path: `tccli ags` (dual-path). Fallback: `tencentcloud-sdk-python >= 3.0.1300`, module `tencentcloud.ags.v20250920`.

## CLI Quick Check

```bash
tccli --version
tccli ags help
# If ags unsupported: confirm with user, then `python3 -m pip install --upgrade tccli`, re-verify.
```

## SDK Setup

```python
import os
from tencentcloud.common import credential
from tencentcloud.ags.v20250920 import ags_client, models

cred = credential.Credential(
    os.environ["TENCENTCLOUD_SECRET_ID"],
    os.environ["TENCENTCLOUD_SECRET_KEY"],
)
client = ags_client.AgsClient(cred, os.environ.get("TENCENTCLOUD_REGION", "ap-guangzhou"))
```

## Operation Map

| Action | CLI | SDK Request | Key Params | Key Response |
|---|---|---|---|---|
| ApproveRegistryRecord | `tccli ags ApproveRegistryRecord` | `models.ApproveRegistryRecordRequest` | RegistryId*, RecordId*, VersionId*, Comment* | Version, RequestId |
| CancelRegistryRecord | `tccli ags CancelRegistryRecord` | `models.CancelRegistryRecordRequest` | RegistryId*, RecordId*, VersionId*, Comment* | Version, RequestId |
| CreateRegistry | `tccli ags CreateRegistry` | `models.CreateRegistryRequest` | Name*, Description, ApprovalMode, Tags | RegistryId, Registry, RequestId |
| CreateRegistryRecord | `tccli ags CreateRegistryRecord` | `models.CreateRegistryRecordRequest` | RegistryId*, Name*, DescriptorType*, Description, VersionName, MCPSource... | RecordId, Record, Version, UploadURL, ExpireTime... |
| DeleteRegistry | `tccli ags DeleteRegistry` | `models.DeleteRegistryRequest` | RegistryId* | RequestId |
| DeleteRegistryRecord | `tccli ags DeleteRegistryRecord` | `models.DeleteRegistryRecordRequest` | RegistryId*, RecordId*, VersionId, Reason | RequestId |
| DescribeRegistry | `tccli ags DescribeRegistry` | `models.DescribeRegistryRequest` | RegistryId* | Registry, RequestId |
| DescribeRegistryAuditLogList | `tccli ags DescribeRegistryAuditLogList` | `models.DescribeRegistryAuditLogListRequest` | RegistryId*, RecordId, VersionId, ActionFilter, Actor, StartTime... | AuditLogSet, TotalCount, RequestId |
| DescribeRegistryList | `tccli ags DescribeRegistryList` | `models.DescribeRegistryListRequest` | Offset, Limit, Filters | RegistrySet, TotalCount, RequestId |
| DescribeRegistryRecord | `tccli ags DescribeRegistryRecord` | `models.DescribeRegistryRecordRequest` | RegistryId*, RecordId*, VersionId, Label | Record, Version, ResolvedBy, ResolvedLabel, RequestId |
| DescribeRegistryRecordList | `tccli ags DescribeRegistryRecordList` | `models.DescribeRegistryRecordListRequest` | RegistryId*, Offset, Limit, Filters | RecordSet, TotalCount, RequestId |
| DescribeRegistryRecordVersionList | `tccli ags DescribeRegistryRecordVersionList` | `models.DescribeRegistryRecordVersionListRequest` | RegistryId*, RecordId, Offset, Limit, Filters | VersionSet, TotalCount, RequestId |
| GetSkillPackageDownloadURL | `tccli ags GetSkillPackageDownloadURL` | `models.GetSkillPackageDownloadURLRequest` | RegistryId*, RecordId*, VersionId, Label | DownloadURL, ExpireTime, SHA256, ResolvedVersionId, RequestId |
| GetSkillPackageUploadURL | `tccli ags GetSkillPackageUploadURL` | `models.GetSkillPackageUploadURLRequest` | RegistryId*, RecordId*, VersionId* | Version, UploadURL, ContentStatus, ExpireTime, RequestId |
| PreviewRegistryRecord | `tccli ags PreviewRegistryRecord` | `models.PreviewRegistryRecordRequest` | RegistryId*, RecordId*, VersionId, Label | PreviewResult, ResolvedVersionId, RequestId |
| RejectRegistryRecord | `tccli ags RejectRegistryRecord` | `models.RejectRegistryRecordRequest` | RegistryId*, RecordId*, VersionId*, Comment* | Version, RequestId |
| SyncRegistryRecord | `tccli ags SyncRegistryRecord` | `models.SyncRegistryRecordRequest` | RegistryId*, RecordId*, VersionId, Label, ChangeLog | SyncStatus, ResolvedVersionId, CreatedVersion, Record, LastSyncTime... |
| UpdateRegistry | `tccli ags UpdateRegistry` | `models.UpdateRegistryRequest` | RegistryId*, Description* | Registry, RequestId |
| UpdateRegistryRecord | `tccli ags UpdateRegistryRecord` | `models.UpdateRegistryRecordRequest` | RegistryId*, RecordId*, Description, VersionName, ChangeLog, MCPSource... | Record, Version, UploadURL, ExpireTime, ContentStatus... |

`*` = required. Full param/output details: [execution-flows.md](execution-flows.md) and `/tmp/ags_api.json`.

## Pagination Notes

- List APIs (`DescribeRegistryList`, `DescribeRegistryRecordList`, `DescribeRegistryRecordVersionList`, `DescribeRegistryAuditLogList`) use `Offset` and `Limit` (Integer, optional).
- Check `TotalCount` and iterate with `Offset += Limit` until all records fetched.
- `DescribeRegistryList` / `DescribeRegistryRecordList` also accept `Filters` (`Array of CloudFilter`).

## Presigned URL Security

- `GetSkillPackageUploadURL` and `GetSkillPackageDownloadURL` return bearer-capable presigned URLs.
- `CreateRegistryRecord` / `UpdateRegistryRecord` may return `UploadURL` for TAR_PACKAGE skill sources.
- Mask URLs in logs/traces; record only `ExpireTime`, `ContentStatus`, `SHA256`, `ResolvedVersionId` as applicable.

## Error Code Subset

See [error-reference.md](error-reference.md). Relevant codes include: `AuthFailure.Registry`, `InvalidParameter.RegistryId`, `InvalidParameter.RecordId`, `InvalidParameter.RecordSelector`, `InvalidParameter.RecordSource`, `InvalidParameter.MCPSource`, `InvalidParameter.AgentSource`, `InvalidParameter.SkillSource`, `InvalidParameter.CustomDescriptors`, `InvalidParameterValue.AgentSourceType`, `InvalidParameterValue.MCPSourceType`, `InvalidParameterValue.SkillSourceType`, `InvalidParameterValue.ApprovalMode`, `InvalidParameterValue.DescriptorType`, `MissingParameter.AgentSourceEndpointURL`, `MissingParameter.MCPSourceDescriptors`, `MissingParameter.RecordSource`, `MissingParameter.SkillSourceSkillMd`, `LimitExceeded.RecordLabelCount`, `ResourceNotFound.RegistryRecord`.

## Per-Action Examples

### ApproveRegistryRecord

CLI:
```bash
tccli ags ApproveRegistryRecord --Region ap-guangzhou \
  --RegistryId "reg-xxx" \
  --RecordId "rec-xxx" \
  --VersionId "ver-xxx" \
  --Comment "approved"
```

SDK:
```python
req = models.ApproveRegistryRecordRequest()
req.from_json_string(json.dumps({"RegistryId": "reg-xxx", "RecordId": "rec-xxx", "VersionId": "ver-xxx", "Comment": "approved"}))
resp = client.ApproveRegistryRecord(req)
```

### CancelRegistryRecord

CLI:
```bash
tccli ags CancelRegistryRecord --Region ap-guangzhou \
  --RegistryId "reg-xxx" \
  --RecordId "rec-xxx" \
  --VersionId "ver-xxx" \
  --Comment "approved"
```

SDK:
```python
req = models.CancelRegistryRecordRequest()
req.from_json_string(json.dumps({"RegistryId": "reg-xxx", "RecordId": "rec-xxx", "VersionId": "ver-xxx", "Comment": "approved"}))
resp = client.CancelRegistryRecord(req)
```

### CreateRegistry

CLI:
```bash
tccli ags CreateRegistry --Region ap-guangzhou \
  --Name "my-name"
```

SDK:
```python
req = models.CreateRegistryRequest()
req.from_json_string(json.dumps({"Name": "my-name"}))
resp = client.CreateRegistry(req)
```

### CreateRegistryRecord

CLI:
```bash
tccli ags CreateRegistryRecord --Region ap-guangzhou \
  --RegistryId "reg-xxx" \
  --Name "my-name" \
  --DescriptorType "SKILL"
```

SDK:
```python
req = models.CreateRegistryRecordRequest()
req.from_json_string(json.dumps({"RegistryId": "reg-xxx", "Name": "my-name", "DescriptorType": "SKILL"}))
resp = client.CreateRegistryRecord(req)
# Mask UploadURL/DownloadURL in logs/traces.
```

### DeleteRegistry

CLI:
```bash
tccli ags DeleteRegistry --Region ap-guangzhou \
  --RegistryId "reg-xxx"
```

SDK:
```python
req = models.DeleteRegistryRequest()
req.from_json_string(json.dumps({"RegistryId": "reg-xxx"}))
resp = client.DeleteRegistry(req)
```

### DeleteRegistryRecord

CLI:
```bash
tccli ags DeleteRegistryRecord --Region ap-guangzhou \
  --RegistryId "reg-xxx" \
  --RecordId "rec-xxx"
```

SDK:
```python
req = models.DeleteRegistryRecordRequest()
req.from_json_string(json.dumps({"RegistryId": "reg-xxx", "RecordId": "rec-xxx"}))
resp = client.DeleteRegistryRecord(req)
```

### DescribeRegistry

CLI:
```bash
tccli ags DescribeRegistry --Region ap-guangzhou \
  --RegistryId "reg-xxx"
```

SDK:
```python
req = models.DescribeRegistryRequest()
req.from_json_string(json.dumps({"RegistryId": "reg-xxx"}))
resp = client.DescribeRegistry(req)
```

### DescribeRegistryAuditLogList

CLI:
```bash
tccli ags DescribeRegistryAuditLogList --Region ap-guangzhou \
  --RegistryId "reg-xxx"
```

SDK:
```python
req = models.DescribeRegistryAuditLogListRequest()
req.from_json_string(json.dumps({"RegistryId": "reg-xxx"}))
resp = client.DescribeRegistryAuditLogList(req)
```

### DescribeRegistryList

CLI:
```bash
tccli ags DescribeRegistryList --Region ap-guangzhou
```

SDK:
```python
req = models.DescribeRegistryListRequest()
req.from_json_string(json.dumps({}))
resp = client.DescribeRegistryList(req)
```

### DescribeRegistryRecord

CLI:
```bash
tccli ags DescribeRegistryRecord --Region ap-guangzhou \
  --RegistryId "reg-xxx" \
  --RecordId "rec-xxx"
```

SDK:
```python
req = models.DescribeRegistryRecordRequest()
req.from_json_string(json.dumps({"RegistryId": "reg-xxx", "RecordId": "rec-xxx"}))
resp = client.DescribeRegistryRecord(req)
```

### DescribeRegistryRecordList

CLI:
```bash
tccli ags DescribeRegistryRecordList --Region ap-guangzhou \
  --RegistryId "reg-xxx"
```

SDK:
```python
req = models.DescribeRegistryRecordListRequest()
req.from_json_string(json.dumps({"RegistryId": "reg-xxx"}))
resp = client.DescribeRegistryRecordList(req)
```

### DescribeRegistryRecordVersionList

CLI:
```bash
tccli ags DescribeRegistryRecordVersionList --Region ap-guangzhou \
  --RegistryId "reg-xxx"
```

SDK:
```python
req = models.DescribeRegistryRecordVersionListRequest()
req.from_json_string(json.dumps({"RegistryId": "reg-xxx"}))
resp = client.DescribeRegistryRecordVersionList(req)
```

### GetSkillPackageDownloadURL

CLI:
```bash
tccli ags GetSkillPackageDownloadURL --Region ap-guangzhou \
  --RegistryId "reg-xxx" \
  --RecordId "rec-xxx"
```

SDK:
```python
req = models.GetSkillPackageDownloadURLRequest()
req.from_json_string(json.dumps({"RegistryId": "reg-xxx", "RecordId": "rec-xxx"}))
resp = client.GetSkillPackageDownloadURL(req)
# Mask UploadURL/DownloadURL in logs/traces.
```

### GetSkillPackageUploadURL

CLI:
```bash
tccli ags GetSkillPackageUploadURL --Region ap-guangzhou \
  --RegistryId "reg-xxx" \
  --RecordId "rec-xxx" \
  --VersionId "ver-xxx"
```

SDK:
```python
req = models.GetSkillPackageUploadURLRequest()
req.from_json_string(json.dumps({"RegistryId": "reg-xxx", "RecordId": "rec-xxx", "VersionId": "ver-xxx"}))
resp = client.GetSkillPackageUploadURL(req)
# Mask UploadURL/DownloadURL in logs/traces.
```

### PreviewRegistryRecord

CLI:
```bash
tccli ags PreviewRegistryRecord --Region ap-guangzhou \
  --RegistryId "reg-xxx" \
  --RecordId "rec-xxx"
```

SDK:
```python
req = models.PreviewRegistryRecordRequest()
req.from_json_string(json.dumps({"RegistryId": "reg-xxx", "RecordId": "rec-xxx"}))
resp = client.PreviewRegistryRecord(req)
```

### RejectRegistryRecord

CLI:
```bash
tccli ags RejectRegistryRecord --Region ap-guangzhou \
  --RegistryId "reg-xxx" \
  --RecordId "rec-xxx" \
  --VersionId "ver-xxx" \
  --Comment "approved"
```

SDK:
```python
req = models.RejectRegistryRecordRequest()
req.from_json_string(json.dumps({"RegistryId": "reg-xxx", "RecordId": "rec-xxx", "VersionId": "ver-xxx", "Comment": "approved"}))
resp = client.RejectRegistryRecord(req)
```

### SyncRegistryRecord

CLI:
```bash
tccli ags SyncRegistryRecord --Region ap-guangzhou \
  --RegistryId "reg-xxx" \
  --RecordId "rec-xxx"
```

SDK:
```python
req = models.SyncRegistryRecordRequest()
req.from_json_string(json.dumps({"RegistryId": "reg-xxx", "RecordId": "rec-xxx"}))
resp = client.SyncRegistryRecord(req)
# Inspect resp.SyncStatus; if FAILED surface ErrorCode/ErrorMessage.
```

### UpdateRegistry

CLI:
```bash
tccli ags UpdateRegistry --Region ap-guangzhou \
  --RegistryId "reg-xxx" \
  --Description "updated desc"
```

SDK:
```python
req = models.UpdateRegistryRequest()
req.from_json_string(json.dumps({"RegistryId": "reg-xxx", "Description": "updated desc"}))
resp = client.UpdateRegistry(req)
```

### UpdateRegistryRecord

CLI:
```bash
tccli ags UpdateRegistryRecord --Region ap-guangzhou \
  --RegistryId "reg-xxx" \
  --RecordId "rec-xxx"
```

SDK:
```python
req = models.UpdateRegistryRecordRequest()
req.from_json_string(json.dumps({"RegistryId": "reg-xxx", "RecordId": "rec-xxx"}))
resp = client.UpdateRegistryRecord(req)
# Mask UploadURL/DownloadURL in logs/traces.
```
