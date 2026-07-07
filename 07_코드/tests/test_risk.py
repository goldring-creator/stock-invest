import database
from team import risk

DECISION = {"action": "BUY", "ticker": "005930", "quantity": 7,
            "order_type": "MARKET", "rationale": "r", "confidence": 80}


def test_three_perspectives_speak(tmp_db, monkeypatch):
    speeches = iter(["공격형 의견", "중립형 의견", "보수형 의견"])
    monkeypatch.setattr(risk.llm, "call", lambda *a, **k: next(speeches))
    monkeypatch.setattr(risk.llm, "call_json", lambda *a, **k: {
        "action": "BUY", "quantity": 5, "risk_adjustment": "변동성 반영 축소",
        "confidence": 70})
    r = risk.review("r1", "005930", DECISION, [], {"volatility_pct": 85})
    assert r["quantity"] == 5                    # 7 → 5 축소 허용
    assert [t["speaker"] for t in r["transcript"]] == ["risky", "neutral", "safe"]
    with database.get_conn() as conn:
        n = conn.execute(
            "SELECT COUNT(*) FROM debate_log WHERE stage='risk'").fetchone()[0]
    assert n == 4  # 발언 3 + 판정 1


def test_manager_cannot_increase_quantity(tmp_db, monkeypatch):
    monkeypatch.setattr(risk.llm, "call", lambda *a, **k: "의견")
    monkeypatch.setattr(risk.llm, "call_json", lambda *a, **k: {
        "action": "BUY", "quantity": 99, "risk_adjustment": "확대"})
    r = risk.review("r1", "005930", DECISION, [], {})
    assert r["quantity"] == 7                    # 늘리기 금지 → 원래 수량 유지


def test_judge_failure_keeps_trader_decision(tmp_db, monkeypatch):
    monkeypatch.setattr(risk.llm, "call", lambda *a, **k: "의견")
    def boom(*a, **k):
        raise risk.llm.LLMJsonError("fail")
    monkeypatch.setattr(risk.llm, "call_json", boom)
    r = risk.review("r1", "005930", DECISION, [], {})
    assert r["action"] == "BUY" and r["quantity"] == 7
    assert "판정 실패" in r["risk_adjustment"]


def test_judge_cannot_flip_direction(tmp_db, monkeypatch):
    monkeypatch.setattr(risk.llm, "call", lambda *a, **k: "의견")
    monkeypatch.setattr(risk.llm, "call_json", lambda *a, **k: {
        "action": "SELL", "quantity": 5, "risk_adjustment": "방향 반전 시도"})
    r = risk.review("r1", "005930", DECISION, [], {})
    assert r["action"] == "BUY"                  # 반전 무시 — 원래 방향 유지
    assert r["quantity"] == 5                     # 축소는 그대로 적용


def test_judge_can_downgrade_to_hold(tmp_db, monkeypatch):
    monkeypatch.setattr(risk.llm, "call", lambda *a, **k: "의견")
    monkeypatch.setattr(risk.llm, "call_json", lambda *a, **k: {
        "action": "HOLD", "quantity": 0, "risk_adjustment": "위험 과다 — 보류"})
    r = risk.review("r1", "005930", DECISION, [], {})
    assert r["action"] == "HOLD"
    assert r["quantity"] == 0
