# AX Optimization — Design & Plan

> Scope: audit qcloud-skills (38 skills) against AX Practitioner Playbook
> (Ch.9–11, Appendix A), fix only evidence-backed, low-risk items, verify, retro.
> GCL: `.runtime/gcl-ax-trajectory/` (loop_decision=go, standard, max_iter=3).

## Background

- Agents are a new audience; stale training data produces wrong SDK/version/auth choices (Ch.1/10).
- No readout/trajectory was provided for this repo, so no failure is asserted
  without disk evidence (file:line + recompute command).
- Pre-existing dirty files (do-not-touch): `qcloud-agsx-ops/SKILL.md`,
  `qcloud-agsx-ops/references/error-reference.md`,
  `qcloud-agsx-ops/references/prompt-templates.md` (baseline 72+/19−).

## Fix-selection criteria (all must hold)

1. Evidence: file:line + exact recompute command, denominator stated.
2. Playbook anchor: chapter/section + short verbatim rule.
3. Leverage: affects agent selection/invocation/application (Ch.9), not cosmetic.
4. Risk: disjoint files, no edits to dirty agsx files, no criteria-definition
   change without versioning note (Ch.11 Keep measuring).
5. Verifiable: an existing repo validator/grader covers the change, or a
   deterministic rg/python check is added to the retro.

Rejected items are listed in the retro with reason (no evidence / too broad /
needs product-owner decision / conflicts with dirty tree).

## Plan

- [x] Phase 0 Ingest: sequential thinking, git baseline, decide+preflight PASS
- [x] Phase GCL Round0: meta.yaml + rubric (T1–T8) + graders; this SPEC
- [x] Phase 1 Audit: 3 parallel read-only scouts (A vocab/versions/CLI, B eval quality, C token/CJK/dead gates) — A/B recalled to main agent by user and re-run inline; C completed by scout
- [x] Phase 2 Synthesize: disk-verify findings; select fixes per criteria above (A: template guidance; B: readout gaps deferred w/ reason; C-F1 fixed, C-F2 41 dead-gates deferred w/ reason)
- [x] Phase 3 Fix: template byte+guidance, cadl regression test, graders T1-T5T6 hardening, .gitignore handoff/ (inline trivial/mechanical; workers were read-only)
- [x] Phase 4 Verify: repo validators on changed files; graders T1–T5T6 rerun (harness R3 overall=pass)
- [x] Phase 5 Compound: Principle 0a retro (4 layers) + CADL landing (retro=self, dedup grep empty); outcome backfill dec-59b33aa50c3f = OUTCOME_RECORDED

## 后续专项结果（2026-12-16 续作）

- W5 41 死脚本：checker 以 manifest `tools:` 为种子（闭包前）；24 入口声明 tools、16 文件删除（8 自引用入口 + 4 测试库及测试）、2 库豁免注明（agent_slo/negotiation）。`check_gate_wiring` exit 0（86/162）。
- gcl_runner readout：捕获 LLM usage 真实聚合 cost/budgets（无数据 null，禁假零），`profile_delta` 对 bare baseline_scores 计算 lift/drag。测试 100 passed。

## Self-check

```python
import subprocess, yaml
errors = []
meta = yaml.safe_load(open(".runtime/gcl-ax-trajectory/meta.yaml"))
if not (meta["loop_decision"] == "go" and meta["max_iter"] == 3):
    errors.append("meta.yaml loop_decision/max_iter drift")
out = subprocess.run(
    ["git", "diff", "--stat", "HEAD", "--", "qcloud-agsx-ops/"],
    capture_output=True, text=True, check=True,
).stdout.strip().splitlines()[-1].strip()
if out != "3 files changed, 72 insertions(+), 19 deletions(-)":
    errors.append(f"dirty agsx baseline drift: {out}")
# Scope of THIS block: meta + dirty-tree baseline only. Graders T1-T5T6 and
# critic verdicts are checked by .runtime/gcl-ax-trajectory/graders.yaml + critic/R*.md, not here.
assert not errors, errors
```

## 2026-12-27 follow-up (this round)

- AX static audit (36 checks / 46 subrequirements, mode=static) executed; artifacts:
  `docs/superpowers/audits/2026-12-27-ax-audit.json`, `docs/superpowers/audits/2026-12-27-ax-audit-report.md`.
- P0 fixes: CI PyYAML+requests deps pinned in workflow (unblocks manifest gates in CI, root cause of red since 2026-10-17 run 49797798705);
  `check_test_collection.py` hermetic env (`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, strip `PYTEST_PLUGINS`) + negative-control tests;
  `check_reflexion_efficacy.py` grades committed fixture corpus when live corpus is vacuous (keeps fail-closed criterion; deterministic on clean checkout).
- Verification: `make gates` 18/18 PASS; `ruff check .` PASS; `pytest scripts -q` 1065 passed.
