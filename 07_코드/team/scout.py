"""
일일 스카우트 — 유니버스에서 오늘의 풀 분석 후보를 선별한다 (저비용: 룰 + Haiku 1회).
보유 종목은 항상 포함. 관찰 전용(31~50위) 신호는 watch_signals로만 보고.
"""
import sys
import json
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

from database import get_conn
from team import llm
from team.universe import get_universe

MAX_CANDIDATES = 5
QUIET_DAY_MAX = 3


def _rule_scores(tickers: List[str]) -> dict:
    """룰 기반 점수: 5일 수익률(모멘텀) + 거래량 변화 + 뉴스 감성 평균."""
    scores = {}
    with get_conn() as conn:
        for t in tickers:
            rows = conn.execute(
                "SELECT close, volume FROM daily_price WHERE ticker=? "
                "ORDER BY date DESC LIMIT 20", (t,)).fetchall()
            senti = conn.execute(
                "SELECT AVG(score) FROM news_sentiment WHERE ticker=? "
                "AND date >= date('now', '-3 days')", (t,)).fetchone()[0]
            score = 50.0
            if len(rows) >= 6:
                ret5 = (rows[0]["close"] - rows[5]["close"]) / rows[5]["close"]
                score += max(-20, min(20, ret5 * 200))          # ±10% → ±20점
                vol_recent = sum(r["volume"] for r in rows[:5]) / 5
                vol_base = sum(r["volume"] for r in rows[5:]) / max(1, len(rows) - 5)
                if vol_base > 0 and vol_recent / vol_base > 1.5:
                    score += 10
            if senti is not None:
                score += senti * 15                              # -1~1 → ±15점
            scores[t] = round(score, 1)
    return scores


def _news_scan(uni: List[dict]) -> dict:
    """Haiku 1회 — 최근 24시간 수집 뉴스에서 정세 반응 종목 식별. {ticker: 사유}."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT ticker, title FROM news_sentiment "
            "WHERE created_at >= datetime('now', '-1 day') LIMIT 100").fetchall()
    if not rows:
        return {}
    names = {u["ticker"]: u["name"] for u in uni}
    headlines = "\n".join(f"[{names.get(r['ticker'], r['ticker'])}] {r['title']}"
                          for r in rows)
    tickers_json = json.dumps(names, ensure_ascii=False)
    prompt = (
        "다음은 오늘 수집된 한국 주식 뉴스 헤드라인입니다.\n" + headlines +
        "\n\n종목 코드 매핑: " + tickers_json +
        '\n\n국내외 시장·정세 이슈로 주가가 반응할 가능성이 높은 종목만 골라 '
        '{"005930": "반응 사유 한 줄", ...} JSON으로 답하세요. 없으면 {}.'
    )
    try:
        return llm.call_json(prompt, model=llm.MODEL_LIGHT, max_tokens=1024)
    except Exception:
        return {}


def select_candidates(holdings: Optional[List[str]] = None,
                      max_n: int = MAX_CANDIDATES) -> dict:
    holdings = holdings or []
    uni_all = get_universe(tradable_only=False)
    tradable = [u for u in uni_all if u["tradable"] == 1]
    watch = [u for u in uni_all if u["tradable"] == 0]

    news_map = _news_scan(uni_all)
    quiet_day = len(news_map) == 0
    limit = QUIET_DAY_MAX if quiet_day else max_n

    scores = _rule_scores([u["ticker"] for u in tradable])
    for t in news_map:
        if t in scores:
            scores[t] += 20                                      # 뉴스 신호 가산

    ranked = sorted(tradable, key=lambda u: scores.get(u["ticker"], 0), reverse=True)
    candidates = []
    for h in holdings:                                           # 보유 종목 최우선
        if h not in candidates:
            candidates.append(h)
    for u in ranked:
        if len([c for c in candidates if c not in holdings]) >= limit:
            break
        if u["ticker"] not in candidates:
            candidates.append(u["ticker"])

    reasons = {}
    for c in candidates:
        parts = []
        if c in holdings:
            parts.append("보유 중 — 매도 정책 재평가")
        if c in news_map:
            parts.append(news_map[c])
        parts.append(f"룰 점수 {scores.get(c, 0)}")
        reasons[c] = " / ".join(parts)

    watch_signals = [
        {"ticker": u["ticker"], "name": u["name"], "reason": news_map[u["ticker"]]}
        for u in watch if u["ticker"] in news_map
    ]
    return {"candidates": candidates, "watch_signals": watch_signals,
            "reasons": reasons, "quiet_day": quiet_day}
