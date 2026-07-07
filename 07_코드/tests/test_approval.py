import database
from team import approval

RESULT = {
    "run_id": "20260707-005930", "action": "BUY", "ticker": "005930",
    "quantity": 3, "order_type": "MARKET", "rationale": "근거",
    "confidence": 70, "vetoed": False, "veto_reason": None,
    "constraints_applied": ["매크로 배율 ×0.7"],
    "flags": {"limit_up_count_60d": 0, "volatility_pct": 30,
              "momentum_state": "uptrend"},
    "research_summary": {"winner": "BULL", "thesis": "HBM 수요", "confidence": 74},
    "analyst_scores": {"fundamental": 62, "sentiment": 71, "news": 55,
                       "technical": 68},
    "exit_update": None,
}


def test_message_contains_key_sections():
    msg = approval.format_decision_message(RESULT)
    assert "005930" in msg and "BUY 3주" in msg
    assert "BULL" in msg and "62" in msg
    assert "매크로 배율" in msg


def test_poll_approve_executes(tmp_db, monkeypatch):
    executed = []
    updates = [{"update_id": 1, "callback_query": {
        "id": "cb1", "data": "approve:20260707-005930",
        "message": {"message_id": 10}}}]
    monkeypatch.setattr(approval, "_get_updates", lambda offset: updates)
    monkeypatch.setattr(approval, "_answer_callback", lambda cb_id, text: None)
    monkeypatch.setattr(approval, "_now_hhmm", lambda: "09:00")
    out = approval.poll_approvals({"20260707-005930": RESULT},
                                  execute_fn=lambda r: executed.append(r["ticker"]))
    assert out["20260707-005930"] == "approved"
    assert executed == ["005930"]


def test_poll_expiry(tmp_db, monkeypatch):
    monkeypatch.setattr(approval, "_get_updates", lambda offset: [])
    monkeypatch.setattr(approval, "_now_hhmm", lambda: "15:21")  # 마감 지남
    out = approval.poll_approvals({"20260707-005930": RESULT}, execute_fn=None)
    assert out["20260707-005930"] == "expired"
