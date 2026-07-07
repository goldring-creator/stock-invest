import database
from team import research
from team.analysts.base import AnalystReport


def _reports():
    mk = lambda a, s, sc: AnalystReport(analyst=a, ticker="005930",
                                        date="2026-07-07", stance=s, score=sc,
                                        summary=f"{a} 요약")
    return [mk("fundamental", "NEUTRAL", 62), mk("sentiment", "BULLISH", 71),
            mk("news", "NEUTRAL", 55), mk("technical", "BULLISH", 68)]


def test_debate_speaks_in_order_and_judges(tmp_db, monkeypatch):
    speeches = iter(["강세 논리 1", "약세 논리 1", "강세 반박", "약세 반박"])
    monkeypatch.setattr(research.llm, "call", lambda *a, **k: next(speeches))
    monkeypatch.setattr(research.llm, "call_json", lambda *a, **k: {
        "winner": "BULL", "thesis": "HBM 수요 논지", "confidence": 74,
        "key_points": ["p1"]})
    result = research.run_debate("r1", "005930", _reports(), rounds=2)
    assert result["winner"] == "BULL" and result["confidence"] == 74
    speakers = [t["speaker"] for t in result["transcript"]]
    assert speakers == ["bull", "bear", "bull", "bear"]
    with database.get_conn() as conn:
        n = conn.execute(
            "SELECT COUNT(*) FROM debate_log WHERE stage='research'").fetchone()[0]
    assert n == 5  # 발언 4 + 판정 1


def test_manager_invalid_winner_defaults_to_bear(tmp_db, monkeypatch):
    """판정 JSON이 이상하면 보수적으로 BEAR 처리."""
    monkeypatch.setattr(research.llm, "call", lambda *a, **k: "발언")
    monkeypatch.setattr(research.llm, "call_json", lambda *a, **k: {"winner": "??"})
    result = research.run_debate("r1", "005930", _reports(), rounds=1)
    assert result["winner"] == "BEAR"
