import database
from team.analysts import sentiment, news, technical

LLM_OK = {"stance": "BULLISH", "score": 72, "summary": "긍정적",
          "evidence": ["e1"], "risks": ["r1"]}


def _seed_prices(ticker="005930", n=80, base=70000, step=100):
    """우상향 가격 시계열 시드."""
    with database.get_conn() as conn:
        for i in range(n):
            conn.execute(
                "INSERT INTO daily_price (ticker, date, open, high, low, close, volume) "
                "VALUES (?, date('now', ?), ?, ?, ?, ?, 1000000)",
                (ticker, f"-{n - i} days", base + i * step, base + i * step + 200,
                 base + i * step - 200, base + i * step, ))


def _seed_news(ticker="005930"):
    with database.get_conn() as conn:
        conn.execute(
            "INSERT INTO news_sentiment (ticker, date, title, score) "
            "VALUES (?, date('now'), 'HBM 수요 급증', 0.8)", (ticker,))


def test_sentiment_uses_llm(tmp_db, monkeypatch):
    _seed_news()
    monkeypatch.setattr(sentiment.llm, "call_json", lambda *a, **k: LLM_OK)
    r = sentiment.analyze("005930", flags={"volatility_pct": 85})
    assert r.analyst == "sentiment" and r.stance == "BULLISH" and r.score == 72


def test_sentiment_no_news_is_neutral(tmp_db, monkeypatch):
    r = sentiment.analyze("000660", flags={})
    assert r.stance == "NEUTRAL"


def test_news_analyst(tmp_db, monkeypatch):
    _seed_news()
    monkeypatch.setattr(news.llm, "call_json", lambda *a, **k: LLM_OK)
    r = news.analyze("005930", flags={})
    assert r.analyst == "news" and r.score == 72


def test_technical_computes_indicators(tmp_db, monkeypatch):
    _seed_prices()
    captured = {}

    def fake_llm(prompt, **k):
        captured["prompt"] = prompt
        return LLM_OK
    monkeypatch.setattr(technical.llm, "call_json", fake_llm)
    r = technical.analyze("005930", flags={"limit_up_count_60d": 1})
    assert r.analyst == "technical"
    assert "RSI" in captured["prompt"]          # 지표가 프롬프트에 포함
    assert "상한가" in captured["prompt"]        # 플래그 주입 확인
    assert "rsi14" in r.raw_metrics


def test_technical_llm_failure_neutral(tmp_db, monkeypatch):
    _seed_prices()
    def boom(*a, **k):
        raise RuntimeError("LLM down")
    monkeypatch.setattr(technical.llm, "call_json", boom)
    r = technical.analyze("005930", flags={})
    assert r.stance == "NEUTRAL" and r.summary == "분석 실패"
