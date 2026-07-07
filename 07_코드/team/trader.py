"""트레이더 — 리포트+토론 결과를 종합해 주문 초안을 만든다. 수량은 코드로 캡."""
import sys
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).parent.parent))

from team import llm, events
from team.analysts.base import AnalystReport
from team.research import _reports_text

MAX_ORDER_KRW = 500_000        # 건당 한도 (kis_trader와 동일)

SCHEMA = ('{"action": "BUY|SELL|HOLD", "quantity": 정수, '
          '"rationale": "결정 근거", "confidence": 0-100}')


def decide(run_id: str, ticker: str, reports: List[AnalystReport],
           research_result: dict, portfolio: dict, price: int) -> dict:
    held_qty = portfolio.get("positions", {}).get(ticker, {}).get("qty", 0)
    prompt = (
        f"당신은 트레이더입니다. 종목 {ticker} (현재가 {price:,}원)에 대해 "
        "매수/매도/보유를 결정하세요.\n\n"
        f"[애널리스트 리포트]\n{_reports_text(reports)}\n\n"
        f"[리서치팀 결론] {research_result['winner']} 승 "
        f"(확신 {research_result['confidence']}%) — {research_result['thesis']}\n\n"
        f"[포트폴리오] 현금 {portfolio.get('cash', 0):,}원 / "
        f"이 종목 보유 {held_qty}주\n"
        f"[제약] 건당 최대 {MAX_ORDER_KRW:,}원\n\n"
        f"결정을 {SCHEMA} JSON으로."
    )
    try:
        raw = llm.call_json(prompt, model=llm.MODEL_REASONING, run_id=run_id)
    except llm.LLMJsonError:
        raw = {}

    action = raw.get("action", "HOLD")
    if action not in ("BUY", "SELL", "HOLD"):
        action = "HOLD"
    try:
        qty = max(0, int(raw.get("quantity", 0)))
    except (TypeError, ValueError):
        qty = 0

    if action == "BUY" and price <= 0:
        action = "HOLD"
        qty = 0

    if action == "BUY" and price > 0:
        cap_order = MAX_ORDER_KRW // price
        cap_cash = portfolio.get("cash", 0) // price
        qty = min(qty, cap_order, cap_cash)
        if qty == 0:
            action = "HOLD"
    elif action == "SELL":
        qty = min(qty, held_qty)
        if qty == 0:
            action = "HOLD"
    if action == "HOLD":
        qty = 0

    try:
        confidence = int(raw.get("confidence", 0) or 0)
    except (TypeError, ValueError):
        confidence = 0

    decision = {
        "action": action, "ticker": ticker, "quantity": qty,
        "order_type": "MARKET",
        "rationale": str(raw.get("rationale", "판단 실패 — 보유"))[:1000],
        "confidence": confidence,
    }
    events.save_decision(run_id, ticker, "trader", decision)
    return decision
