# Integration Patterns

## Pattern 1: Registry → Runtime Deployment

1. Use `qcloud-ags-registry-ops` to create/publish a record version (preview + approve).
2. Resolve the approved version via `DescribeRegistryRecord` / `DescribeRegistryRecordVersionList`.
3. Hand off to `qcloud-ags-runtime-ops` for Deployment/Session operations that consume the artifact.

## Pattern 2: Skill Package Upload Flow

1. `CreateRegistryRecord` or `UpdateRegistryRecord` with `SkillSource.Type=TAR_PACKAGE`.
2. Capture returned `UploadURL` and `ExpireTime`; **mask URL in logs**.
3. Upload package to presigned COS URL outside this skill (HTTPS PUT).
4. Poll/describe version until `ContentStatus` indicates readiness.
5. Preview and approve the version.

## Pattern 3: Skill Package Download / Verification

1. `GetSkillPackageDownloadURL` with RegistryId/RecordId and optional VersionId/Label.
2. Capture `DownloadURL` (mask), `SHA256`, `ResolvedVersionId`, `ExpireTime`.
3. Download outside this skill and verify SHA256 before use.

## Pattern 4: Audit-Driven Governance

1. `DescribeRegistryAuditLogList` with time range and ActionFilter.
2. Flag dangerous actions: DeleteRegistry, DeleteRegistryRecord, ApproveRegistryRecord.
3. Delegate permission fixes to `qcloud-cam-ops`; log investigations to `qcloud-cls-ops`.

## Pattern 5: Sync Remote Descriptor

1. Confirm record has remote MCP/Agent source.
2. Call `SyncRegistryRecord`.
3. Inspect `SyncStatus`; on FAILED surface `ErrorCode`/`ErrorMessage`.
4. Preview and re-approve as needed per governance policy.

## Anti-Patterns

- DO NOT approve a version without `PreviewRegistryRecord` or resolved-version evidence.
- DO NOT log raw presigned UploadURL/DownloadURL.
- DO NOT treat `SyncStatus=FAILED` as success.
- DO NOT use this skill for sandbox instance/runtime deployment operations; delegate to sibling skills.
