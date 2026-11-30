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
from tencentcloud.common.profile.client_profile import ClientProfile
from tencentcloud.common.profile.http_profile import HttpProfile
from tencentcloud.ags.v20250920 import ags_client, models

cred = credential.Credential(os.environ["TENCENTCLOUD_SECRET_ID"], os.environ["TENCENTCLOUD_SECRET_KEY"])
http_profile = HttpProfile(endpoint="ags.tencentcloudapi.com")
client_profile = ClientProfile(httpProfile=http_profile)
client = ags_client.AgsClient(cred, os.environ.get("TENCENTCLOUD_REGION", "ap-guangzhou"), client_profile)
```


## Operation Map (31 actions, sandbox kernel)

| Action | CLI (`tccli ags`) | SDK Request | Key params | Key response fields |
|--------|-------------------|-------------|------------|---------------------|
| AcquireSandboxInstanceToken | `AcquireSandboxInstanceToken` | `AcquireSandboxInstanceTokenRequest` | InstanceId(req) | Token, ExpiresAt, TrafficToken, RequestId |
| CreateAPIKey | `CreateAPIKey` | `CreateAPIKeyRequest` | Name | Name, APIKey, KeyId, RequestId |
| CreatePreCacheImageCleanupPolicy | `CreatePreCacheImageCleanupPolicy` | `CreatePreCacheImageCleanupPolicyRequest` | Name(req), IdleTTL(req), RegistryHost, RepoPattern, Enabled | CleanupPolicy, RequestId |
| CreatePreCacheImageTask | `CreatePreCacheImageTask` | `CreatePreCacheImageTaskRequest` | Image, ImageRegistryType, ... | RequestId |
| CreateSandboxSnapshot | `CreateSandboxSnapshot` | `CreateSandboxSnapshotRequest` | InstanceId, SnapshotName, Memory(Bool), Tags, ClientToken | Snapshot, RequestId |
| CreateSandboxTool | `CreateSandboxTool` | `CreateSandboxToolRequest` | ToolName (req), ToolType (req), NetworkConfiguration (req), DefaultTimeout, Description, MountOptions, CustomConfiguration, Tags | ToolId, RequestId |
| DeleteAPIKey | `DeleteAPIKey` | `DeleteAPIKeyRequest` | KeyId | RequestId |
| DeleteGPUResourceGroup | `DeleteGPUResourceGroup` | `DeleteGPUResourceGroupRequest` | ResourceGroupId(req) | RequestId |
| DeletePreCacheImage | `DeletePreCacheImage` | `DeletePreCacheImageRequest` | Image/ImageDigest/ImageRegistryType/PreCacheImageId (one identifying field required in practice) | RequestId |
| DeletePreCacheImageCleanupPolicy | `DeletePreCacheImageCleanupPolicy` | `DeletePreCacheImageCleanupPolicyRequest` | CleanupPolicyId(req) | RequestId |
| DeleteSandboxSnapshot | `DeleteSandboxSnapshot` | `DeleteSandboxSnapshotRequest` | SnapshotId(req) | RequestId |
| DeleteSandboxTool | `DeleteSandboxTool` | `DeleteSandboxToolRequest` | ToolId | RequestId |
| DescribeAPIKeyList | `DescribeAPIKeyList` | `DescribeAPIKeyListRequest` | — | APIKeySet, TotalCount, RequestId |
| DescribeGPUResourceGroups | `DescribeGPUResourceGroups` | `DescribeGPUResourceGroupsRequest` | Filters, Offset, Limit | ResourceGroups, TotalCount, RequestId |
| DescribeGPUResourceSpecs | `DescribeGPUResourceSpecs` | `DescribeGPUResourceSpecsRequest` | GPUType, CPU, Memory, GPUNum, Offset, Limit | GPUResourceSpecSet, TotalCount, RequestId |
| DescribeGPUResources | `DescribeGPUResources` | `DescribeGPUResourcesRequest` | ResourceGroupId, ResourceIds, State, AllocationState, Offset, Limit | Resources, TotalCount, RequestId |
| DescribePreCacheImageCleanupPolicyList | `DescribePreCacheImageCleanupPolicyList` | `DescribePreCacheImageCleanupPolicyListRequest` | CleanupPolicyIds, Filters, Offset, Limit | CleanupPolicySet, TotalCount, RequestId |
| DescribePreCacheImageList | `DescribePreCacheImageList` | `DescribePreCacheImageListRequest` | Filters, MaxResults, NextToken, NeedTotalCount | PreCacheImageList, NextToken, TotalCount, RequestId |
| DescribePreCacheImageTask | `DescribePreCacheImageTask` | `DescribePreCacheImageTaskRequest` | Image, ImageDigest, ImageRegistryType | Image, ImageDigest, ImageRegistryType, Status, Message, CreateTime, PreCacheImageId, SourceType, CachedImageSizeBytes, ReadyTime, LastUsedTime, IdleTTL, ExpireTime, RequestId |
| DescribeSandboxInstanceList | `DescribeSandboxInstanceList` | `DescribeSandboxInstanceListRequest` | InstanceIds, ToolId, Offset, Limit, Filters, MaxResults, NextToken, NeedTotalCount | InstanceSet, RequestId |
| DescribeSandboxInstances | `DescribeSandboxInstances` | `DescribeSandboxInstancesRequest` | InstanceIds(req) | InstanceSet, RequestId |
| DescribeSandboxSnapshotList | `DescribeSandboxSnapshotList` | `DescribeSandboxSnapshotListRequest` | SnapshotIds, Filters, Offset, Limit, NextToken, MaxResults | SnapshotSet, TotalCount, NextToken, RequestId |
| DescribeSandboxToolList | `DescribeSandboxToolList` | `DescribeSandboxToolListRequest` | ToolIds, Offset, Limit, Filters | SandboxToolSet, TotalCount, RequestId |
| ModifyGPUResourceGroup | `ModifyGPUResourceGroup` | `ModifyGPUResourceGroupRequest` | ResourceGroupId(req), Name(req) | RequestId |
| PauseSandboxInstance | `PauseSandboxInstance` | `PauseSandboxInstanceRequest` | InstanceId | RequestId |
| ResumeSandboxInstance | `ResumeSandboxInstance` | `ResumeSandboxInstanceRequest` | InstanceId | RequestId |
| StartSandboxInstance | `StartSandboxInstance` | `StartSandboxInstanceRequest` | ToolId, ToolName, Timeout (string duration), Metadata, MountOptions, CustomConfiguration, ComputerConfiguration, NetworkMode, AuthMode | Instance, RequestId |
| StopSandboxInstance | `StopSandboxInstance` | `StopSandboxInstanceRequest` | InstanceId | RequestId |
| UpdatePreCacheImageCleanupPolicy | `UpdatePreCacheImageCleanupPolicy` | `UpdatePreCacheImageCleanupPolicyRequest` | CleanupPolicyId(req), Name, RegistryHost, RepoPattern, IdleTTL, Enabled | CleanupPolicy, RequestId |
| UpdateSandboxInstance | `UpdateSandboxInstance` | `UpdateSandboxInstanceRequest` | InstanceId (req), Timeout (string duration), Metadata | RequestId |
| UpdateSandboxTool | `UpdateSandboxTool` | `UpdateSandboxToolRequest` | ToolId (req), Description, NetworkConfiguration, Tags, CustomConfiguration, ComputerConfiguration, StorageMounts | RequestId |

## CreateSandboxTool

CLI:
```bash
tccli ags CreateSandboxTool --Region ap-guangzhou --ToolName my-code-tool --ToolType code-interpreter --NetworkConfiguration '{"InternetAccess":true}' --DefaultTimeout "1h" --Description "Code sandbox"
```

SDK:
```python
req = models.CreateSandboxToolRequest()
req.from_json_string('{"ToolName":"my-code-tool","ToolType":"code-interpreter","NetworkConfiguration":{"InternetAccess":true},"DefaultTimeout":"1h","Description":"Code sandbox"}')
resp = client.CreateSandboxTool(req)
# resp.ToolId
```

## DescribeSandboxToolList

CLI: `tccli ags DescribeSandboxToolList --Region ap-guangzhou --Limit 20 --Offset 0`

SDK:
```python
req = models.DescribeSandboxToolListRequest()
req.from_json_string('{"Limit":20,"Offset":0}')
resp = client.DescribeSandboxToolList(req)
```

## UpdateSandboxTool

CLI: `tccli ags UpdateSandboxTool --Region ap-guangzhou --ToolId stool-xxx --Description "Updated"`

SDK:
```python
req = models.UpdateSandboxToolRequest()
req.from_json_string('{"ToolId":"stool-xxx","Description":"Updated"}')
resp = client.UpdateSandboxTool(req)
```

## DeleteSandboxTool (SAFETY GATE)

CLI:
```bash
tccli ags DescribeSandboxInstanceList --Region ap-guangzhou --ToolId stool-xxx
# confirm with user
tccli ags DeleteSandboxTool --Region ap-guangzhou --ToolId stool-xxx
```

SDK:
```python
desc = models.DescribeSandboxInstanceListRequest(); desc.from_json_string('{"ToolId":"stool-xxx"}')
assert len(client.DescribeSandboxInstanceList(desc).InstanceSet) == 0
req = models.DeleteSandboxToolRequest(); req.from_json_string('{"ToolId":"stool-xxx"}')
resp = client.DeleteSandboxTool(req)
```

## StartSandboxInstance

CLI: `tccli ags StartSandboxInstance --Region ap-guangzhou --ToolId stool-xxx --ToolName my-instance --Timeout "1h"`

SDK:
```python
req = models.StartSandboxInstanceRequest()
req.from_json_string('{"ToolId":"stool-xxx","ToolName":"my-instance","Timeout":"1h","Metadata":[{"Name":"agent_id","Value":"agent-001"}]}')
resp = client.StartSandboxInstance(req)
# resp.Instance.InstanceId, resp.Instance.Status
```

## DescribeSandboxInstanceList

CLI: `tccli ags DescribeSandboxInstanceList --Region ap-guangzhou --Limit 20 --Offset 0`

SDK:
```python
req = models.DescribeSandboxInstanceListRequest(); req.from_json_string('{"Limit":20}')
resp = client.DescribeSandboxInstanceList(req)
```

## StopSandboxInstance (SAFETY GATE)

CLI: `tccli ags StopSandboxInstance --Region ap-guangzhou --InstanceId si-xxx`

SDK:
```python
req = models.StopSandboxInstanceRequest(); req.from_json_string('{"InstanceId":"si-xxx"}')
resp = client.StopSandboxInstance(req)
```

## UpdateSandboxInstance

CLI: `tccli ags UpdateSandboxInstance --Region ap-guangzhou --InstanceId si-xxx --Timeout "1h"`

SDK:
```python
req = models.UpdateSandboxInstanceRequest(); req.from_json_string('{"InstanceId":"si-xxx","Timeout":"1h"}')
resp = client.UpdateSandboxInstance(req)
```

## PauseSandboxInstance

CLI: `tccli ags PauseSandboxInstance --Region ap-guangzhou --InstanceId si-xxx`

SDK:
```python
req = models.PauseSandboxInstanceRequest(); req.from_json_string('{"InstanceId":"si-xxx"}')
resp = client.PauseSandboxInstance(req)
```

## ResumeSandboxInstance

CLI: `tccli ags ResumeSandboxInstance --Region ap-guangzhou --InstanceId si-xxx`

SDK:
```python
req = models.ResumeSandboxInstanceRequest(); req.from_json_string('{"InstanceId":"si-xxx"}')
resp = client.ResumeSandboxInstance(req)
```

## AcquireSandboxInstanceToken

CLI: `tccli ags AcquireSandboxInstanceToken --Region ap-guangzhou --InstanceId si-xxx`

SDK:
```python
req = models.AcquireSandboxInstanceTokenRequest(); req.from_json_string('{"InstanceId":"si-xxx"}')
resp = client.AcquireSandboxInstanceToken(req)
# Mask token in logs/output.
```

## CreateAPIKey

CLI: `tccli ags CreateAPIKey --Region ap-guangzhou --Name prod-key-01`

SDK:
```python
req = models.CreateAPIKeyRequest(); req.from_json_string('{"Name":"prod-key-01"}')
resp = client.CreateAPIKey(req)
# resp.APIKey shown only once; mask as ak-****<last4>
```

## DescribeAPIKeyList

CLI: `tccli ags DescribeAPIKeyList --Region ap-guangzhou`

SDK:
```python
req = models.DescribeAPIKeyListRequest(); req.from_json_string('{}')
resp = client.DescribeAPIKeyList(req)
```

## DeleteAPIKey (SAFETY GATE)

CLI: `tccli ags DeleteAPIKey --Region ap-guangzhou --KeyId ak-xxx`

SDK:
```python
req = models.DeleteAPIKeyRequest(); req.from_json_string('{"KeyId":"ak-xxx"}')
resp = client.DeleteAPIKey(req)
```

## CreatePreCacheImageTask

CLI: `tccli ags CreatePreCacheImageTask --Region ap-guangzhou --Image img-default-python311 --ImageRegistryType personal`

SDK:
```python
req = models.CreatePreCacheImageTaskRequest()
req.from_json_string('{"Image":"img-default-python311","ImageRegistryType":"personal"}')
resp = client.CreatePreCacheImageTask(req)
```

## DescribePreCacheImageTask

CLI: `tccli ags DescribePreCacheImageTask --Region ap-guangzhou --Image img-default-python311 --ImageDigest "<digest>" --ImageRegistryType personal`

SDK:
```python
req = models.DescribePreCacheImageTaskRequest()
req.from_json_string('{"Image":"img-default-python311","ImageDigest":"<digest>","ImageRegistryType":"personal"}')
resp = client.DescribePreCacheImageTask(req)
```


## DescribeSandboxInstances

CLI: `tccli ags DescribeSandboxInstances --Region ap-guangzhou --InstanceIds '["si-xxx"]'`

SDK:
```python
req = models.DescribeSandboxInstancesRequest(); req.from_json_string(json.dumps({"InstanceIds":["si-xxx"]}))
resp = client.DescribeSandboxInstances(req)
```

## CreateSandboxSnapshot

CLI: `tccli ags CreateSandboxSnapshot --Region ap-guangzhou --InstanceId si-xxx --SnapshotName snap1 --Memory false`

SDK:
```python
req = models.CreateSandboxSnapshotRequest(); req.from_json_string(json.dumps({"InstanceId":"si-xxx","SnapshotName":"snap1","Memory":False}))
resp = client.CreateSandboxSnapshot(req)
```

## DescribeSandboxSnapshotList

CLI: `tccli ags DescribeSandboxSnapshotList --Region ap-guangzhou --Limit 20 --Offset 0`

SDK:
```python
req = models.DescribeSandboxSnapshotListRequest(); req.from_json_string('{"Limit":20,"Offset":0}')
resp = client.DescribeSandboxSnapshotList(req)
```

## DeleteSandboxSnapshot (SAFETY GATE)

CLI: `tccli ags DeleteSandboxSnapshot --Region ap-guangzhou --SnapshotId snap-xxx`

SDK:
```python
req = models.DeleteSandboxSnapshotRequest(); req.from_json_string(json.dumps({"SnapshotId":"snap-xxx"}))
resp = client.DeleteSandboxSnapshot(req)
```

## CreatePreCacheImageCleanupPolicy

CLI: `tccli ags CreatePreCacheImageCleanupPolicy --Region ap-guangzhou --Name policy1 --IdleTTL "1h" --Enabled true`

SDK:
```python
req = models.CreatePreCacheImageCleanupPolicyRequest()
req.from_json_string(json.dumps({"Name":"policy1","IdleTTL":"1h","Enabled":True}))
resp = client.CreatePreCacheImageCleanupPolicy(req)
```

## UpdatePreCacheImageCleanupPolicy

CLI: `tccli ags UpdatePreCacheImageCleanupPolicy --Region ap-guangzhou --CleanupPolicyId cpc-xxx --IdleTTL "2h" --Enabled true`

SDK:
```python
req = models.UpdatePreCacheImageCleanupPolicyRequest()
req.from_json_string(json.dumps({"CleanupPolicyId":"cpc-xxx","IdleTTL":"2h","Enabled":True}))
resp = client.UpdatePreCacheImageCleanupPolicy(req)
```

## DeletePreCacheImageCleanupPolicy (SAFETY GATE)

CLI: `tccli ags DeletePreCacheImageCleanupPolicy --Region ap-guangzhou --CleanupPolicyId cpc-xxx`

SDK:
```python
req = models.DeletePreCacheImageCleanupPolicyRequest(); req.from_json_string(json.dumps({"CleanupPolicyId":"cpc-xxx"}))
resp = client.DeletePreCacheImageCleanupPolicy(req)
```

## DescribePreCacheImageCleanupPolicyList

CLI: `tccli ags DescribePreCacheImageCleanupPolicyList --Region ap-guangzhou --Limit 20 --Offset 0`

SDK:
```python
req = models.DescribePreCacheImageCleanupPolicyListRequest(); req.from_json_string('{"Limit":20,"Offset":0}')
resp = client.DescribePreCacheImageCleanupPolicyList(req)
```

## DescribePreCacheImageList

CLI: `tccli ags DescribePreCacheImageList --Region ap-guangzhou --MaxResults 20`

SDK:
```python
req = models.DescribePreCacheImageListRequest(); req.from_json_string('{"MaxResults":20}')
resp = client.DescribePreCacheImageList(req)
```

## DeletePreCacheImage (SAFETY GATE)

CLI: `tccli ags DeletePreCacheImage --Region ap-guangzhou --PreCacheImageId pci-xxx`

SDK:
```python
# At least one identifying field required in practice (API marks all optional).
req = models.DeletePreCacheImageRequest(); req.from_json_string(json.dumps({"PreCacheImageId":"pci-xxx"}))
resp = client.DeletePreCacheImage(req)
```

## DescribeGPUResourceGroups

CLI: `tccli ags DescribeGPUResourceGroups --Region ap-guangzhou --Limit 20 --Offset 0`

SDK:
```python
req = models.DescribeGPUResourceGroupsRequest(); req.from_json_string('{"Limit":20,"Offset":0}')
resp = client.DescribeGPUResourceGroups(req)
```

## DescribeGPUResources

CLI: `tccli ags DescribeGPUResources --Region ap-guangzhou --ResourceGroupId grg-xxx --Limit 20 --Offset 0`

SDK:
```python
req = models.DescribeGPUResourcesRequest(); req.from_json_string(json.dumps({"ResourceGroupId":"grg-xxx","Limit":20,"Offset":0}))
resp = client.DescribeGPUResources(req)
```

## DescribeGPUResourceSpecs

CLI: `tccli ags DescribeGPUResourceSpecs --Region ap-guangzhou --Limit 20 --Offset 0`

SDK:
```python
req = models.DescribeGPUResourceSpecsRequest(); req.from_json_string('{"Limit":20,"Offset":0}')
resp = client.DescribeGPUResourceSpecs(req)
```

## ModifyGPUResourceGroup

CLI: `tccli ags ModifyGPUResourceGroup --Region ap-guangzhou --ResourceGroupId grg-xxx --Name new-name`

SDK:
```python
req = models.ModifyGPUResourceGroupRequest(); req.from_json_string(json.dumps({"ResourceGroupId":"grg-xxx","Name":"new-name"}))
resp = client.ModifyGPUResourceGroup(req)
```

## DeleteGPUResourceGroup (SAFETY GATE)

CLI: `tccli ags DeleteGPUResourceGroup --Region ap-guangzhou --ResourceGroupId grg-xxx`

SDK:
```python
# Pre-check: group must be empty (删除空GPU资源组).
chk = models.DescribeGPUResourcesRequest(); chk.from_json_string(json.dumps({"ResourceGroupId":"grg-xxx"}))
if client.DescribeGPUResources(chk).Resources:
    raise RuntimeError("GPU group not empty")
req = models.DeleteGPUResourceGroupRequest(); req.from_json_string(json.dumps({"ResourceGroupId":"grg-xxx"}))
resp = client.DeleteGPUResourceGroup(req)
```

## Client-side: e2b-code-interpreter

```python
import os
os.environ["E2B_DOMAIN"] = os.environ.get("E2B_DOMAIN", "ap-guangzhou.tencentags.com")
# E2B_API_KEY from CreateAPIKey / secure store
from e2b_code_interpreter import Sandbox
with Sandbox() as sbx:
    exec_result = sbx.run_code("print(1+1)")
    print(exec_result.logs.stdout)
```
