from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

# Sentinel for ask_default_on_timeout: distinguishes "planner never declared"
# (inherit env) from "planner set explicit value" (None or "first").
_ASK_DEFAULT_UNSET: Any = object()


class IntentType(str, Enum):
    DIAGNOSE = "diagnose"
    INSPECT = "inspect"
    CRUISE = "cruise"
    ACT = "act"
    COMPARE = "compare"
    REPORT = "report"
    UNKNOWN = "unknown"


@dataclass
class ParsedRequest:
    raw: str
    normalized: str
    entities: dict[str, list[str]] = field(default_factory=dict)
    confidence: float = 1.0


@dataclass
class ClassifiedIntent:
    primary: IntentType
    targets: list[str]
    secondary: list[IntentType] = field(default_factory=list)
    confidence: float = 1.0


@dataclass
class AskOption:
    """One option in an ask_user plan step (BC-T1 schema 1.2)."""

    value: str
    label: str
    description: str = ""


@dataclass
class Condition:
    """Branching condition for adaptive plan execution."""
    expression: str  # Jinja2 template: "{{output.diagnose.cpu_usage}} > 80"
    true_branch: str = ""  # step id if true; empty = always-true in orchestration patterns
    false_branch: str | None = None  # step id if false (optional)


@dataclass
class PlanStep:
    id: str
    type: str  # skill_call | cruise_run | alert_analyze | synthesize_report | report | ask_user
    skill: str | None = None
    operation: str = ""
    params: dict[str, Any] = field(default_factory=dict)
    depends_on: list[str] = field(default_factory=list)
    description: str = ""
    destructive: bool = False
    parallel_group: int = 0
    reads_from_blackboard: list[str] = field(default_factory=list)
    writes_to_blackboard: bool = False
    # ask_user dedicated fields (used when type == "ask_user", BC-T1 schema 1.2)
    ask_user_options: list[AskOption] = field(default_factory=list)
    ask_timeout_seconds: int = 60
    ask_user_context_key: str = "region"
    # Default sentinel distinguishing "planner never declared" from
    # "planner explicitly wants fail-fast". ask_user_runner.py reads this
    # via `is _ASK_DEFAULT_UNSET` to decide whether to consult the env.
    # Explicit values: "first" (auto-select first option), None (fail-fast).
    ask_default_on_timeout: str | None = _ASK_DEFAULT_UNSET  # type: ignore[assignment]
    # Phase 2.1: Adaptive Workflow Engine
    condition: Condition | None = None  # branching condition
    discovery: bool = False  # True = this step may discover new info
    max_revisions: int = 0  # max plan revisions allowed (default 0 = disabled)


# Phase 2.2: Intent-Driven Goal Inference



@dataclass
class SkillChain:
    """One candidate skill chain for GoalInference."""

    skills: list[str]  # ["qcloud-cvm-ops", "qcloud-monitor-ops"]
    description: str  # "快速诊断 (CVM + Monitor)"
    estimated_duration: str  # "约 2 分钟"
    risk: str  # "low" | "medium" | "high"
    reads_only: bool  # True = only read operations


@dataclass
class InferredGoal:
    """Result of GoalInference.infer()."""

    goal: str  # "diagnose_performance"
    description: str  # "诊断 CVM ins-xxx 的性能问题"
    confidence: float  # 0.0-1.0
    candidate_chains: list[SkillChain]  # 2+ candidate skill chains
    risk_level: str  # "low" | "medium" | "high"
    clarifying_questions: list[str]  # asked when confidence < 0.7

# Phase 2.3: Cross-Skill Autonomous Orchestration


@dataclass
class OrchestrationPattern:
    """One pre-defined cross-skill orchestration pattern."""

    name: str  # "F1" | "F2" | "P1" | "A1" | "A2"
    description: str
    trigger_conditions: list[Condition]  # all must be true to match
    skill_chain: list[str]  # ordered list of skills to invoke
    handoff_schema: str  # path to JSON Schema for context handoff
    fallback_pattern: str | None = None  # pattern name to fall back on failure




DEFAULT_DISPATCH_CONFIG: dict[str, Any] = {
    "max_parallel_groups": 1,
    "stop_on_first_critical": True,
    "human_review_on": ["verdict == CRITICAL"],
}


@dataclass
class ExecutionPlan:
    intent: ClassifiedIntent
    steps: list[PlanStep]
    context: dict[str, Any] = field(default_factory=dict)
    safety_level: int = 0
    plan_id: str | None = None
    dispatch_config: dict[str, Any] = field(default_factory=lambda: dict(DEFAULT_DISPATCH_CONFIG))


@dataclass
class StepResult:
    step_id: str
    status: str  # "success" | "failure" | "skipped" | "pending_confirmation"
    output: dict[str, Any] | None = None
    error: str | None = None
    duration_ms: int = 0
    # Phase 1.3 — populated by ErrorEscalator integration. Optional for
    # backward compatibility with existing call sites that don't read them.
    error_code: str | None = None
    retry_count: int = 0
    delegate_to: str | None = None


@dataclass
class ExecutionResult:
    plan: ExecutionPlan
    step_results: list[StepResult]
    final_report: Report | None = None
    status: str = "completed"  # "completed" | "partial" | "aborted" | "awaiting_confirmation"
    safety_violations: list[str] = field(default_factory=list)


@dataclass
class ReportSection:
    title: str
    severity: str  # "critical" | "warning" | "info" | "success"
    findings: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    raw_data: dict[str, Any] | None = None


@dataclass
class Report:
    title: str
    summary: str
    sections: list[ReportSection] = field(default_factory=list)
    execution_trace: list[dict] = field(default_factory=list)
    duration_ms: int = 0
    report_path: str = ""
    summary_report_path: str = ""
    aggregated: bool = False
    customer: str = ""
    user_request: str = ""
    audience: str = "detailed"


@dataclass
class SessionState:
    session_id: str
    created_at: str
    history: list[dict] = field(default_factory=list)
    current_plan: ExecutionPlan | None = None
    context: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# EVO-1 self-evolution signals (L3→L4闭环)
# ---------------------------------------------------------------------------

@dataclass
class EvolutionSignals:
    """Aggregated EVO-1 decision signals produced by subagent fan-out.

    Produced by CopilotEngine._query_evolution() and consumed by
    SkillDispatcher (route_hint / calibrated_thresholds) and
    gcl_runner._rubric_calibration() (calibrated_thresholds).
    """

    skill: str
    route_hint: str | None = None          # from EvolutionPolicy.route_hint()
    calibrated_thresholds: dict[str, float] | None = None  # from recommend_threshold()
    allowlist: set[str] | None = None     # from op_allowlist()
    source: str = "evolution_policy"       # "evolution_policy" | "store_only" | "none"
