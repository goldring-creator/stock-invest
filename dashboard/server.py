"""에이전트팀 실시간 대시보드 서버 — stdlib만 사용, DB 읽기 전용."""
import argparse
import json
import sqlite3
import sys
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).parent
DB = ROOT.parent / "08_데이터" / "stock.db"
sys.path.insert(0, str(ROOT.parent / "07_코드"))


def _q(sql, params=()):
    conn = sqlite3.connect(str(DB))
    conn.row_factory = sqlite3.Row
    rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    conn.close()
    return rows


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
