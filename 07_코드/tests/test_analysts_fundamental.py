from team.analysts import base, fundamental


class FakeGuardian:
    def __init__(self, decision, score):
        self.ticker = "005930"
        self.decision = decision
        self.score = score
        self.reason = "해자 있음"
        self.citations = ["버핏 서한 1984"]
        self.red_flags = ["부채 증가"]
        self.principles = {"moat": True}


def test_approve_maps_to_bullish(monkeypatch):
    monkeypatch.setattr(fundamental, "_run_guardian",
                        lambda t: FakeGuardian("APPROVE", 88))
    r = fundamental.analyze("005930", flags={})
    assert r.stance == "BULLISH" and r.score == 88
    assert r.raw_metrics["guardian_decision"] == "APPROVE"
    assert r.analyst == "fundamental"


def test_reject_maps_to_bearish(monkeypatch):
    monkeypatch.setattr(fundamental, "_run_guardian",
                        lambda t: FakeGuardian("REJECT", 40))
    r = fundamental.analyze("005930", flags={})
    assert r.stance == "BEARISH"
    assert "부채 증가" in r.risks


def test_guardian_failure_returns_neutral(monkeypatch):
    def boom(t):
        raise RuntimeError("DART 오류")
    monkeypatch.setattr(fundamental, "_run_guardian", boom)
    r = fundamental.analyze("005930", flags={})
    assert r.stance == "NEUTRAL" and r.score == 50
    assert r.summary == "분석 실패"


def test_report_to_dict_roundtrip():
    r = base.failed_report("news", "000660")
    d = r.to_dict()
    assert d["analyst"] == "news" and d["stance"] == "NEUTRAL"
