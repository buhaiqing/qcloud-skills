# Retro — AX static audit + gate contract fixes（2026-12-27）

> Principle 0a 四层复盘。每条：❌ 症状 → ✅ 规则（触发/边界/复算命令）→ 处置。
> 证据根：`docs/superpowers/audits/2026-12-27-ax-audit.{json,md}`、`/tmp/ax-20261227/`（pane logs/result JSON）。

## 概念层
- ❌ “CI 红了很久” 被当成环境噪声；真实根因是 manifest gate 依赖未声明（PyYAML）导致 `run_gates.py --set ci` 在 manifest 装载阶段 exit 2，18 个 manifest gate 从未在 CI 执行。`check_test_collection` 在本机红则是另一根因（ambient pytest 插件 autoload）。
  ✅ 规则：门禁红先分型——“内容缺陷” vs “测量面/契约缺陷”；同一命令前后对比给证据后再改。触发=任何 gate 红/CI 红；边界=不把依赖缺失归因为业务失败；复算=`python3 scripts/run_gates.py --set ci`、`python3 scripts/check_test_collection.py`。
  处置：已修（CI workflow 补 PyYAML+requests；collection env 隔离 autoload/PYTEST_PLUGINS）。

## 结构层
- ❌ `check_reflexion_efficacy` 是 fail-closed gate，但其语料源（`audit-results/`）在 clean checkout/CI 上天然空且 3 条已跟踪 trace 均无 injection → 结构性不可满足，红信号失真。
  ✅ 规则：fail-closed gate 必须有“干净 checkout 可复现的测量语料”或明确 producer 顺序；缺 producer 时用已提交 fixture corpus 证明测量机制（并 WARN live corpus vacuous），不得靠放松阈值变绿。触发=gate 依赖 runtime/gitignored 产物；边界=不伪造 live fleet 证据；复算=`python3 scripts/check_reflexion_efficacy.py`（应显示 live+fixture 两路）。
  处置：已修（新增 `scripts/fixtures/reflexion/traces/` 参考语料；gate 双路判定，fixture 兜底但仍 fail-closed）。

## 机检层
- ❌ AX pane 证据含坏格式（命令段里带 `;` 被 `;` 拆分），若直接喂 scorer 会 exit 2。
  ✅ 规则：subagent 证据先机检再入审计；坏证据降级为 `unknown` 并留痕，不伪造 pass/fail。触发=任何 pane/agent 产出的 evidence；边界=不改 verdict 语义只修格式/降级；复算=`python3 ~/.agents/skills/ax-eval/scripts/ax_score.py --audit docs/superpowers/audits/2026-12-27-ax-audit.json --format md`（exit 0）。
  处置：merge 时清洗 19 条、降级 2 条；P1 人工复核后恢复为 path:line 证据。

## 过程层
- ❌ 大范围 AX 静态审计若单 agent 串行读 39 skills + scripts，慢且易漏。
  ✅ 规则：只读证据采集按 rubric 维度切 3 片并行（P+E / C+A / M+K），每片产出 JSON + result 落盘；主 agent 只做合并、机检、评分与修复决策。触发=≥3 独立只读取证面；边界=写操作仍单写者；复算=`python3 ~/.agents/skills/herdr-subagent/scripts/check_dispatch_surface.py --log /tmp/ax-20261227/orchestrate.log --tasks 3`（PASS）。
  处置：3 个 herdr pane 完成（758.8s/886.9s/863.1s），生命周期 PASS。

## 结果 / 验证

- AX static scorecard（deterministic）：floor=L0, provisional=yes; P L1(50% cov), E L0(43%), C L1(50%), M L2(33%), A L2(100% score, 80% cov, non-provisional), K L0(25%).
- Baseline→after（同类命令）：`check_test_collection` 本机坏插件环境 `exit 2` → `exit 0`（1063 collected, floor 981）；`check_reflexion_efficacy` 仅 live vacuous `exit 1` → live+fixture `exit 0`；`make gates` 18/18 PASS；`ruff check .` PASS；`pytest scripts -q` 1065 passed。
- OCR（workspace, exclude agsx dirty files）：3 reviewable files reviewed, 0 Critical/High findings.
