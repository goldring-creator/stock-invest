"""에이전트팀 실시간 대시보드 서버 — stdlib만 사용, DB 읽기 전용."""
import argparse
import json
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).parent
DB = ROOT.parent / "08_데이터" / "stock.db"
sys.path.insert(0, str(ROOT.parent / "07_코드"))

# 보유종목 패널이 없을 때 보여줄 데모 감시종목 (국내 워치리스트 3종)
DEMO_WATCHLIST = [
    {"ticker": "005930", "name": "삼성전자"},
    {"ticker": "000660", "name": "SK하이닉스"},
    {"ticker": "012450", "name": "한화에어로스페이스"},
]

KST = timezone(timedelta(hours=9))


def _is_market_open_kst() -> bool:
    now = datetime.now(KST)
    if now.weekday() >= 5:  # 토·일
        return False
    minutes = now.hour * 60 + now.minute
    return (9 * 60) <= minutes <= (15 * 60 + 30)


def _q(sql, params=()):
    conn = sqlite3.connect(str(DB))
    conn.row_factory = sqlite3.Row
    rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    conn.close()
    return rows


def _fetch_held_prices() -> dict:
    """보유 종목 실시간 시세 조회. 보유가 없으면 데모 워치리스트로 대체.
    DB 쓰기 없음 — 조회 전용."""
    market_open = _is_market_open_kst()
    holdings = []
    try:
        from kis_trader import KisTrader
        balance = KisTrader(dry_run=True).get_balance()
        holdings = balance.get("holdings", []) or []
    except Exception:
        holdings = []

    demo = False
    targets = holdings
    if not targets:
        demo = True
        targets = [{"ticker": w["ticker"], "name": w["name"],
                    "quantity": 0, "pnl_rate": 0.0} for w in DEMO_WATCHLIST]

    held = []
    ok_count = 0
    try:
        from kis_client import KisClient
        client = KisClient()
        for t in targets:
            ticker = t.get("ticker")
            if not ticker:
                continue
            try:
                q = client.get_stock_price(ticker)
                held.append({
                    "ticker": ticker,
                    "name": q.get("name") or t.get("name", ticker),
                    "price": q.get("price", 0),
                    "change_rate": q.get("change_rate", 0.0),
                    "quantity": t.get("quantity", 0),
                    "pnl_rate": t.get("pnl_rate", 0.0),
                })
                ok_count += 1
            except Exception:
                # 개별 종목 조회 실패는 건너뜀
                continue
    except Exception:
        market_open = False

    if ok_count == 0:
        market_open = False

    return {"held": held, "market_open": market_open, "demo": demo}


class Handler(SimpleHTTPRequestHandler):
    def _json(self, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        qs = parse_qs(url.query)
        if url.path == "/":
            self.path = "/index.html"
            return SimpleHTTPRequestHandler.do_GET(self)
        if url.path == "/events":
            after = int(qs.get("after", ["0"])[0])
            rows = _q("SELECT * FROM pipeline_event WHERE id > ? "
                      "ORDER BY id LIMIT 200", (after,))
            last = rows[-1]["id"] if rows else after
            return self._json({"events": rows, "last_id": last})
        if url.path == "/replay":
            rid = qs.get("run_id", [""])[0]
            rows = _q("SELECT * FROM pipeline_event WHERE run_id = ? "
                      "ORDER BY id", (rid,))
            return self._json({"events": rows})
        if url.path == "/held_prices":
            try:
                data = _fetch_held_prices()
            except Exception:
                data = {"held": [], "market_open": False, "demo": False}
            return self._json(data)
        if url.path == "/summary":
            runs = _q("SELECT DISTINCT run_id FROM pipeline_event "
                      "WHERE run_id IS NOT NULL ORDER BY run_id DESC LIMIT 30")
            prices = _q(
                "SELECT p.ticker, p.close, p.date FROM daily_price p "
                "JOIN (SELECT ticker, MAX(date) d FROM daily_price GROUP BY ticker) m "
                "ON p.ticker = m.ticker AND p.date = m.d LIMIT 30")
            balance = {}
            try:
                from kis_trader import KisTrader
                balance = KisTrader(dry_run=True).get_balance()
            except Exception:
                pass
            return self._json({"runs": [r["run_id"] for r in runs],
                               "tickers": prices, "balance": balance})
        return SimpleHTTPRequestHandler.do_GET(self)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8787)
    args = ap.parse_args()
    import os
    os.chdir(str(ROOT))
    print(f"대시보드: http://localhost:{args.port}")
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
