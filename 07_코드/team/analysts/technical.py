"""테크니컬 애널리스트 — daily_price 기반 지표 계산 + LLM 해석."""
import sys
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from database import get_conn
from team import llm
from team.analysts.base import (AnalystReport, failed_report,
                                report_from_llm, flags_text)

SCHEMA_HINT = ('{"stance": "BULLISH|NEUTRAL|BEARISH", "score": 0-100, '
               '"summary": "3문장 이내", "evidence": ["근거"], "risks": ["리스크"]}')


def _closes(ticker: str, n: int = 80) -> List[float]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT close FROM daily_price WHERE ticker=? "
            "ORDER BY date DESC LIMIT ?", (ticker, n)).fetchall()
    return [float(r["close"]) for r in reversed(rows)]


def _rsi14(closes: List[float]) -> Optional[float]:
    if len(closes) < 15:
        return None
    gains, losses = [], []
    for i in range(-14, 0):
        d = closes[i] - closes[i - 1]
        gains.append(max(d, 0)); losses.append(max(-d, 0))
    avg_loss = sum(losses) / 14
    if avg_loss == 0:
        return 100.0
    rs = (sum(gains) / 14) / avg_loss
    return round(100 - 100 / (1 + rs), 1)


def _macd_signal(closes: List[float]) -> Optional[str]:
    if len(closes) < 35:
        return None
    def ema(vals, n):
        k = 2 / (n + 1)
        e = vals[0]
        for v in vals[1:]:
            e = v * k + e * (1 - k)
        return e
    macd = ema(closes, 12) - ema(closes, 26)
    return "golden" if macd > 0 else "dead"


def _metrics(ticker: str) -> dict:
    closes = _closes(ticker)
    if len(closes) < 20:
        return {}
    ma20 = sum(closes[-20:]) / 20
    ma60 = sum(closes[-60:]) / 60 if len(closes) >= 60 else None
    return {
        "close": closes[-1],
        "ma20": round(ma20), "ma60": round(ma60) if ma60 else None,
        "rsi14": _rsi14(closes),
        "macd": _macd_signal(closes),
        "ret20": round((closes[-1] - closes[-20]) / closes[-20] * 100, 1),
    }


def analyze(ticker: str, flags: dict) -> AnalystReport:
    m = _metrics(ticker)
    if not m:
        return failed_report("technical", ticker)
    prompt = (
        f"당신은 트레이딩 회사의 테크니컬 애널리스트입니다. 종목 {ticker}의 지표:\n"
        f"현재가 {m['close']:,.0f} / MA20 {m['ma20']:,} / MA60 {m['ma60']}\n"
        f"RSI(14) {m['rsi14']} / MACD {m['macd']} / 20일 수익률 {m['ret20']}%\n"
        + flags_text(flags) +
        f"\n기술적 관점의 판단을 {SCHEMA_HINT} JSON으로 답하세요."
    )
    try:
        result = llm.call_json(prompt, model=llm.MODEL_LIGHT)
    except Exception:
        return failed_report("technical", ticker)
    return report_from_llm("technical", ticker, result, m)
