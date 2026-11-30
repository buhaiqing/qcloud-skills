# AGSX SDK Code Examples

Python SDK fallback examples (`tencentcloud-sdk-python >= 3.0.1300`, module `tencentcloud.ags.v20250920`).
CLI primary path: see [cli-usage.md](cli-usage.md).

## Setup

```python
import os, json
from tencentcloud.common import credential
from tencentcloud.ags.v20250920 import ags_client, models

cred = credential.Credential(os.environ["TENCENTCLOUD_SECRET_ID"], os.environ["TENCENTCLOUD_SECRET_KEY"])
client = ags_client.AgsClient(cred, os.environ.get("TENCENTCLOUD_REGION", "ap-guangzhou"))
```

## CreateSandboxTool

```python
req = models.CreateSandboxToolRequest()
req.from_json_string(json.dumps({"ToolName":"{{user.tool_name}}","ToolType":"code-interpreter","NetworkConfiguration":{"InternetAccess":true},"DefaultTimeout":"1h","Description":"Created by AGSX skill"}))
resp = client.CreateSandboxTool(req)
```

## DescribeSandboxToolList

```python
req = models.DescribeSandboxToolListRequest(); req.from_json_string('{"Limit":20,"Offset":0}')
resp = client.DescribeSandboxToolList(req)
```

## UpdateSandboxTool

```python
req = models.UpdateSandboxToolRequest(); req.from_json_string(json.dumps({"ToolId":"{{user.tool_id}}","Description":"Updated description"}))
resp = client.UpdateSandboxTool(req)
```

## DeleteSandboxTool (SAFETY GATE)

```python
desc = models.DescribeSandboxInstanceListRequest(); desc.from_json_string(json.dumps({"ToolId":"{{user.tool_id}}"}))
if client.DescribeSandboxInstanceList(desc).InstanceSet:
    raise RuntimeError("Active instances exist; stop first")
req = models.DeleteSandboxToolRequest(); req.from_json_string(json.dumps({"ToolId":"{{user.tool_id}}"}))
resp = client.DeleteSandboxTool(req)
```

## StartSandboxInstance

```python
req = models.StartSandboxInstanceRequest()
req.from_json_string(json.dumps({"ToolId":"{{user.tool_id}}","ToolName":"{{user.tool_name}}","Timeout":"1h","Metadata":[{"Name":"agent_id","Value":"agent-001"}]}))
resp = client.StartSandboxInstance(req)
```

## DescribeSandboxInstanceList

```python
req = models.DescribeSandboxInstanceListRequest(); req.from_json_string('{"Limit":20,"Offset":0}')
resp = client.DescribeSandboxInstanceList(req)
```

## StopSandboxInstance (SAFETY GATE)

```python
req = models.StopSandboxInstanceRequest(); req.from_json_string(json.dumps({"InstanceId":"{{user.instance_id}}"}))
resp = client.StopSandboxInstance(req)
```

## UpdateSandboxInstance

```python
req = models.UpdateSandboxInstanceRequest(); req.from_json_string(json.dumps({"InstanceId":"{{user.instance_id}}","Timeout":"1h"}))
resp = client.UpdateSandboxInstance(req)
```

## PauseSandboxInstance

```python
req = models.PauseSandboxInstanceRequest(); req.from_json_string(json.dumps({"InstanceId":"{{user.instance_id}}"}))
resp = client.PauseSandboxInstance(req)
```

## ResumeSandboxInstance

```python
req = models.ResumeSandboxInstanceRequest(); req.from_json_string(json.dumps({"InstanceId":"{{user.instance_id}}"}))
resp = client.ResumeSandboxInstance(req)
```

## AcquireSandboxInstanceToken

```python
req = models.AcquireSandboxInstanceTokenRequest(); req.from_json_string(json.dumps({"InstanceId":"{{user.instance_id}}"}))
resp = client.AcquireSandboxInstanceToken(req)
# Mask token in logs/output.
```

## CreateAPIKey

```python
req = models.CreateAPIKeyRequest(); req.from_json_string(json.dumps({"Name":"prod-key-01"}))
resp = client.CreateAPIKey(req)
# resp.APIKey shown only once; mask as ak-****<last4>
```

## DescribeAPIKeyList

```python
req = models.DescribeAPIKeyListRequest(); req.from_json_string('{}')
resp = client.DescribeAPIKeyList(req)
```

## DeleteAPIKey (SAFETY GATE)

```python
req = models.DeleteAPIKeyRequest(); req.from_json_string(json.dumps({"KeyId":"{{user.key_id}}"}))
resp = client.DeleteAPIKey(req)
```

## CreatePreCacheImageTask

```python
req = models.CreatePreCacheImageTaskRequest(); req.from_json_string(json.dumps({"Image":"{{user.image_id}}","ImageRegistryType":"personal"}))
resp = client.CreatePreCacheImageTask(req)
```

## DescribePreCacheImageTask

```python
req = models.DescribePreCacheImageTaskRequest(); req.from_json_string(json.dumps({"Image":"{{user.image_id}}","ImageDigest":"{{user.image_digest}}","ImageRegistryType":"personal"}))
resp = client.DescribePreCacheImageTask(req)
```

## DescribeSandboxInstances

```python
req = models.DescribeSandboxInstancesRequest()
req.from_json_string(json.dumps({"InstanceIds":["{{user.instance_id}}"]}))
resp = client.DescribeSandboxInstances(req)
```

## CreateSandboxSnapshot

```python
req = models.CreateSandboxSnapshotRequest()
req.from_json_string(json.dumps({"InstanceId":"{{user.instance_id}}","SnapshotName":"{{user.snapshot_name}}","Memory":False}))
resp = client.CreateSandboxSnapshot(req)
```

## DescribeSandboxSnapshotList

```python
req = models.DescribeSandboxSnapshotListRequest(); req.from_json_string('{"Limit":20,"Offset":0}')
resp = client.DescribeSandboxSnapshotList(req)
```

## DeleteSandboxSnapshot (SAFETY GATE)

```python
req = models.DeleteSandboxSnapshotRequest(); req.from_json_string(json.dumps({"SnapshotId":"{{user.snapshot_id}}"}))
resp = client.DeleteSandboxSnapshot(req)
```

## CreatePreCacheImageCleanupPolicy

```python
req = models.CreatePreCacheImageCleanupPolicyRequest()
req.from_json_string(json.dumps({"Name":"{{user.policy_name}}","IdleTTL":"{{user.idle_ttl}}","RegistryHost":"{{user.registry_host}}","RepoPattern":"{{user.repo_pattern}}","Enabled":True}))
resp = client.CreatePreCacheImageCleanupPolicy(req)
```

## UpdatePreCacheImageCleanupPolicy

```python
req = models.UpdatePreCacheImageCleanupPolicyRequest()
req.from_json_string(json.dumps({"CleanupPolicyId":"{{user.cleanup_policy_id}}","IdleTTL":"{{user.idle_ttl}}","Enabled":True}))
resp = client.UpdatePreCacheImageCleanupPolicy(req)
```

## DeletePreCacheImageCleanupPolicy (SAFETY GATE)

```python
req = models.DeletePreCacheImageCleanupPolicyRequest(); req.from_json_string(json.dumps({"CleanupPolicyId":"{{user.cleanup_policy_id}}"}))
resp = client.DeletePreCacheImageCleanupPolicy(req)
```

## DescribePreCacheImageCleanupPolicyList

```python
req = models.DescribePreCacheImageCleanupPolicyListRequest(); req.from_json_string('{"Limit":20,"Offset":0}')
resp = client.DescribePreCacheImageCleanupPolicyList(req)
```

## DescribePreCacheImageList

```python
req = models.DescribePreCacheImageListRequest(); req.from_json_string('{"MaxResults":20}')
resp = client.DescribePreCacheImageList(req)
```

## DeletePreCacheImage (SAFETY GATE)

```python
# At least one identifying field is required in practice (API marks all optional).
req = models.DeletePreCacheImageRequest(); req.from_json_string(json.dumps({"PreCacheImageId":"{{user.pre_cache_image_id}}"}))
resp = client.DeletePreCacheImage(req)
```

## DescribeGPUResourceGroups

```python
req = models.DescribeGPUResourceGroupsRequest(); req.from_json_string('{"Limit":20,"Offset":0}')
resp = client.DescribeGPUResourceGroups(req)
```

## DescribeGPUResources

```python
req = models.DescribeGPUResourcesRequest()
req.from_json_string(json.dumps({"ResourceGroupId":"{{user.gpu_resource_group_id}}","Limit":20,"Offset":0}))
resp = client.DescribeGPUResources(req)
```

## DescribeGPUResourceSpecs

```python
req = models.DescribeGPUResourceSpecsRequest(); req.from_json_string('{"Limit":20,"Offset":0}')
resp = client.DescribeGPUResourceSpecs(req)
```

## ModifyGPUResourceGroup

```python
req = models.ModifyGPUResourceGroupRequest()
req.from_json_string(json.dumps({"ResourceGroupId":"{{user.gpu_resource_group_id}}","Name":"{{user.gpu_group_name}}"}))
resp = client.ModifyGPUResourceGroup(req)
```

## DeleteGPUResourceGroup (SAFETY GATE)

```python
# Pre-check: group must be empty (API doc: "删除空GPU资源组").
chk = models.DescribeGPUResourcesRequest(); chk.from_json_string(json.dumps({"ResourceGroupId":"{{user.gpu_resource_group_id}}"}))
if client.DescribeGPUResources(chk).Resources:
    raise RuntimeError("GPU group not empty; clean up resources first")
req = models.DeleteGPUResourceGroupRequest(); req.from_json_string(json.dumps({"ResourceGroupId":"{{user.gpu_resource_group_id}}"}))
resp = client.DeleteGPUResourceGroup(req)
```
