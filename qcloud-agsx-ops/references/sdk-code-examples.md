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
req.from_json_string(json.dumps({"ToolName":"{{user.tool_name}}","ToolType":"CodeSandbox","DefaultTimeout":3600,"Description":"Created by AGSX skill"}))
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
req.from_json_string(json.dumps({"ToolId":"{{user.tool_id}}","ToolName":"{{user.tool_name}}","Timeout":3600,"Metadata":[{"Key":"agent_id","Value":"agent-001"}]}))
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
req = models.UpdateSandboxInstanceRequest(); req.from_json_string(json.dumps({"InstanceId":"{{user.instance_id}}","Timeout":3600}))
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
# resp.ApiKey shown only once; mask as ak-****<last4>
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
req = models.CreatePreCacheImageTaskRequest(); req.from_json_string(json.dumps({"Image":"{{user.image_id}}","ImageRegistryType":"DockerHub"}))
resp = client.CreatePreCacheImageTask(req)
```

## DescribePreCacheImageTask

```python
req = models.DescribePreCacheImageTaskRequest(); req.from_json_string(json.dumps({"Image":"{{user.image_id}}","ImageDigest":"{{user.image_digest}}","ImageRegistryType":"DockerHub"}))
resp = client.DescribePreCacheImageTask(req)
```
