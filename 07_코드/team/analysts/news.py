"""뉴스 애널리스트 — 거시·이벤트 관점 (macro_context + 종목 뉴스)."""
import sys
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
        macro = conn.execute(
            "SELECT risk_level, summary FROM macro_context "
            "ORDER BY date DESC LIMIT 1").fetchone()
        rows = conn.execute(
            "SELECT title FROM news_sentiment WHERE ticker=? "
            "AND date >= date('now', '-3 days') LIMIT 10", (ticker,)).fetchall()
    macro_txt = (f"시장 리스크: {macro['risk_level']} — {macro['summary']}"
                 if macro else "시장 리스크 정보 없음")
    headlines = "\n".join(f"- {r['title']}" for r in rows) or "- 최근 종목 뉴스 없음"
    prompt = (
        f"당신은 트레이딩 회사의 뉴스·거시 애널리스트입니다.\n[시장 상황] {macro_txt}\n"
        f"[종목 {ticker} 최근 뉴스]\n{headlines}\n" + flags_text(flags) +
        f"\n거시·이벤트 관점의 판단을 {SCHEMA_HINT} JSON으로 답하세요."
    )
    try:
        result = llm.call_json(prompt, model=llm.MODEL_LIGHT)
    except Exception:
        return failed_report("news", ticker)
    return report_from_llm("news", ticker, result,
                           {"macro": macro_txt, "headline_count": len(rows)})
