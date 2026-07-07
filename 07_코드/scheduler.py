"""
AI 주식 자동화 스케줄러 (오케스트레이터)

실행 방법:
  python3 scheduler.py --phase=collect   # 데이터 수집
  python3 scheduler.py --phase=prepare   # 버핏 분석용 데이터 준비 → company_data.json
  python3 scheduler.py --phase=execute   # guardian_decisions.json 읽어 VTS 주문
  python3 scheduler.py --phase=report    # 일별 리포트 + 텔레그램

원격 에이전트 실행 순서:
  1. collect  → DB에 최신 시세/재무/뉴스 저장
  2. prepare  → company_data.json 생성
  3. [Claude가 company_data.json 읽고 버핏 분석 → guardian_decisions.json 작성]
  4. execute  → guardian_decisions.json 읽어 VTS 주문
  5. report   → 텔레그램 일별 요약
"""
import sys
import argparse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from database import init_db
from notifier import notify_error
from datetime import date
import traceback


def phase_collect():
    print("\n[scheduler] ▶ Phase: COLLECT")
    from agents.data_agent import run as data_run
    return data_run()


def phase_prepare():
    print("\n[scheduler] ▶ Phase: PREPARE (버핏 분석용 데이터 준비)")
    import prepare_for_guardian
    prepare_for_guardian.main()


def phase_execute():
    print("\n[scheduler] ▶ Phase: EXECUTE (VTS 주문)")
    import execute_trades
    execute_trades.main()


def phase_sell(market: str = "KR"):
    print(f"\n[scheduler] ▶ Phase: SELL ({market})")
    from agents.sell_agent import run as sell_run
    return sell_run(market)


def phase_us_prepare():
    print("\n[scheduler] ▶ Phase: US_PREPARE (미국주식 분석용 데이터 준비)")
    import prepare_us_for_guardian
    prepare_us_for_guardian.main()


def phase_us_execute():
    print("\n[scheduler] ▶ Phase: US_EXECUTE (미국주식 VTS 주문)")
    from agents.us_trading_agent import run as us_run
    return us_run(dry_run=False)


def phase_report():
    print("\n[scheduler] ▶ Phase: REPORT")
    from agents.report_agent import run as report_run
    return report_run()


def phase_universe():
    """월 1회 — 유니버스 갱신."""
    from team.universe import refresh_universe
    rows = refresh_universe()
    tradable = sum(1 for r in rows if r["tradable"])
    print(f"[universe] {len(rows)}종목 갱신 (매수 가능 {tradable})")


def phase_team(dry_run: bool = True):
    """야간 — 에이전트팀 5단계 파이프라인. 결과는 JSON 파일로 approve에 전달."""
    import json
    from pathlib import Path
    from team.orchestrator import run_cycle
    out = run_cycle(dry_run=dry_run)
    result_path = Path(__file__).parent.parent / "08_데이터" / "team_decisions.json"
    result_path.write_text(json.dumps(out, ensure_ascii=False, indent=2),
                           encoding="utf-8")
    print(f"[team] 결정 {len(out['results'])}건 / 스킵 {len(out['skipped'])}건 "
          f"/ 오류 {len(out['errors'])}건 → {result_path}")
    for e in out["errors"]:
        print(f"  [오류] {e}")


def phase_approve():
    """아침 — 텔레그램 승인 발송 + 폴링 + 승인 시 주문 실행."""
    import json
    from pathlib import Path
    from team import approval, exit_policy
    from notifier import notify

    result_path = Path(__file__).parent.parent / "08_데이터" / "team_decisions.json"
    if not result_path.exists():
        print("[approve] team_decisions.json 없음 — phase team 먼저 실행")
        return
    out = json.loads(result_path.read_text(encoding="utf-8"))

    def execute(result):
        from kis_trader import KisTrader
        trader_cli = KisTrader(dry_run=False)
        t, qty = result["ticker"], result["quantity"]
        if result["action"] == "BUY":
            order_id = trader_cli.buy_market(t, qty)
            if order_id:
                vol = result.get("flags", {}).get("volatility_pct", 50.0)
                from kis_client import KisClient
                price = KisClient().get_stock_price(t)["price"]
                exit_policy.init_policy(t, price, vol)
        elif result["action"] == "SELL":
            order_id = trader_cli.sell_market(t, qty)
            if order_id:
                exit_policy.remove_policy(t)
        upd = result.get("exit_update")
        if upd:
            exit_policy.apply_update(t, upd)
        notify(f"주문 실행: {result['action']} {t} {qty}주")

    pending = {}
    for r in out["results"]:
        if r["action"] == "HOLD" and not r.get("exit_update"):
            notify(approval.format_decision_message(r))     # 정보만
            continue
        if approval.send_approval_request(r) is not None:
            pending[r["run_id"]] = r
    for w in out.get("watch_signals", []):
        notify(f"👀 유니버스 밖 신호: {w['name']} ({w['ticker']}) — {w['reason']}")
    if pending:
        status = approval.poll_approvals(pending, execute_fn=execute)
        print(f"[approve] {status}")
    else:
        print("[approve] 승인 대기 건 없음")


def main():
    parser = argparse.ArgumentParser(description="AI 주식 자동화 스케줄러")
    parser.add_argument("--phase",
                        choices=["collect", "prepare", "execute", "report",
                                 "sell", "us_prepare", "us_execute",
                                 "universe", "team", "approve"],
                        required=True)
    parser.add_argument("--market", default="KR",
                        choices=["KR", "US", "ALL"],
                        help="sell phase에서 대상 시장 지정")
    parser.add_argument("--dry-run", action="store_true", default=True,
                        help="team phase 실주문 대신 시뮬레이션 (기본값)")
    parser.add_argument("--live", dest="dry_run", action="store_false",
                        help="team phase 실주문 모드")
    args = parser.parse_args()

    init_db()
    print(f"\n{'='*55}")
    print(f"  AI 주식 자동화 — {args.phase.upper()}  {date.today().isoformat()}")
    print(f"{'='*55}")

    try:
        if args.phase == "collect":
            phase_collect()
        elif args.phase == "prepare":
            phase_prepare()
        elif args.phase == "execute":
            phase_execute()
        elif args.phase == "sell":
            phase_sell(args.market)
        elif args.phase == "us_prepare":
            phase_us_prepare()
        elif args.phase == "us_execute":
            phase_us_execute()
        elif args.phase == "report":
            phase_report()
        elif args.phase == "universe":
            phase_universe()
        elif args.phase == "team":
            phase_team(dry_run=getattr(args, "dry_run", True))
        elif args.phase == "approve":
            phase_approve()
        print(f"\n[scheduler] 완료\n")
    except Exception as e:
        err = traceback.format_exc()
        print(f"[scheduler] ❌ 오류:\n{err}")
        notify_error("Scheduler", f"{args.phase} 오류:\n{str(e)[:300]}")
        sys.exit(1)


if __name__ == "__main__":
    main()
