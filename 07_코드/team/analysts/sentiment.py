"""센티먼트 애널리스트 — 뉴스 감성 데이터의 LLM 해석."""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from database import get_conn
from team import llm
from team.analysts.base import (AnalystReport, failed_report,
                                report_from_llm, flags_text)

SCHEMA_HINT = ('{"stance": "BULLISH|NEUTRAL|BEARISH", "score": 0-100, '
               '"summary": "3문장 이내", "evidence": ["근거"], "risks": ["리스크"]}')


def analyze(ticker: str, flags: dict) -> AnalystReport:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT title, score FROM news_sentiment WHERE ticker=? "
            "AND date >= date('now', '-7 days') ORDER BY date DESC LIMIT 20",
            (ticker,)).fetchall()
    if not rows:
        r = failed_report("sentiment", ticker)
        r.summary = "최근 7일 뉴스 없음 — 중립"
        return r
    lines = "\n".join(f"- ({row['score']:+.1f}) {row['title']}" for row in rows)
    avg = sum(row["score"] or 0 for row in rows) / len(rows)
    prompt = (
        f"당신은 트레이딩 회사의 센티먼트 애널리스트입니다. 종목 {ticker}의 "
        f"최근 7일 뉴스 감성 데이터입니다 (평균 {avg:+.2f}).\n{lines}\n"
        + flags_text(flags) +
        f"\n투자 관점의 감성 판단을 {SCHEMA_HINT} JSON으로 답하세요."
    )
    try:
        result = llm.call_json(prompt, model=llm.MODEL_LIGHT)
    except Exception:
        return failed_report("sentiment", ticker)
    return report_from_llm("sentiment", ticker, result,
                           {"avg_sentiment": round(avg, 2), "news_count": len(rows)})
