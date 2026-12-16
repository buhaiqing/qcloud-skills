# Retro — AX optimization + GCL trajectory（2026-12-16）

> Principle 0a 四层复盘。每条：❌ 症状 → ✅ 规则（触发/边界/复算命令）→ 处置。
> 证据根：`.runtime/gcl-ax-trajectory/`（meta/rubric/graders/preflight/dispatch-manifest/critic/）

## 概念层

- ❌ 把「进程合规」当默认已完成：先 decide 派发、后补 GCL step0/Round0，顺序倒置（用户中途要求 GCL）。
  ✅ 规则：进入任何 fan-out 前先写 loop_decision/risk_tier/max_iter 并判定仓内 GCL 触发条件；顺序不可重排，迟到判定必须显式记为偏差，不得事后装作前置。
  复算：`.runtime/gcl-ax-trajectory/meta.yaml` deviations_recorded（step0-after-decide 条）。
  处置：已修（记录在案）+ 转门禁：Round0 文件落盘后才允许 Round1+/fix 阶段。
- ❌ 把 CADL 整份规范搬进通用编排技能 = 双源漂移温床（本次 F1 即同类事故）。
  ✅ 规则：跨仓只搬判定框架，仓内机制以仓内文档为准；引用而非复制。
  复算：`rg -c 'compound-assets' myskills/skills/subagent-orchestrator/SKILL.md` → 2（Principle 0a 指针 + Reference index）。
  处置：已修（myskills references/compound-assets.md，65 行，已与 SKILL.md 双向关联）。

## 结构层

- ❌ 派发计划与执行记录脱节：decision tasks（cvm/gcl_runner/AGENTS 占位）≠ 路由表（AxSliceA/B/C）。
  ✅ 规则：单一 canonical dispatch manifest（agent/计划模型/实际模型/结局），其余表格只是其渲染。
  复算：`python3 -c "import json; m=json.load(open('.runtime/gcl-ax-trajectory/dispatch-manifest.json')); print(len(m['dispatches']))"` → 5。
  处置：已修。
- ❌ handoff/R0.md 一度建在仓根：仓内零引用、指向被忽略的 .runtime，长期进仓是悬空指针。
  ✅ 规则：每 run 锚点放运行态（gitignored），耐久 spec 放 docs/superpowers/specs/。
  复算：`git check-ignore -v handoff/R0.md` → `.gitignore:240:handoff/` 命中；`git ls-files | grep` 无仓根 handoff 追踪文件。
  处置：已修（R0 迁入 .runtime/gcl-ax-trajectory/R0.md，.gitignore 加 handoff/）。

## 机检层

- ❌ T2/T3/T4 grader 恒真：T2 打印 diff 不断言、T3 grep 自己写的 PASS 字符串、T4 只 test -f；SPEC 自检更因前导空格恒红外加过度宣称（注释称查了 critics 实际没查）。
  ✅ 规则：grader 必须能失败——断言精确基线、断言独立 artifact 字段、断言 substantiv 内容，并带负对照（bogus spec 必须不通过）。
  复算：graders.yaml T1-T5T6 全量重跑 exit 0；bogus 5 行 spec 对新 T4 oracle = False；SPEC 抽取块 exit 0。
  处置：已修（R2B BLOCKER → Generator 第 2 轮修复）。
- ❌ 模板尾行与 linter 强制钩子差一字节（全角 ） vs ASCII )），模板生成的技能过不了 cadl_lint，--fix 还会追加第二份钩子。
  ✅ 规则：生成源与 enforced 常量必须有字节一致性回归测试，属性断言（前缀/后缀）防不住单字符漂移。
  复算：`python3 -c "import sys; sys.path.insert(0,'scripts'); from cadl_lint import CANONICAL_HOOK; tpl=open('qcloud-skill-generator/references/qcloud-skill-template.md').read(); print([l for l in tpl.splitlines() if l.strip()][-1]==CANONICAL_HOOK)"` → 修前 False / 修后 True；`pytest scripts/cadl_lint_test.py` → 20 passed。
  处置：已修（模板 1 字节 + 回归测试 + 执行前景化指引）。

## 过程层

- ❌ 子代理结局不可审计：AxSliceA/B、GclCritic1 被用户收回主 Agent，Critic2 报告只存在于会话输出未落盘。
  ✅ 规则：每次派发结局（完成/取消/收回）当日写入 manifest + critic 报告落盘；收回重跑必须留痕（谁重跑的、用的什么方法）。
  复算：`ls .runtime/gcl-ax-trajectory/critic/` → R1-critic2.md + R1-main-critic1.md；manifest 含 3 条 CANCELLED 结局。
  处置：已修。
- ❌ 审计发现分流缺失：41 条 gate-wiring（W5 死脚本）与 gcl_runner cost 占位（tokens=0/usd=None）若盲目「全修」会越界引爆。
  ✅ 规则：发现先分流——本轮可修 / 需属主决策 / pre-existing 记录在案；分流理由落盘，不把未修包装成完成。
  复算：`python3 scripts/check_gate_wiring.py` → exit 1「41 finding(s)」；`grep -c "cadl_lint_test\|qcloud-skill-template\|ax-optimization" <output>` → 0（与本轮改动零关联）。
  处置：41 条（需逐脚本属主裁决）与 cost 占位（需 KPI 消费方确认 schema）转人裁/后续专项，本轮不宣称修复。

## 终局

- R2 结论：R2A=MAJOR_ONLY（T2/T3/T4/F1 已修，NEW-3 rubric 漂移 + NEW-4 harness schema 不兼容为新 MAJOR）；R2B=BLOCKER（T4 自检前导空格 bug + Critic2 报告未落盘）。
- R2 修复：rubric.yaml 同步新命令、graders.yaml 转 harness items[] 并产出 graders/R2.yaml（overall=pass）、T7/T8 重划 llm_judge+证据路径、outcome backfill=OUTCOME_RECORDED、T5T6 加固为字段级断言、harness R3 overall=pass。
- R3 结论（MAX_ITER=3 触顶前收口）：双 Critic 均 SATISFIED。R2A：blockers=0 majors=0 minors=3 unverified=1；R2B：两 BLOCKER 已修。接受的 MINOR：T2 diffstat 对等计数内容篡改盲区（rubric 口径即 diffstat 范围）、语义空壳 spec 可过字符串 grader、sequential-thinking 仅索引（逐字稿在 session history）。
- Slice A/B/C 处置：A→模板前景化指引（FIXED）；B→eval_queries 33/33 合格无修、其余 readout 缺口记录待专项；C→F1 已修、F2 记录待专项。

## 后续专项（同日续作，用户指示两仓提交后继续修）

- ❌ 41 条 W5 死脚本：分三类处置——仅自引用脚本（8 个入口 + 4 个测试覆盖库连同其测试，共 16 文件）删除；有外部引用的入口脚本（24 个）声明进 manifest `tools:`；2 个有 spec/技能侧引用的测试库（agent_slo、negotiation）列豁免并注明复访条件。
  ✅ 规则：脚本必须有记录在案的调用方；manifest `tools:` 声明即记录（checker 在闭包前以声明为种子）；无任何外部引用的脚本不予声明、直接删除。
  复算：`python3 scripts/check_gate_wiring.py` → exit 0「86/162 wired」；`pytest scripts/check_gate_wiring_test.py` → 36 passed（含 tools 声明回归测试）；`check_test_collection` → 1061 ≥ floor 981。
- ❌ gcl_runner evidence 成本全零占位（tokens=0、wall_clock=0）：LLM 响应的 usage 在 `_call_llm_chat` 被丢弃。
  ✅ 规则：成本字段只能来自真实 usage 聚合，无数据时为 null + source=unavailable，禁止假零；lift/drag 仅在 trace 带 baseline_scores 时计算，缺失为 null。
  复算：`pytest scripts/gcl_runner_llm_critic_test.py scripts/gcl_runner_test.py` → 100 passed（usage 11+7=18、双路 _usage 求和、profile_delta 0.5→0.8 Δ=0.3、无 usage 时 cost.tokens=None）。
  处置：已修（`_call_llm_chat_with_usage`/`_normalize_usage`/`profile_delta`/`_trace_token_total`/`_trace_wall_clock_ms`）。
