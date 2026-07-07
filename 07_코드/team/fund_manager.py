"""펀드매니저 — 최종 결정. LLM 없이 순수 규칙으로 철칙을 강제한다 (설계 4.5)."""
import sys
import math
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

from database import get_conn
from team import events

MAX_POSITIONS = 6
MAX_WEIGHT_PCT = 20.0
SECTOR_CAP_PCT = 40.0
MIN_CASH_PCT = 10.0
MAX_ORDER_KRW = 500_000


def _sector_of(ticker: str) -> str:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT sector FROM universe WHERE ticker=? "
            "ORDER BY snapshot_date DESC LIMIT 1", (ticker,)).fetchone()
    return row["sector"] if row else "기타"


def _macro_multiplier() -> float:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT multiplier FROM macro_context ORDER BY date DESC LIMIT 1"
        ).fetchone()
    return float(row["multiplier"]) if row and row["multiplier"] else 1.0


def finalize(run_id: str, ticker: str, risk_result: dict,
             guardian_decision: str, portfolio: dict, price: int) -> dict:
    d = {k: v for k, v in risk_result.items() if k != "transcript"}
    d.update({"vetoed": False, "veto_reason": None, "constraints_applied": []})
    positions = portfolio.get("positions", {})
    total = max(1, portfolio.get("total_value", 1))
    cash = portfolio.get("cash", 0)

    if d["action"] == "BUY":
        # 1. 버핏 거부권
        if guardian_decision == "REJECT":
            d.update(action="HOLD", quantity=0, vetoed=True,
                     veto_reason="버핏 거부권 — 가디언 REJECT 종목 매수 차단")
            d["constraints_applied"].append("버핏 거부권")

    if d["action"] == "BUY":
        # 2. 최대 종목 수
        if ticker not in positions and len(positions) >= MAX_POSITIONS:
            d.update(action="HOLD", quantity=0)
            d["constraints_applied"].append(f"최대 {MAX_POSITIONS}종목 한도")

    if d["action"] == "BUY":
        # 4. 섹터 집중 (선차단 — 이미 초과 상태면 매수 불가)
        sector = _sector_of(ticker)
        sector_value = sum(
            p["value"] for t, p in positions.items() if _sector_of(t) == sector)
        if (sector_value + d["quantity"] * price) / total * 100 > SECTOR_CAP_PCT:
            d.update(action="HOLD", quantity=0)
            d["constraints_applied"].append(f"섹터 {SECTOR_CAP_PCT:.0f}% 한도({sector})")

    if d["action"] == "BUY":
        # 3. 종목당 비중 20% — 수량 축소
        held_value = positions.get(ticker, {}).get("value", 0)
        room = total * MAX_WEIGHT_PCT / 100 - held_value
        cap_weight = max(0, int(room // price))
        if cap_weight < d["quantity"]:
            d["quantity"] = cap_weight
            d["constraints_applied"].append(f"종목당 {MAX_WEIGHT_PCT:.0f}% 한도로 축소")
        # 5. 현금 10% — 수량 축소
        spendable = cash - total * MIN_CASH_PCT / 100
        cap_cash = max(0, int(spendable // price))
        if cap_cash < d["quantity"]:
            d["quantity"] = cap_cash
            d["constraints_applied"].append(f"현금 {MIN_CASH_PCT:.0f}% 유지로 축소")
        # 6-1. 건당 50만원 한도 — 이중 방어 (설계 4.5, risk 팀의 방향 반전 방지와 별개)
        if price <= 0:
            d.update(action="HOLD", quantity=0)
        else:
            cap_order = MAX_ORDER_KRW // price
            if cap_order < d["quantity"]:
                d["quantity"] = cap_order
                d["constraints_applied"].append("건당 50만원 한도로 축소")
    if d["action"] == "BUY":
        # 6. 매크로 배율
        mult = _macro_multiplier()
        if mult < 1.0:
            d["quantity"] = math.floor(d["quantity"] * mult)
            d["constraints_applied"].append(f"매크로 배율 ×{mult}")
        if d["quantity"] <= 0:
            d.update(action="HOLD", quantity=0)

    if d["action"] == "SELL":
        held = positions.get(ticker, {}).get("qty", 0)
        if d["quantity"] > held:
            d["quantity"] = held
            d["constraints_applied"].append("SELL 보유수량 한도로 축소")
        if d["quantity"] <= 0:
            d.update(action="HOLD", quantity=0)
            d["constraints_applied"].append("미보유 종목 SELL 차단")

    events.save_decision(run_id, ticker, "fund_manager", d)
    return d
