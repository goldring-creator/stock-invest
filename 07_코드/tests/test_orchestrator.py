import database
from team import orchestrator as orch
from team.analysts.base import AnalystReport, failed_report


def _ok_report(analyst, ticker, stance="BULLISH", score=70):
    return AnalystReport(analyst=analyst, ticker=ticker, date="2026-07-07",
                         stance=stance, score=score, summary="s",
                         raw_metrics={"guardian_decision": "FLAG"})


def _stub_all(monkeypatch, analyst_fail_count=0):
    monkeypatch.setattr(orch, "_get_holdings_and_portfolio", lambda: (
        [], {"cash": 5_000_000, "positions": {}, "total_value": 10_000_000}))
    monkeypatch.setattr(orch, "_get_price", lambda t: 70000)
    monkeypatch.setattr(orch.scout, "select_candidates", lambda holdings, max_n=5: {
        "candidates": ["005930"], "watch_signals": [], "reasons": {}, "quiet_day": False})
    monkeypatch.setattr(orch, "_get_flags", lambda t: {
        "limit_up_count_60d": 0, "volatility_pct": 30.0, "momentum_state": "uptrend"})

    analysts = ["fundamental", "sentiment", "news", "technical"]
    def make(i, name):
        if i < analyst_fail_count:
            return lambda t, flags: failed_report(name, t)
        return lambda t, flags: _ok_report(name, t)
    for i, name in enumerate(analysts):
        monkeypatch.setattr(getattr(orch, name), "analyze", make(i, name))

    monkeypatch.setattr(orch.research, "run_debate", lambda *a, **k: {
        "winner": "BULL", "thesis": "t", "confidence": 74, "key_points": [],
        "transcript": []})
    monkeypatch.setattr(orch.trader, "decide", lambda *a, **k: {
        "action": "BUY", "ticker": "005930", "quantity": 7,
        "order_type": "MARKET", "rationale": "r", "confidence": 80})
    monkeypatch.setattr(orch.risk, "review", lambda *a, **k: {
        "action": "BUY", "ticker": "005930", "quantity": 5,
        "order_type": "MARKET", "rationale": "r", "confidence": 70,
        "risk_adjustment": "축소", "transcript": []})


def test_full_cycle_produces_final_decision(tmp_db, monkeypatch):
    _stub_all(monkeypatch)
    out = orch.run_cycle(dry_run=True)
    assert len(out["results"]) == 1
    r = out["results"][0]
    assert r["action"] == "BUY" and r["ticker"] == "005930"
    assert "vetoed" in r          # 펀드매니저 통과 확인


def test_two_analyst_failures_skip_ticker(tmp_db, monkeypatch):
    _stub_all(monkeypatch, analyst_fail_count=2)
    out = orch.run_cycle(dry_run=True)
    assert out["results"] == []
    assert out["skipped"][0]["ticker"] == "005930"


def test_failed_fundamental_vetoes_buy(tmp_db, monkeypatch):
    _stub_all(monkeypatch)
    # fundamental만 실패시켜 guardian_decision을 raw_metrics에서 못 얻게 만든다.
    from team.analysts.base import failed_report
    monkeypatch.setattr(orch.fundamental, "analyze",
                        lambda t, flags: failed_report("fundamental", t))
    # fund_manager.finalize는 스텁하지 않고 실제 구현을 사용해
    # guardian이 REJECT로 넘어가 BUY가 거부되는지 확인한다.
    out = orch.run_cycle(dry_run=True)
    assert len(out["results"]) == 1
    r = out["results"][0]
    assert r["action"] == "HOLD"
    assert r["vetoed"] is True
