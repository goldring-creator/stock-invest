import database
from team import scout


def _seed_universe(tickers_tradable, tickers_watch=()):
    with database.get_conn() as conn:
        rank = 1
        for t in tickers_tradable:
            conn.execute(
                "INSERT INTO universe (snapshot_date, ticker, name, sector, "
                "market_cap_rank, tradable, momentum_state) VALUES "
                "('2026-07-01', ?, ?, '기타', ?, 1, 'range')", (t, "종목" + t, rank))
            rank += 1
        for t in tickers_watch:
            conn.execute(
                "INSERT INTO universe (snapshot_date, ticker, name, sector, "
                "market_cap_rank, tradable, momentum_state) VALUES "
                "('2026-07-01', ?, ?, '기타', 40, 0, 'range')",
                (t, "관찰" + t))


def _stub(monkeypatch, news_map=None, scores=None):
    monkeypatch.setattr(scout, "_rule_scores",
                        lambda tickers: scores or {t: 50.0 for t in tickers})
    monkeypatch.setattr(scout, "_news_scan",
                        lambda uni: news_map or {})


def test_holdings_always_included(tmp_db, monkeypatch):
    _seed_universe(["005930", "000660", "012450", "005380", "035420"])
    _stub(monkeypatch, scores={"005930": 10, "000660": 20, "012450": 30,
                               "005380": 90, "035420": 80})
    result = scout.select_candidates(holdings=["005930"], max_n=3)
    assert "005930" in result["candidates"]


def test_quiet_day_shrinks_to_three(tmp_db, monkeypatch):
    _seed_universe(["005930", "000660", "012450", "005380", "035420"])
    _stub(monkeypatch, news_map={})  # 뉴스 신호 없음 = 조용한 날
    result = scout.select_candidates(holdings=[], max_n=5)
    assert result["quiet_day"] is True
    assert len(result["candidates"]) <= 3


def test_watch_rank_not_in_candidates(tmp_db, monkeypatch):
    _seed_universe(["005930"], tickers_watch=["247540"])
    _stub(monkeypatch, news_map={"247540": "이차전지 급등 뉴스"})
    result = scout.select_candidates(holdings=[], max_n=5)
    assert "247540" not in result["candidates"]
    assert any(w["ticker"] == "247540" for w in result["watch_signals"])
