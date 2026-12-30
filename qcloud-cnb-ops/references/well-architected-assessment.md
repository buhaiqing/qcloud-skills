# CNB Well-Architected Assessment

## Worker Output Contract (delegate-from: qcloud-well-architected-review)

When invoked by the Well-Architected orchestrator (`{{user.mode}} = well-architected-readonly`),
return output matching the schema in
[qcloud-well-architected-review/references/worker-output-schema.md](../../qcloud-well-architected-review/references/worker-output-schema.md).

### Read-Only Operations Allowed

| Operation | CLI | Purpose |
|-----------|-----|---------|
| Repositories | `cnb repositories get-repos`, `get-by-id` | reliability/efficiency: repo inventory, archive state |
| Branches / protections | `cnb git list-branches`, `cnb organizations ... branch-protections` | security: protected branches |
| Pulls / reviews | `cnb pulls list-pulls`, `check-status`, `list-reviews` | reliability: review coverage, CI status |
| Builds | `cnb build get-build-logs`, `get-build-status`, `get-build-stage` | reliability/efficiency: build health and duration |
| Packages | `cnb registries list-packages`, `list-package-tags` | cost/efficiency: artifact sprawl |
| Artifact security | `cnb artifact-security ...` (overview) | security: vulnerability overview |
| Members | `cnb members list-members-of-*` | security: over-privileged membership |
| Workspaces | `cnb workspace list-workspaces` | cost: idle running workspaces |

### Prohibited Operations

| Operation | Why |
|-----------|-----|
| `cnb repositories delete-repo`, `cnb git delete-branch`, `cnb registries delete-package*` | destructive mutation |
| `cnb build stop-build`, `cnb pulls merge-pull`, `cnb workspace workspace-stop` | state-changing |
| `cnb members delete-*`, `cnb organizations delete-organization` | access mutation |

### Pillar Mapping

| Pillar | CNB Data Source | Assessment Criteria |
|--------|----------------|-------------------|
| **Reliability** | build logs/status, branch protections, review coverage | failing build rate, unprotected main branch, unreviewed merges |
| **Security** | members/roles, artifact security overview, secret repos | over-privileged members, public repos with secrets, vulnerable packages |
| **Cost** | workspace list, build history, package inventory | idle workspaces, retry churn, unused package tags |
| **Efficiency** | build stage durations, cached build usage, knowledge base hits | slow stages, redundant builds, duplicated pipelines |

### Example `{{output.product_assessment}}`

```json
{
  "skill_id": "qcloud-cnb-ops",
  "product": "cnb",
  "region": "saas",
  "scope": "org:my-org",
  "assessment_date": "2026-12-30T10:00:00+08:00",
  "status": "OK",
  "partial": false,
  "resource_count": 4,
  "pillars": {
    "reliability": {
      "score": 75,
      "status": "assessed",
      "findings": [
        {
          "id": "cnb-rel-001",
          "severity": "Medium",
          "confidence": "MEDIUM",
          "title": "Default branch has no branch protection",
          "evidence": "cnb git list-branches + branch-protection list show main unprotected",
          "recommendation": "Enable branch protection on main with required reviews",
          "effort": "quick"
        }
      ]
    },
    "security": {
      "score": 70,
      "status": "assessed",
      "findings": [
        {
          "id": "cnb-sec-001",
          "severity": "High",
          "confidence": "HIGH",
          "title": "Repository has two Master-role outside collaborators",
          "evidence": "cnb members list-outside-collaborators shows 2 Master role grants",
          "recommendation": "Downgrade outside collaborators to Reporter unless required",
          "effort": "quick"
        }
      ]
    },
    "cost": {
      "score": 82,
      "status": "assessed",
      "findings": [
        {
          "id": "cnb-cost-001",
          "severity": "Low",
          "confidence": "MEDIUM",
          "title": "One workspace running for 3 days without activity",
          "evidence": "cnb workspace list-workspaces --status running",
          "recommendation": "Stop idle workspaces and review auto-recycle policy",
          "effort": "quick"
        }
      ]
    },
    "efficiency": {
      "score": 78,
      "status": "assessed",
      "findings": [
        {
          "id": "cnb-eff-001",
          "severity": "Medium",
          "confidence": "MEDIUM",
          "title": "Build failure retries repeat identical stage without cache",
          "evidence": "cnb build get-build-logs --status error shows 5 repeated failures",
          "recommendation": "Add cache step and fail-fast diagnostics to the pipeline",
          "effort": "medium"
        }
      ]
    }
  },
  "recommendations": [
    {
      "priority": "High",
      "pillar": "security",
      "action": "Downgrade outside collaborators to Reporter unless required",
      "effort": "quick"
    },
    {
      "priority": "Medium",
      "pillar": "reliability",
      "action": "Enable branch protection on main with required reviews",
      "effort": "quick"
    },
    {
      "priority": "Medium",
      "pillar": "efficiency",
      "action": "Add cache step and fail-fast diagnostics to the pipeline",
      "effort": "medium"
    }
  ],
  "trace": {
    "commands": [
      "cnb repositories get-repos (token=<masked>)",
      "cnb build get-build-logs --status error (token=<masked>)",
      "cnb workspace list-workspaces --status running (token=<masked>)"
    ],
    "request_ids": [
      "trace-00-00000000000000000000000000000000-0000000000000000"
    ]
  },
  "errors": []
}
```
