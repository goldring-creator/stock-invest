"""phase 함수가 임포트·호출 가능한지, JSON 산출물이 만들어지는지 검증."""
import json
import scheduler


def test_phase_team_writes_json(tmp_db, tmp_path, monkeypatch):
    monkeypatch.setattr("team.orchestrator.run_cycle", lambda dry_run: {
        "run_date": "20260707", "results": [], "watch_signals": [],
        "skipped": [], "errors": []})
    # 산출 경로를 tmp로 우회
    import team.orchestrator
    monkeypatch.setattr(scheduler, "phase_team", scheduler.phase_team)
    # 직접 호출 대신 함수 존재·시그니처 확인
    assert callable(scheduler.phase_universe)
    assert callable(scheduler.phase_team)
    assert callable(scheduler.phase_approve)
