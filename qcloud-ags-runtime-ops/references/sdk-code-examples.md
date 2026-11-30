# AGS Runtime SDK Code Examples

Python SDK fallback examples (`tencentcloud-sdk-python`, module `tencentcloud.ags.v20250920`).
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
client = ags_client.AgsClient(
    cred, os.environ.get("TENCENTCLOUD_REGION", "ap-guangzhou")
)
```

## AcquireDeploymentToken

```python
req = models.AcquireDeploymentTokenRequest()
req.from_json_string(json.dumps({"DeploymentId":"{{user.deployment_id}}"}))
resp = client.AcquireDeploymentToken(req)
# Mask token: never log resp.Token
safe = {"ExpiresAt": resp.ExpiresAt, "RequestId": resp.RequestId}
```

## AppendEvent

```python
req = models.AppendEventRequest()
req.from_json_string(json.dumps({"SpaceId":"{{user.space_id}}","UserId":"{{user.user_id}}","SessionId":"{{user.session_id}}","Event":{"EventId":"evt-001","Type":"message"}}))
resp = client.AppendEvent(req)
```

## CreateDeployment

```python
req = models.CreateDeploymentRequest()
req.from_json_string(json.dumps({"DeploymentName":"{{user.deployment_name}}","ToolId":"{{user.tool_id}}","ScalingConfiguration":{"MinInstanceCount":1,"MaxInstanceCount":5},"LifecycleConfiguration":{"IdleTimeoutSeconds":300,"IdleAction":"STOP"}}))
resp = client.CreateDeployment(req)
```

## CreateSession

```python
req = models.CreateSessionRequest()
req.from_json_string(json.dumps({"SpaceId":"{{user.space_id}}","UserId":"{{user.user_id}}","Title":"{{user.session_title}}"}))
resp = client.CreateSession(req)
```

## CreateSessionSpace

```python
req = models.CreateSessionSpaceRequest()
req.from_json_string(json.dumps({"Name":"{{user.space_name}}","Description":"{{user.space_description}}"}))
resp = client.CreateSessionSpace(req)
```

## DeleteDeployment

```python
desc = models.DescribeDeploymentRequest()
desc.from_json_string(json.dumps({"DeploymentId":"{{user.deployment_id}}"}))
deployment = client.DescribeDeployment(desc)
# Confirm with user before delete
req = models.DeleteDeploymentRequest()
req.from_json_string(json.dumps({"DeploymentId":"{{user.deployment_id}}"}))
resp = client.DeleteDeployment(req)
```

## DeleteSession

```python
# Confirm SpaceId/UserId/SessionId before irreversible delete
req = models.DeleteSessionRequest()
req.from_json_string(json.dumps({"SpaceId":"{{user.space_id}}","UserId":"{{user.user_id}}","SessionId":"{{user.session_id}}"}))
resp = client.DeleteSession(req)
```

## DeleteSessionSpace

```python
# Confirm space is empty and not default-protected
req = models.DeleteSessionSpaceRequest()
req.from_json_string(json.dumps({"SpaceId":"{{user.space_id}}"}))
resp = client.DeleteSessionSpace(req)
```

## DescribeDeployment

```python
req = models.DescribeDeploymentRequest()
req.from_json_string(json.dumps({"DeploymentId":"{{user.deployment_id}}"}))
resp = client.DescribeDeployment(req)
```

## DescribeDeploymentList

```python
req = models.DescribeDeploymentListRequest()
req.from_json_string(json.dumps({"Offset":0,"Limit":20}))
resp = client.DescribeDeploymentList(req)
```

## DescribeEventCenterEvents

```python
req = models.DescribeEventCenterEventsRequest()
req.from_json_string(json.dumps({"StartTime":"{{user.start_time}}","EndTime":"{{user.end_time}}","Offset":0,"Limit":20}))
resp = client.DescribeEventCenterEvents(req)
```

## DescribeEvents

```python
req = models.DescribeEventsRequest()
req.from_json_string(json.dumps({"SpaceId":"{{user.space_id}}","UserId":"{{user.user_id}}","SessionId":"{{user.session_id}}","Offset":0,"Limit":20}))
resp = client.DescribeEvents(req)
```

## DescribeQuotaOverview

```python
req = models.DescribeQuotaOverviewRequest()
req.from_json_string(json.dumps({"Offset":0,"Limit":20}))
resp = client.DescribeQuotaOverview(req)
```

## DescribeSession

```python
req = models.DescribeSessionRequest()
req.from_json_string(json.dumps({"SpaceId":"{{user.space_id}}","UserId":"{{user.user_id}}","SessionId":"{{user.session_id}}"}))
resp = client.DescribeSession(req)
```

## DescribeSessionSpace

```python
req = models.DescribeSessionSpaceRequest()
req.from_json_string(json.dumps({"SpaceId":"{{user.space_id}}"}))
resp = client.DescribeSessionSpace(req)
```

## DescribeSessionSpaces

```python
req = models.DescribeSessionSpacesRequest()
req.from_json_string(json.dumps({"Offset":0,"Limit":20}))
resp = client.DescribeSessionSpaces(req)
```

## DescribeSessions

```python
req = models.DescribeSessionsRequest()
req.from_json_string(json.dumps({"SpaceId":"{{user.space_id}}","Offset":0,"Limit":20}))
resp = client.DescribeSessions(req)
```

## ModifyDeployment

```python
before_req = models.DescribeDeploymentRequest()
before_req.from_json_string(json.dumps({"DeploymentId":"{{user.deployment_id}}"}))
before = client.DescribeDeployment(before_req)
# show before/after diff and confirm with user
req = models.ModifyDeploymentRequest()
req.from_json_string(json.dumps({"DeploymentId":"{{user.deployment_id}}","ScalingConfiguration":{"MinInstanceCount":1,"MaxInstanceCount":10}}))
resp = client.ModifyDeployment(req)
```

## ModifySession

```python
req = models.ModifySessionRequest()
req.from_json_string(json.dumps({"SpaceId":"{{user.space_id}}","UserId":"{{user.user_id}}","SessionId":"{{user.session_id}}","Title":"{{user.session_title}}"}))
resp = client.ModifySession(req)
```

## ModifySessionSpace

```python
req = models.ModifySessionSpaceRequest()
req.from_json_string(json.dumps({"SpaceId":"{{user.space_id}}","Name":"{{user.space_name}}","Description":"{{user.space_description}}"}))
resp = client.ModifySessionSpace(req)
```

