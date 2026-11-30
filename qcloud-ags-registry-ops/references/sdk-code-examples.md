# AGS Registry SDK Code Examples

Python SDK fallback examples (`tencentcloud-sdk-python >= 3.0.1300`, module `tencentcloud.ags.v20250920`).
CLI primary path: see [cli-usage.md](cli-usage.md).

## Setup

```python
import os, json
from tencentcloud.common import credential
from tencentcloud.ags.v20250920 import ags_client, models

cred = credential.Credential(
    os.environ["TENCENTCLOUD_SECRET_ID"],
    os.environ["TENCENTCLOUD_SECRET_KEY"],
)
region = os.environ.get("TENCENTCLOUD_REGION", "ap-guangzhou")
client = ags_client.AgsClient(cred, region)
```

## ApproveRegistryRecord

```python
req = models.ApproveRegistryRecordRequest()
params = {"RegistryId":"{{user.registry_id}}","RecordId":"{{user.record_id}}","VersionId":"{{user.version_id}}","Comment":"{{user.approval_comment}}"}
req.from_json_string(json.dumps(params))
resp = client.ApproveRegistryRecord(req)
print(resp.to_json_string())
```

## CancelRegistryRecord

```python
req = models.CancelRegistryRecordRequest()
params = {"RegistryId":"{{user.registry_id}}","RecordId":"{{user.record_id}}","VersionId":"{{user.version_id}}","Comment":"{{user.approval_comment}}"}
req.from_json_string(json.dumps(params))
resp = client.CancelRegistryRecord(req)
print(resp.to_json_string())
```

## CreateRegistry

```python
req = models.CreateRegistryRequest()
req.from_json_string(json.dumps({"Name":"{{user.record_name}}","Description":"desc"}))
resp = client.CreateRegistry(req)
print(resp.to_json_string())
```

## CreateRegistryRecord

```python
req = models.CreateRegistryRecordRequest()
params = {"RegistryId":"{{user.registry_id}}","Name":"{{user.record_name}}","DescriptorType":"SKILL","Description":"desc"}
req.from_json_string(json.dumps(params))
resp = client.CreateRegistryRecord(req)
# Mask UploadURL/DownloadURL in logs/traces.
print(resp.to_json_string())
```

## DeleteRegistry

```python
req = models.DeleteRegistryRequest()
req.from_json_string(json.dumps({"RegistryId":"{{user.registry_id}}"}))
resp = client.DeleteRegistry(req)
print(resp.to_json_string())
```

## DeleteRegistryRecord

```python
req = models.DeleteRegistryRecordRequest()
params = {"RegistryId":"{{user.registry_id}}","RecordId":"{{user.record_id}}","VersionId":"{{user.version_id}}","Reason":"<Reason>"}
req.from_json_string(json.dumps(params))
resp = client.DeleteRegistryRecord(req)
print(resp.to_json_string())
```

## DescribeRegistry

```python
req = models.DescribeRegistryRequest()
req.from_json_string(json.dumps({"RegistryId":"{{user.registry_id}}"}))
resp = client.DescribeRegistry(req)
print(resp.to_json_string())
```

## DescribeRegistryAuditLogList

```python
req = models.DescribeRegistryAuditLogListRequest()
req.from_json_string(json.dumps({"RegistryId":"{{user.registry_id}}","VersionId":"{{user.version_id}}","Offset":0,"Limit":0}))
resp = client.DescribeRegistryAuditLogList(req)
print(resp.to_json_string())
```

## DescribeRegistryList

```python
req = models.DescribeRegistryListRequest()
req.from_json_string(json.dumps({"Offset":0,"Limit":0}))
resp = client.DescribeRegistryList(req)
print(resp.to_json_string())
```

## DescribeRegistryRecord

```python
req = models.DescribeRegistryRecordRequest()
params = {"RegistryId":"{{user.registry_id}}","RecordId":"{{user.record_id}}","VersionId":"{{user.version_id}}","Label":"{{user.label}}"}
req.from_json_string(json.dumps(params))
resp = client.DescribeRegistryRecord(req)
print(resp.to_json_string())
```

## DescribeRegistryRecordList

```python
req = models.DescribeRegistryRecordListRequest()
req.from_json_string(json.dumps({"RegistryId":"{{user.registry_id}}","Offset":0,"Limit":0}))
resp = client.DescribeRegistryRecordList(req)
print(resp.to_json_string())
```

## DescribeRegistryRecordVersionList

```python
req = models.DescribeRegistryRecordVersionListRequest()
req.from_json_string(json.dumps({"RegistryId":"{{user.registry_id}}","Offset":0,"Limit":0}))
resp = client.DescribeRegistryRecordVersionList(req)
print(resp.to_json_string())
```

## GetSkillPackageDownloadURL

```python
req = models.GetSkillPackageDownloadURLRequest()
params = {"RegistryId":"{{user.registry_id}}","RecordId":"{{user.record_id}}","VersionId":"{{user.version_id}}","Label":"{{user.label}}"}
req.from_json_string(json.dumps(params))
resp = client.GetSkillPackageDownloadURL(req)
# Mask UploadURL/DownloadURL in logs/traces.
print(resp.to_json_string())
```

## GetSkillPackageUploadURL

```python
req = models.GetSkillPackageUploadURLRequest()
req.from_json_string(json.dumps({"RegistryId":"{{user.registry_id}}","RecordId":"{{user.record_id}}","VersionId":"{{user.version_id}}"}))
resp = client.GetSkillPackageUploadURL(req)
# Mask UploadURL/DownloadURL in logs/traces.
print(resp.to_json_string())
```

## PreviewRegistryRecord

```python
req = models.PreviewRegistryRecordRequest()
params = {"RegistryId":"{{user.registry_id}}","RecordId":"{{user.record_id}}","VersionId":"{{user.version_id}}","Label":"{{user.label}}"}
req.from_json_string(json.dumps(params))
resp = client.PreviewRegistryRecord(req)
print(resp.to_json_string())
```

## RejectRegistryRecord

```python
req = models.RejectRegistryRecordRequest()
params = {"RegistryId":"{{user.registry_id}}","RecordId":"{{user.record_id}}","VersionId":"{{user.version_id}}","Comment":"{{user.approval_comment}}"}
req.from_json_string(json.dumps(params))
resp = client.RejectRegistryRecord(req)
print(resp.to_json_string())
```

## SyncRegistryRecord

```python
req = models.SyncRegistryRecordRequest()
params = {"RegistryId":"{{user.registry_id}}","RecordId":"{{user.record_id}}","VersionId":"{{user.version_id}}","Label":"{{user.label}}","ChangeLog":"{{user.change_log}}"}
req.from_json_string(json.dumps(params))
resp = client.SyncRegistryRecord(req)
# Inspect resp.SyncStatus; if FAILED surface ErrorCode/ErrorMessage.
print(resp.to_json_string())
```

## UpdateRegistry

```python
req = models.UpdateRegistryRequest()
req.from_json_string(json.dumps({"RegistryId":"{{user.registry_id}}","Description":"desc"}))
resp = client.UpdateRegistry(req)
print(resp.to_json_string())
```

## UpdateRegistryRecord

```python
req = models.UpdateRegistryRecordRequest()
params = {"RegistryId":"{{user.registry_id}}","RecordId":"{{user.record_id}}","Description":"desc","ChangeLog":"{{user.change_log}}"}
req.from_json_string(json.dumps(params))
resp = client.UpdateRegistryRecord(req)
# Mask UploadURL/DownloadURL in logs/traces.
print(resp.to_json_string())
```
