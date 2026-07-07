import database
from team import trader
from team.analysts.base import AnalystReport

REPORTS = [AnalystReport(analyst="fundamental", ticker="005930",
                         date="2026-07-07", stance="BULLISH", score=70,
                         summary="s")]
RESEARCH = {"winner": "BULL", "thesis": "t", "confidence": 74, "key_points": []}
PORTFOLIO = {"cash": 5_000_000, "positions": {}, "total_value": 10_000_000}


def test_buy_quantity_capped_by_order_limit(tmp_db, monkeypatch):
    """LLM이 100주를 제안해도 건당 50만원 한도로 캡."""
    monkeypatch.setattr(trader.llm, "call_json", lambda *a, **k: {
        "action": "BUY", "quantity": 100, "rationale": "r", "confidence": 80})
    d = trader.decide("r1", "005930", REPORTS, RESEARCH, PORTFOLIO, price=70000)
    assert d["action"] == "BUY"
    assert d["quantity"] == 7          # 500,000 // 70,000
    with database.get_conn() as conn:
        n = conn.execute(
            "SELECT COUNT(*) FROM decision_report WHERE stage='trader'"
        ).fetchone()[0]
    assert n == 1


def test_invalid_action_becomes_hold(tmp_db, monkeypatch):
    monkeypatch.setattr(trader.llm, "call_json", lambda *a, **k: {
        "action": "YOLO", "quantity": 1})
    d = trader.decide("r1", "005930", REPORTS, RESEARCH, PORTFOLIO, price=70000)
    assert d["action"] == "HOLD" and d["quantity"] == 0


def test_sell_without_position_becomes_hold(tmp_db, monkeypatch):
    monkeypatch.setattr(trader.llm, "call_json", lambda *a, **k: {
        "action": "SELL", "quantity": 5})
    d = trader.decide("r1", "005930", REPORTS, RESEARCH, PORTFOLIO, price=70000)
    assert d["action"] == "HOLD"


def test_nonpositive_price_forces_hold(tmp_db, monkeypatch):
    """가격이 0 이하(호가 이상)면 BUY 캡 로직을 건너뛰지 않고 HOLD로 강제."""
    monkeypatch.setattr(trader.llm, "call_json", lambda *a, **k: {
        "action": "BUY", "quantity": 10, "rationale": "r", "confidence": 80})
    d = trader.decide("r1", "005930", REPORTS, RESEARCH, PORTFOLIO, price=0)
    assert d["action"] == "HOLD"
    assert d["quantity"] == 0


def test_nonnumeric_confidence_defaults(tmp_db, monkeypatch):
    """LLM이 confidence로 숫자가 아닌 값을 반환해도 예외 없이 기본값(0)으로 처리."""
    monkeypatch.setattr(trader.llm, "call_json", lambda *a, **k: {
        "action": "HOLD", "quantity": 0, "confidence": "high"})
    d = trader.decide("r1", "005930", REPORTS, RESEARCH, PORTFOLIO, price=70000)
    assert d["confidence"] == 0
    assert isinstance(d["confidence"], int)
