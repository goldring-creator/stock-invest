"""에이전트팀 5단계 파이프라인 결선 — scheduler --phase team의 진입점."""
import sys
from datetime import date
from pathlib import Path
from typing import List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).parent.parent))

from team import llm, events, scout, research, trader, risk
from team import fund_manager, exit_policy
from team.analysts import fundamental, sentiment, news, technical
from team.analysts.base import AnalystReport
from team.universe import get_universe

ANALYSTS = (("fundamental", fundamental), ("sentiment", sentiment),
            ("news", news), ("technical", technical))
MIN_OK_ANALYSTS = 3            # 4명 중 2명 이상 실패(=성공 2 이하) 시 스킵


def _get_holdings_and_portfolio() -> Tuple[List[str], dict]:
    """KIS 잔고 조회 → (보유 티커 목록, 포트폴리오 상태).

    kis_trader.KisTrader.get_balance()의 실제 반환 스키마:
    {"cash": int, "total_eval": int, "total_pnl": int,
     "holdings": [ {"ticker","name","quantity","avg_price","current_price",
                    "eval_amount","pnl","pnl_rate"}, ... ]}
    """
    from kis_trader import KisTrader
    trader_cli = KisTrader(dry_run=True)
    bal = trader_cli.get_balance()
    positions = {}
    for p in bal.get("holdings", []):
        positions[p["ticker"]] = {"qty": p["quantity"],
                                  "value": p["eval_amount"]}
    cash = bal.get("cash", 0)
    total = cash + sum(p["value"] for p in positions.values())
    return list(positions.keys()), {"cash": cash, "positions": positions,
                                    "total_value": max(1, total)}


def _get_price(ticker: str) -> int:
    from kis_client import KisClient
    return int(KisClient().get_stock_price(ticker)["price"])


def _get_flags(ticker: str) -> dict:
    for u in get_universe():
        if u["ticker"] == ticker:
            return {"limit_up_count_60d": u["limit_up_count_60d"],
                    "volatility_pct": u["volatility_pct"],
                    "momentum_state": u["momentum_state"]}
    return {"limit_up_count_60d": 0, "volatility_pct": 50.0,
            "momentum_state": "range"}


def run_cycle(dry_run: bool = True) -> dict:
    run_date = date.today().strftime("%Y%m%d")
    out = {"run_date": run_date, "results": [], "watch_signals": [],
           "skipped": [], "errors": []}
    try:
        holdings, portfolio = _get_holdings_and_portfolio()
    except Exception as e:
        out["errors"].append(f"잔고 조회 실패: {e}")
        return out

    sel = scout.select_candidates(holdings=holdings)
    out["watch_signals"] = sel["watch_signals"]

    for ticker in sel["candidates"]:
        run_id = f"{run_date}-{ticker}"
        try:
            events.emit(run_id, ticker, "stage_start", {"stage": "analysts"})
            flags = _get_flags(ticker)
            reports: List[AnalystReport] = []
            for name, mod in ANALYSTS:
                r = mod.analyze(ticker, flags)
                events.save_decision(run_id, ticker, f"analyst_{name}", r.to_dict())
                reports.append(r)
            ok = sum(1 for r in reports if r.summary != "분석 실패")
            if ok < MIN_OK_ANALYSTS:
                out["skipped"].append({"ticker": ticker,
                                       "reason": f"애널리스트 {4 - ok}명 실패"})
                continue

            events.emit(run_id, ticker, "stage_start", {"stage": "research"})
            res = research.run_debate(run_id, ticker, reports)

            events.emit(run_id, ticker, "stage_start", {"stage": "trader"})
            price = _get_price(ticker)
            td = trader.decide(run_id, ticker, reports, res, portfolio, price)

            events.emit(run_id, ticker, "stage_start", {"stage": "risk"})
            rd = risk.review(run_id, ticker, td, reports, flags)

            events.emit(run_id, ticker, "stage_start", {"stage": "fund_manager"})
            fundamental_report = next(
                (r for r in reports if r.analyst == "fundamental"), None)
            guardian = (
                fundamental_report.raw_metrics.get("guardian_decision")
                if fundamental_report else None) or "REJECT"
            final = fund_manager.finalize(run_id, ticker, rd, guardian,
                                          portfolio, price)
            final["flags"] = flags
            final["research_summary"] = {
                "winner": res["winner"], "thesis": res["thesis"],
                "confidence": res["confidence"]}
            final["analyst_scores"] = {r.analyst: r.score for r in reports}
            final["run_id"] = run_id

            if ticker in holdings:
                final["exit_update"] = exit_policy.propose_update(
                    ticker, flags["momentum_state"], res["confidence"])
            out["results"].append(final)
        except llm.BudgetExceeded as e:
            out["errors"].append(f"{ticker}: {e} — 파이프라인 중단")
            break
        except Exception as e:
            out["errors"].append(f"{ticker}: {type(e).__name__} {e}")
            events.emit(run_id, ticker, "error", {"error": str(e)})
    return out
