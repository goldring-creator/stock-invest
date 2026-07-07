import json
import pytest
import database
from team import llm


class FakeMsg:
    def __init__(self, text):
        self.content = [type("B", (), {"text": text})()]
        self.usage = type("U", (), {"input_tokens": 10, "output_tokens": 5})()


def _patch_api(monkeypatch, responses):
    """anthropic 호출을 스텁. responses는 순서대로 반환할 문자열 리스트."""
    it = iter(responses)

    class FakeClient:
        class messages:
            @staticmethod
            def create(**kwargs):
                return FakeMsg(next(it))

    monkeypatch.setattr(llm, "_client", lambda: FakeClient())


def test_call_returns_text(tmp_db, monkeypatch):
    _patch_api(monkeypatch, ["안녕하세요"])
    assert llm.call("인사해줘", run_id="t-1") == "안녕하세요"


def test_call_logs_event(tmp_db, monkeypatch):
    _patch_api(monkeypatch, ["ok"])
    llm.call("x", run_id="t-1")
    with database.get_conn() as conn:
        n = conn.execute(
            "SELECT COUNT(*) FROM pipeline_event WHERE event_type='llm_call'"
        ).fetchone()[0]
    assert n == 1


def test_call_json_parses_fenced_block(tmp_db, monkeypatch):
    _patch_api(monkeypatch, ['설명입니다\n```json\n{"a": 1}\n```'])
    assert llm.call_json("x") == {"a": 1}


def test_call_json_retries_then_raises(tmp_db, monkeypatch):
    _patch_api(monkeypatch, ["json 아님", "여전히 아님", "끝까지 아님"])
    with pytest.raises(llm.LLMJsonError):
        llm.call_json("x")


def test_budget_exceeded(tmp_db, monkeypatch):
    _patch_api(monkeypatch, ["ok"] * 5)
    monkeypatch.setattr(llm, "DAILY_CALL_LIMIT", 2)
    llm.call("1"); llm.call("2")
    with pytest.raises(llm.BudgetExceeded):
        llm.call("3")
