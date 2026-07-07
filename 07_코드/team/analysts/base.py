"""애널리스트 공통 리포트 스키마 (설계 4.1)."""
from dataclasses import dataclass, field, asdict
from datetime import date
from typing import List

STANCES = ("BULLISH", "NEUTRAL", "BEARISH")


@dataclass
class AnalystReport:
    analyst: str
    ticker: str
    date: str
    stance: str            # BULLISH | NEUTRAL | BEARISH
    score: int             # 0~100
    summary: str
    evidence: List[str] = field(default_factory=list)
    risks: List[str] = field(default_factory=list)
    raw_metrics: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def failed_report(analyst: str, ticker: str) -> AnalystReport:
    return AnalystReport(
        analyst=analyst, ticker=ticker, date=date.today().isoformat(),
        stance="NEUTRAL", score=50, summary="분석 실패",
        evidence=[], risks=["해당 애널리스트 분석 실패 — 중립 대체"], raw_metrics={},
    )


def report_from_llm(analyst: str, ticker: str, llm_result: dict,
                    raw_metrics: dict) -> AnalystReport:
    """LLM JSON 응답 → AnalystReport 변환 (스키마 방어)."""
    from datetime import date as _d
    stance = llm_result.get("stance", "NEUTRAL")
    if stance not in STANCES:
        stance = "NEUTRAL"
    try:
        score = max(0, min(100, int(llm_result.get("score", 50))))
    except (TypeError, ValueError):
        score = 50
    return AnalystReport(
        analyst=analyst, ticker=ticker, date=_d.today().isoformat(),
        stance=stance, score=score,
        summary=str(llm_result.get("summary", ""))[:500],
        evidence=[str(e) for e in llm_result.get("evidence", [])][:5],
        risks=[str(r) for r in llm_result.get("risks", [])][:5],
        raw_metrics=raw_metrics,
    )


FLAG_TEXT = (
    "\n[리스크 플래그 — 판단에 반드시 반영할 것]\n"
    "최근 60거래일 상한가 횟수: {limit_up}회 / 변동성 백분위: {vol}% / 추세: {momentum}\n"
)


def flags_text(flags: dict) -> str:
    return FLAG_TEXT.format(
        limit_up=flags.get("limit_up_count_60d", 0),
        vol=flags.get("volatility_pct", "?"),
        momentum=flags.get("momentum_state", "?"),
    )
