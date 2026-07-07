"""포지션별 동적 익절/손절 정책 (설계 4.5). sell 단계가 check_triggers를 참조."""
import sys
from datetime import date
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

from database import get_conn

BASE_TARGET = 15.0
BASE_STOP = -8.0
MAX_STOP = -12.0
UPTREND_TARGET = 25.0
TRAIL_MIN_DROP = 0.05          # 고점 대비 최소 5%
CONFIDENCE_MIN = 70


def _atr14(ticker: str) -> Optional[float]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT high, low, close FROM daily_price WHERE ticker=? "
            "ORDER BY date DESC LIMIT 15", (ticker,)).fetchall()
    if len(rows) < 15:
        return None
    trs = []
    for i in range(14):
        h, l = rows[i]["high"], rows[i]["low"]
        pc = rows[i + 1]["close"]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    return sum(trs) / 14


def init_policy(ticker: str, entry_price: float, volatility_pct: float) -> dict:
    stop = max(MAX_STOP, BASE_STOP - (volatility_pct / 100.0) * 4.0)
    policy = {"ticker": ticker, "entry_date": date.today().isoformat(),
              "entry_price": entry_price, "target_pct": BASE_TARGET,
              "stop_pct": round(stop, 1), "trailing": 0, "trailing_high": None}
    with get_conn() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO position_exit_policy "
            "(ticker, entry_date, entry_price, target_pct, stop_pct, trailing, "
            "trailing_high, updated_reason) VALUES (?,?,?,?,?,?,?, '신규 진입')",
            (ticker, policy["entry_date"], entry_price, policy["target_pct"],
             policy["stop_pct"], 0, None))
    return policy


def propose_update(ticker: str, momentum_state: str,
                   team_confidence: int) -> Optional[dict]:
    if momentum_state != "uptrend" or team_confidence < CONFIDENCE_MIN:
        return None
    with get_conn() as conn:
        row = conn.execute("SELECT trailing FROM position_exit_policy "
                           "WHERE ticker=?", (ticker,)).fetchone()
    if row is None:
        return None
    return {"trailing": 1, "target_pct": UPTREND_TARGET,
            "reason": (f"우상향 모멘텀 + 팀 확신 {team_confidence}% — "
                       f"목표 {UPTREND_TARGET:.0f}% 상향, 트레일링 전환")}


def apply_update(ticker: str, update: dict) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE position_exit_policy SET trailing=?, target_pct=?, "
            "updated_at=datetime('now','localtime'), updated_reason=? "
            "WHERE ticker=?",
            (update["trailing"], update["target_pct"], update["reason"], ticker))


def remove_policy(ticker: str) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM position_exit_policy WHERE ticker=?", (ticker,))


def check_triggers(prices: dict) -> List[dict]:
    hits = []
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM position_exit_policy").fetchall()
    for row in rows:
        t = row["ticker"]
        price = prices.get(t)
        if not price or not row["entry_price"]:
            continue
        chg = (price - row["entry_price"]) / row["entry_price"] * 100
        if row["trailing"]:
            high = max(row["trailing_high"] or price, price)
            with get_conn() as conn:
                conn.execute("UPDATE position_exit_policy SET trailing_high=? "
                             "WHERE ticker=?", (high, t))
            atr = _atr14(t)
            drop_pct = max(TRAIL_MIN_DROP, (atr * 2 / price) if atr else 0)
            if price <= high * (1 - drop_pct):
                hits.append({"ticker": t, "trigger": "trailing_stop",
                             "detail": f"고점 {high:,.0f} 대비 "
                                       f"{(1 - price / high) * 100:.1f}% 하락"})
        else:
            if chg >= row["target_pct"]:
                hits.append({"ticker": t, "trigger": "target",
                             "detail": f"수익률 {chg:+.1f}% >= 목표 {row['target_pct']}%"})
            elif chg <= row["stop_pct"]:
                hits.append({"ticker": t, "trigger": "stop",
                             "detail": f"수익률 {chg:+.1f}% <= 손절 {row['stop_pct']}%"})
    return hits
