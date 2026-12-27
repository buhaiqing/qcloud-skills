from pathlib import Path

from copilot.engine import CopilotEngine
from copilot.models import Report


def test_engine_ask_simple_query():
    engine = CopilotEngine()
    report = engine.ask("查 ins-abc 的状态")
    assert isinstance(report, Report)
    assert report.summary
    assert report.report_path == ""
    assert report.aggregated is False


def test_engine_ask_cruise_writes_aggregated_report(tmp_path, monkeypatch):
    reports_dir = tmp_path / "reports"
    monkeypatch.setattr(
        "copilot.report_gen.default_reports_dir",
        lambda: reports_dir,
    )

    class FakeDispatcher:
        def execute(self, plan, blackboard, session_id, parallel=True, **kwargs):
            from copilot.models import StepResult
            from copilot.report_gen import synthesize_from_blackboard

            contributions = {
                "qcloud-proactive-inspection": {
                    "verdict": "WARNING",
                    "findings": [{"summary": "磁盘未加密"}],
                }
            }
            report = synthesize_from_blackboard(contributions)
            return [
                StepResult(step_id="cruise-1", status="success", output={"has_critical": False}),
                StepResult(
                    step_id="report-1",
                    status="success",
                    output={"report": report, "has_critical": False},
                ),
            ]

    engine = CopilotEngine()
    engine._plan_dispatcher = FakeDispatcher()
    report = engine.ask(
        "巡检朔州天源全部资源",
        session_id="test-cruise-report",
        audience="summary",
        l3_reviewed=True,
    )
    assert report.aggregated is True
    assert report.report_path.endswith("final-report.md")
    assert Path(report.report_path).is_file()
    assert "磁盘未加密" in Path(report.report_path).read_text(encoding="utf-8")


def test_engine_ask_diagnose():
    engine = CopilotEngine()
    report = engine.ask("为什么我的 VM 慢")
    assert isinstance(report, Report)
    assert len(report.sections) > 0


def test_engine_ask_unknown():
    engine = CopilotEngine()
    report = engine.ask("你好")
    assert "unknown" in report.summary.lower() or "unknown" in str(report.sections).lower()


def test_run_execution_writes_terminal_blackboard_status(tmp_path, monkeypatch):
    from copilot.blackboard import BlackboardClient
    from copilot.models import ClassifiedIntent, ExecutionPlan, IntentType
    from copilot.session import SessionManager

    bb_client = BlackboardClient(board_dir=tmp_path)
    monkeypatch.setattr(
        "copilot.engine.SessionManager",
        lambda: SessionManager(blackboard=bb_client),
    )
    engine = CopilotEngine()
    engine._session_id = "ses-complete"
    plan = ExecutionPlan(
        intent=ClassifiedIntent(IntentType.UNKNOWN, targets=[]),
        steps=[],
        context={},
    )
    monkeypatch.setattr(engine._plan_dispatcher, "execute", lambda *a, **k: [])
    result = engine._run_execution(plan, audience="detailed", l3_reviewed=True)
    assert result.status == "completed"
    boards = list(tmp_path.glob("*.json"))
    assert len(boards) == 1
    import json

    board = json.loads(boards[0].read_text(encoding="utf-8"))
    assert board["status"] == "completed"
    assert board["status"] != "active"


def test_awaiting_confirmation_status_maps_to_awaiting(tmp_path, monkeypatch):
    from copilot.blackboard import BlackboardClient
    from copilot.models import ClassifiedIntent, ExecutionPlan, IntentType, Report
    from copilot.session import SessionManager

    bb_client = BlackboardClient(board_dir=tmp_path)
    monkeypatch.setattr(
        "copilot.engine.SessionManager",
        lambda: SessionManager(blackboard=bb_client),
    )
    engine = CopilotEngine()
    engine._session_id = "ses-awaiting"
    plan = ExecutionPlan(
        intent=ClassifiedIntent(IntentType.UNKNOWN, targets=[]),
        steps=[],
        context={},
    )
    monkeypatch.setattr(engine._plan_dispatcher, "execute", lambda *a, **k: [])
    monkeypatch.setattr(
        engine,
        "_build_final_report",
        lambda *a, **k: ("awaiting_confirmation", Report(title="t", summary="s")),
    )
    result = engine._run_execution(plan, audience="detailed", l3_reviewed=False)
    assert result.status == "awaiting_confirmation"
    boards = list(tmp_path.glob("*.json"))
    assert len(boards) == 1
    import json

    board = json.loads(boards[0].read_text(encoding="utf-8"))
    assert board["status"] == "awaiting_confirmation"


def test_l3_block_maps_aborted_to_failed(tmp_path, monkeypatch):
    from copilot.blackboard import BlackboardClient
    from copilot.models import (
        ClassifiedIntent,
        ExecutionPlan,
        IntentType,
        Report,
        ReportSection,
    )
    from copilot.session import SessionManager

    bb_client = BlackboardClient(board_dir=tmp_path)
    monkeypatch.setattr(
        "copilot.engine.SessionManager",
        lambda: SessionManager(blackboard=bb_client),
    )
    engine = CopilotEngine()
    engine._session_id = "ses-aborted"
    plan = ExecutionPlan(
        intent=ClassifiedIntent(IntentType.DIAGNOSE, targets=["vm"]),
        steps=[],
        context={},
    )
    critical_report = Report(
        title="t",
        summary="s",
        sections=[ReportSection(title="x", severity="critical")],
    )
    monkeypatch.setattr(engine._plan_dispatcher, "execute", lambda *a, **k: [])
    monkeypatch.setattr(
        engine,
        "_build_final_report",
        lambda *a, **k: ("completed", critical_report),
    )
    result = engine._run_execution(plan, audience="detailed", l3_reviewed=False)
    assert result.status == "aborted"
    boards = list(tmp_path.glob("*.json"))
    assert len(boards) == 1
    import json

    board = json.loads(boards[0].read_text(encoding="utf-8"))
    assert board["status"] == "failed"


def test_gate_failure_marks_session_failed(tmp_path, monkeypatch):
    from copilot.blackboard import BlackboardClient
    from copilot.session import SessionManager

    bb_client = BlackboardClient(board_dir=tmp_path)
    monkeypatch.setattr(
        "copilot.engine.SessionManager",
        lambda: SessionManager(blackboard=bb_client),
    )
    engine = CopilotEngine()
    report = engine.ask("删除 ins-abc", session_id="ses-gate-fail")
    assert report.summary
    boards = list(tmp_path.glob("ses-gate-fail.json"))
    assert len(boards) == 1
    import json

    board = json.loads(boards[0].read_text(encoding="utf-8"))
    assert board["status"] == "failed"
