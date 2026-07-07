"""펀더멘털 애널리스트 = 기존 버핏 가디언 래퍼."""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from team.analysts.base import AnalystReport, failed_report

STANCE_MAP = {"APPROVE": "BULLISH", "FLAG": "NEUTRAL", "REJECT": "BEARISH"}


def _run_guardian(ticker: str):
    from agents import guardian_agent
    results = guardian_agent.run([ticker], verbose=False)
    if not results:
        raise RuntimeError("가디언 결과 없음")
    return results[0]


def analyze(ticker: str, flags: dict) -> AnalystReport:
    try:
        g = _run_guardian(ticker)
    except Exception:
        return failed_report("fundamental", ticker)
    return AnalystReport(
        analyst="fundamental", ticker=ticker, date=date.today().isoformat(),
        stance=STANCE_MAP.get(g.decision, "NEUTRAL"), score=int(g.score),
        summary=g.reason,
        evidence=list(g.citations or []),
        risks=list(g.red_flags or []),
        raw_metrics={"guardian_decision": g.decision,
                     "principles": g.principles, "flags": flags},
    )
