# AGS Registry Error Code Reference (TE-6)

This file contains AGS Registry-specific error codes, moved from SKILL.md (TE-6: Token Efficiency).

> Only codes present in `tencentcloud/ags/v20250920/errorcodes.py` are listed.

## Error Code Reference (Product-Specific)

| Code | Meaning | Retry? | Agent Action |
|------|---------|--------|--------------|
| `AuthFailure.Registry` | Image/registry authentication failed (SDK: 镜像仓库认证失败) | No | HALT; verify source registry credentials or image source access; do not retry blindly |
| `InvalidParameter.RegistryId` | RegistryId parameter invalid | No | Verify `RegistryId`; call `DescribeRegistryList` to confirm |
| `InvalidParameter.RecordId` | RecordId parameter invalid | No | Verify `RecordId`; call `DescribeRegistryRecordList` |
| `InvalidParameter.RecordSelector` | Record selector parameter invalid | No | Fix selector (VersionId/Label/filters) per API spec |
| `InvalidParameter.RecordSource` | Record source parameter invalid | No | Fix source object; ensure exactly the intended source type is set |
| `InvalidParameter.MCPSource` | MCPSource parameter invalid | No | Fix `CloudMCPSourceInput` fields; validate descriptors/URL |
| `InvalidParameter.AgentSource` | AgentSource parameter invalid | No | Fix `CloudAgentSourceInput` fields; validate endpoint/card |
| `InvalidParameter.SkillSource` | SkillSource parameter invalid | No | Fix `CloudSkillSourceInput`; for TAR_PACKAGE use upload URL flow |
| `InvalidParameter.CustomDescriptors` | CustomDescriptors invalid | No | Validate custom descriptor JSON/text format |
| `InvalidParameterValue.ApprovalMode` | ApprovalMode value invalid | No | Use a valid approval mode per API; recheck `CreateRegistry` input |
| `InvalidParameterValue.DescriptorType` | DescriptorType value invalid | No | Use a valid descriptor type supported by AGS Registry |
| `InvalidParameterValue.MCPSourceType` | MCPSource Type invalid | No | Use MANUAL or URL_IMPORT as supported |
| `InvalidParameterValue.AgentSourceType` | AgentSource Type invalid | No | Use MANUAL or URL_IMPORT as supported |
| `InvalidParameterValue.SkillSourceType` | SkillSource Type invalid | No | Use MANUAL or TAR_PACKAGE as supported |
| `MissingParameter.RecordSource` | Required record source missing | No | Provide MCPSource/AgentSource/SkillSource/FileSource/CustomDescriptors as required |
| `MissingParameter.MCPSourceDescriptors` | MCPSource descriptors missing | No | Provide Descriptors or required MCP source field |
| `MissingParameter.AgentSourceEndpointURL` | AgentSource endpoint URL missing | No | Provide AgentSource endpoint URL |
| `MissingParameter.SkillSourceSkillMd` | SkillSource SKILL.md missing | No | Provide SKILL.md content for MANUAL skill source |
| `LimitExceeded.RecordLabelCount` | Record label count limit exceeded | No | Remove/restructure label mutations; retry with fewer labels |
| `ResourceNotFound.RegistryRecord` | Registry record not found | No | Verify RegistryId/RecordId/VersionId; describe before retry |

## Common AGS Errors (Also Relevant)

| Code | Meaning | Retry? | Agent Action |
|------|---------|--------|--------------|
| `InvalidParameter` | Parameter validation failed | No | Fix parameter; check `tccli ags <Action> --help` |
| `ResourceNotFound` | Target resource not found | No | Verify resource ID; run Describe |
| `UnauthorizedOperation` | CAM policy denies action | No | HALT; grant required `ags:*` permission |
| `RequestLimitExceeded` | API rate limit | Yes (3×) | Exponential backoff 1s/2s/4s |
| `InternalError` | Server-side error | Yes (3×) | Retry 2s/4s/8s; escalate with RequestId |
| `FailedOperation.DuplicateRequest` | Duplicate request (idempotency check) | No | A duplicate record/version request is an error, not idempotency; inspect intent before retrying |
