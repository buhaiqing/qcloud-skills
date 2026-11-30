# AGS Runtime API & SDK/CLI Usage

Primary path: `tccli ags` (dual-path). Fallback: `tencentcloud-sdk-python`, module `tencentcloud.ags.v20250920`.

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

cred = credential.Credential(
    os.environ["TENCENTCLOUD_SECRET_ID"],
    os.environ["TENCENTCLOUD_SECRET_KEY"],
)
http_profile = HttpProfile(endpoint="ags.tencentcloudapi.com")
client_profile = ClientProfile(httpProfile=http_profile)
client = ags_client.AgsClient(
    cred, os.environ.get("TENCENTCLOUD_REGION", "ap-guangzhou"), client_profile
)
```

## Operation Map

| Action | CLI | SDK Request | Required Params | Key Response Fields | Risk |
|---|---|---|---|---|---|
| AcquireDeploymentToken | `tccli ags AcquireDeploymentToken` | `models.AcquireDeploymentTokenRequest` | DeploymentId | Token, ExpiresAt, RequestId | Low (secret) |
| AppendEvent | `tccli ags AppendEvent` | `models.AppendEventRequest` | SpaceId, UserId, SessionId, Event | Event, RequestId | Low |
| CreateDeployment | `tccli ags CreateDeployment` | `models.CreateDeploymentRequest` | DeploymentName | Deployment, RequestId | Low |
| CreateSession | `tccli ags CreateSession` | `models.CreateSessionRequest` | SpaceId, UserId | Session, RequestId | Low |
| CreateSessionSpace | `tccli ags CreateSessionSpace` | `models.CreateSessionSpaceRequest` | Name | SessionSpace, RequestId | Low |
| DeleteDeployment | `tccli ags DeleteDeployment` | `models.DeleteDeploymentRequest` | DeploymentId | RequestId | **High** |
| DeleteSession | `tccli ags DeleteSession` | `models.DeleteSessionRequest` | SpaceId, UserId, SessionId | RequestId | **High** |
| DeleteSessionSpace | `tccli ags DeleteSessionSpace` | `models.DeleteSessionSpaceRequest` | SpaceId | RequestId | **High** |
| DescribeDeployment | `tccli ags DescribeDeployment` | `models.DescribeDeploymentRequest` | DeploymentId | Deployment, RequestId | None |
| DescribeDeploymentList | `tccli ags DescribeDeploymentList` | `models.DescribeDeploymentListRequest` | — | DeploymentSet, TotalCount, RequestId | None |
| DescribeEventCenterEvents | `tccli ags DescribeEventCenterEvents` | `models.DescribeEventCenterEventsRequest` | — | Events, TotalCount, StartTime, EndTime, Mode, RequestId | None |
| DescribeEvents | `tccli ags DescribeEvents` | `models.DescribeEventsRequest` | SpaceId, UserId, SessionId | Events, TotalCount, RequestId | None |
| DescribeQuotaOverview | `tccli ags DescribeQuotaOverview` | `models.DescribeQuotaOverviewRequest` | — | AccountQuotaOverview, QuotaGroupSet, TotalCount, DataTime, RequestId | None |
| DescribeSession | `tccli ags DescribeSession` | `models.DescribeSessionRequest` | SpaceId, UserId, SessionId | Session, RequestId | None |
| DescribeSessionSpace | `tccli ags DescribeSessionSpace` | `models.DescribeSessionSpaceRequest` | SpaceId | SessionSpace, RequestId | None |
| DescribeSessionSpaces | `tccli ags DescribeSessionSpaces` | `models.DescribeSessionSpacesRequest` | — | SessionSpaces, TotalCount, RequestId | None |
| DescribeSessions | `tccli ags DescribeSessions` | `models.DescribeSessionsRequest` | SpaceId | TotalCount, Sessions, RequestId | None |
| ModifyDeployment | `tccli ags ModifyDeployment` | `models.ModifyDeploymentRequest` | DeploymentId | Deployment, RequestId | **Medium** |
| ModifySession | `tccli ags ModifySession` | `models.ModifySessionRequest` | SpaceId, UserId, SessionId | Session, RequestId | Low |
| ModifySessionSpace | `tccli ags ModifySessionSpace` | `models.ModifySessionSpaceRequest` | SpaceId, Name | SessionSpace, RequestId | Low |

## Pagination Notes

- `DescribeDeploymentList`, `DescribeSessionSpaces`, `DescribeSessions`, `DescribeEvents`, `DescribeEventCenterEvents`, `DescribeQuotaOverview` support `Offset`/`Limit` (and some support `Filters`).
- Page until `Offset + len(items) >= TotalCount` or empty page.
- `DescribeEventCenterEvents` also supports `StartTime`, `EndTime`, `Order`, `Mode`; prefer bounded time windows.

## Error Code Subset (from errorcodes.py)

Relevant to this skill: `AuthFailure`, `AuthFailure.UnauthorizedOperation`, `FailedOperation`, `FailedOperation.RequestInProgress`, `InternalError`, `InvalidParameter`, `InvalidParameter.DefaultSessionSpaceProtected`, `InvalidParameter.EventIdDuplicate`, `InvalidParameter.SessionIdDuplicate`, `LimitExceeded.Deployment`, `RequestLimitExceeded`, `ResourceInUse.Deployment`, `ResourceInUse.DeploymentName`, `ResourceInUse.SessionSpaceNotEmpty`, `ResourceNotFound.Deployment`, `ResourceNotFound.SessionNotExist`, `ResourceNotFound.SessionSpaceNotExist`, `ResourceUnavailable.Deployment`, `UnauthorizedOperation`, `UnknownParameter`, `UnsupportedOperation`. See [error-reference.md](error-reference.md).
