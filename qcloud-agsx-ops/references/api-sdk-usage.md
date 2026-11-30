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

## CreateSandboxTool

CLI:
```bash
tccli ags CreateSandboxTool --Region ap-guangzhou --ToolName my-code-tool --ToolType CodeSandbox --DefaultTimeout 3600 --Description "Code sandbox"
```

SDK:
```python
req = models.CreateSandboxToolRequest()
req.from_json_string('{"ToolName":"my-code-tool","ToolType":"CodeSandbox","DefaultTimeout":3600,"Description":"Code sandbox"}')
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

CLI: `tccli ags StartSandboxInstance --Region ap-guangzhou --ToolId stool-xxx --ToolName my-instance --Timeout 3600`

SDK:
```python
req = models.StartSandboxInstanceRequest()
req.from_json_string('{"ToolId":"stool-xxx","ToolName":"my-instance","Timeout":3600,"Metadata":[{"Key":"agent_id","Value":"agent-001"}]}')
resp = client.StartSandboxInstance(req)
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

CLI: `tccli ags UpdateSandboxInstance --Region ap-guangzhou --InstanceId si-xxx --Timeout 3600`

SDK:
```python
req = models.UpdateSandboxInstanceRequest(); req.from_json_string('{"InstanceId":"si-xxx","Timeout":3600}')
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
# resp.ApiKey shown only once; mask as ak-****<last4>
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

CLI: `tccli ags CreatePreCacheImageTask --Region ap-guangzhou --Image img-default-python311 --ImageRegistryType DockerHub`

SDK:
```python
req = models.CreatePreCacheImageTaskRequest()
req.from_json_string('{"Image":"img-default-python311","ImageRegistryType":"DockerHub"}')
resp = client.CreatePreCacheImageTask(req)
```

## DescribePreCacheImageTask

CLI: `tccli ags DescribePreCacheImageTask --Region ap-guangzhou --Image img-default-python311 --ImageDigest "<digest>" --ImageRegistryType DockerHub`

SDK:
```python
req = models.DescribePreCacheImageTaskRequest()
req.from_json_string('{"Image":"img-default-python311","ImageDigest":"<digest>","ImageRegistryType":"DockerHub"}')
resp = client.DescribePreCacheImageTask(req)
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
