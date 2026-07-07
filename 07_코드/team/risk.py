"""리스크팀 — 공격/중립/보수 3관점 토론으로 트레이더 결정을 재검토 (설계 3.1 Ⅳ)."""
import sys
import json
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).parent.parent))

from team import llm, events
from team.analysts.base import AnalystReport, flags_text
from team.research import _reports_text

PERSPECTIVES = [
    ("risky", "당신은 공격형 리스크 위원입니다. 기회 손실 관점에서 이 결정이 "
              "너무 소극적이지 않은지 평가하세요. 4문장 이내."),
    ("neutral", "당신은 중립형 리스크 위원입니다. 기대수익과 리스크의 균형 "
                "관점에서 평가하세요. 4문장 이내."),
    ("safe", "당신은 보수형 리스크 위원입니다. 최대 손실 시나리오와 리스크 "
             "플래그(상한가 이력·변동성)를 근거로 평가하세요. 4문장 이내."),
]

JUDGE_SCHEMA = ('{"action": "BUY|SELL|HOLD", "quantity": 정수, '
                '"risk_adjustment": "조정 사유", "confidence": 0-100}')


def review(run_id: str, ticker: str, trader_decision: dict,
           reports: List[AnalystReport], flags: dict) -> dict:
    base = (
        f"종목 {ticker} 트레이더 결정: {json.dumps(trader_decision, ensure_ascii=False)}\n"
        + (f"애널리스트 리포트:\n{_reports_text(reports)}\n" if reports else "")
        + flags_text(flags)
    )
    transcript = []
    for speaker, role in PERSPECTIVES:
        prompt = (role + "\n\n" + base +
                  ("\n앞선 위원 의견:\n" + "\n".join(
                      f"[{t['speaker']}] {t['content']}" for t in transcript)
                   if transcript else ""))
        content = llm.call(prompt, model=llm.MODEL_REASONING,
                           max_tokens=768, run_id=run_id)
        transcript.append({"speaker": speaker, "round": 1, "content": content})
        events.save_debate(run_id, ticker, "risk", speaker, 1, content)

    judge_prompt = (
        "당신은 리스크 매니저입니다. 세 위원의 의견을 종합해 트레이더 결정을 "
        "승인하거나 조정하세요. 수량은 줄일 수만 있고 늘릴 수 없습니다.\n\n"
        + base + "\n위원 의견:\n"
        + "\n".join(f"[{t['speaker']}] {t['content']}" for t in transcript)
        + f"\n\n판정을 {JUDGE_SCHEMA} JSON으로."
    )
    result = dict(trader_decision)               # 기본: 트레이더 결정 유지
    result["risk_adjustment"] = "판정 실패 — 트레이더 결정 유지"
    try:
        verdict = llm.call_json(judge_prompt, model=llm.MODEL_REASONING,
                                run_id=run_id)
        # 방향 반전 금지: HOLD로 낮추는 것만 허용, 원래 방향(BUY/SELL)은 유지
        action = verdict.get("action", trader_decision["action"])
        if action == "HOLD":
            result["action"] = "HOLD"
        else:
            result["action"] = trader_decision["action"]
        try:
            qty = max(0, int(verdict.get("quantity", trader_decision["quantity"])))
        except (TypeError, ValueError):
            qty = trader_decision["quantity"]
        result["quantity"] = min(qty, trader_decision["quantity"])  # 확대 금지
        if result["action"] == "HOLD":
            result["quantity"] = 0
        result["risk_adjustment"] = str(verdict.get("risk_adjustment", ""))[:500]
        try:
            result["confidence"] = int(verdict.get(
                "confidence", trader_decision["confidence"]) or 0)
        except (TypeError, ValueError):
            result["confidence"] = trader_decision["confidence"]
    except llm.LLMJsonError:
        pass
    result["transcript"] = transcript
    events.save_debate(run_id, ticker, "risk", "manager", 1,
                       f"{result['action']} {result['quantity']}주 — "
                       f"{result['risk_adjustment']}")
    return result
