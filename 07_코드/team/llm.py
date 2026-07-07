"""
LLM 호출 래퍼 — Haiku(경량)/Sonnet(추론) 이원화, JSON 파싱, 일일 비용 상한.
모든 호출은 pipeline_event(llm_call)로 기록된다.
"""
import sys
import json
import re
import time
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

import anthropic
from config_loader import get_claude_config
from database import get_conn

MODEL_LIGHT = "claude-haiku-4-5-20251001"
MODEL_REASONING = "claude-sonnet-5"
DAILY_CALL_LIMIT = 200
API_RETRY = 2           # API 오류 재시도 횟수
JSON_RETRY = 2          # JSON 파싱 실패 재시도 횟수


class BudgetExceeded(Exception):
    pass


class LLMJsonError(Exception):
    pass


def _client() -> anthropic.Anthropic:
    api_key = get_claude_config().get("api_key", "")
    return anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()


def _today_call_count() -> int:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT COUNT(*) FROM pipeline_event "
            "WHERE event_type='llm_call' AND date(created_at)=date('now','localtime')"
        ).fetchone()
    return row[0]


def _log_call(run_id: Optional[str], model: str, usage) -> None:
    payload = json.dumps({
        "model": model,
        "input_tokens": getattr(usage, "input_tokens", 0),
        "output_tokens": getattr(usage, "output_tokens", 0),
    }, ensure_ascii=False)
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO pipeline_event (run_id, event_type, payload) "
            "VALUES (?, 'llm_call', ?)",
            (run_id, payload),
        )


def call(prompt: str, model: str = MODEL_REASONING, max_tokens: int = 2048,
         run_id: Optional[str] = None) -> str:
    if _today_call_count() >= DAILY_CALL_LIMIT:
        raise BudgetExceeded(f"일일 LLM 호출 상한 {DAILY_CALL_LIMIT}회 초과")
    last_err = None
    for attempt in range(API_RETRY + 1):
        try:
            msg = _client().messages.create(
                model=model,
                max_tokens=max_tokens,
                messages=[{"role": "user", "content": prompt}],
            )
            _log_call(run_id, model, getattr(msg, "usage", None))
            return msg.content[0].text.strip()
        except anthropic.APIError as e:
            last_err = e
            time.sleep(2 * (attempt + 1))
    raise last_err


def _extract_json(text: str) -> dict:
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    raw = m.group(1) if m else None
    if raw is None:
        m = re.search(r"\{.*\}", text, re.DOTALL)
        raw = m.group(0) if m else None
    if raw is None:
        raise ValueError("JSON 블록 없음")
    return json.loads(raw)


def call_json(prompt: str, model: str = MODEL_REASONING, max_tokens: int = 1024,
              run_id: Optional[str] = None) -> dict:
    suffix = "\n\n반드시 유효한 JSON 객체 하나만 ```json 코드블록``` 안에 출력하세요."
    for _ in range(JSON_RETRY + 1):
        text = call(prompt + suffix, model=model, max_tokens=max_tokens, run_id=run_id)
        try:
            return _extract_json(text)
        except (ValueError, json.JSONDecodeError):
            continue
    raise LLMJsonError("JSON 파싱 최종 실패")
