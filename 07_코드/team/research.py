"""리서치팀 — Bull vs Bear 토론 (설계 4.2). 발언은 누적 컨텍스트로 진행."""
import sys
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).parent.parent))

from team import llm, events
from team.analysts.base import AnalystReport

ROLE_PROMPT = {
    "bull": ("당신은 Bull(강세) 리서처입니다. 애널리스트 리포트에서 매수를 "
             "정당화할 가장 강한 근거를 골라 논리를 세우고, 상대(Bear)의 직전 "
             "주장이 있으면 구체적으로 반박하세요. 5문장 이내."),
    "bear": ("당신은 Bear(약세) 리서처입니다. 애널리스트 리포트에서 리스크와 "
             "매수 반대 근거를 골라 논리를 세우고, 상대(Bull)의 직전 주장이 "
             "있으면 구체적으로 반박하세요. 5문장 이내."),
}

JUDGE_SCHEMA = ('{"winner": "BULL|BEAR", "thesis": "채택 논지 요약", '
                '"confidence": 0-100, "key_points": ["핵심 포인트"]}')


def _reports_text(reports: List[AnalystReport]) -> str:
    lines = []
    for r in reports:
        lines.append(f"[{r.analyst}] {r.stance} {r.score}점 — {r.summary}"
                     f" / 근거: {'; '.join(r.evidence[:3])}"
                     f" / 리스크: {'; '.join(r.risks[:3])}")
    return "\n".join(lines)


def _transcript_text(transcript: List[dict]) -> str:
    return "\n".join(f"[{t['speaker'].upper()} R{t['round']}] {t['content']}"
                     for t in transcript)


def run_debate(run_id: str, ticker: str, reports: List[AnalystReport],
               rounds: int = 2) -> dict:
    base = f"종목 {ticker} 애널리스트 리포트:\n{_reports_text(reports)}\n"
    transcript = []
    for rnd in range(1, rounds + 1):
        for speaker in ("bull", "bear"):
            prompt = (ROLE_PROMPT[speaker] + "\n\n" + base +
                      ("\n지금까지의 토론:\n" + _transcript_text(transcript)
                       if transcript else ""))
            content = llm.call(prompt, model=llm.MODEL_REASONING,
                               max_tokens=1024, run_id=run_id)
            transcript.append({"speaker": speaker, "round": rnd, "content": content})
            events.save_debate(run_id, ticker, "research", speaker, rnd, content)

    judge_prompt = (
        "당신은 리서치 매니저입니다. 아래 토론을 심판해 승자 관점을 선택하고 "
        "투자 논지를 확정하세요.\n\n" + base +
        "\n토론 전문:\n" + _transcript_text(transcript) +
        f"\n\n판정을 {JUDGE_SCHEMA} JSON으로."
    )
    try:
        verdict = llm.call_json(judge_prompt, model=llm.MODEL_REASONING,
                                run_id=run_id)
    except llm.LLMJsonError:
        verdict = {}
    winner = verdict.get("winner", "")
    if winner not in ("BULL", "BEAR"):
        winner = "BEAR"                       # 판정 불능 시 보수적
    try:
        confidence = int(verdict.get("confidence", 0) or 0)
    except (TypeError, ValueError):
        confidence = 0
    result = {
        "winner": winner,
        "thesis": str(verdict.get("thesis", "판정 실패 — 보수적 처리")),
        "confidence": confidence,
        "key_points": [str(p) for p in verdict.get("key_points", [])][:5],
        "transcript": transcript,
    }
    events.save_debate(run_id, ticker, "research", "manager", rounds,
                       f"{winner} 승 ({result['confidence']}%) — {result['thesis']}")
    return result
