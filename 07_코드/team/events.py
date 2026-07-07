"""파이프라인 이벤트·토론·결정 기록 — 대시보드와 복기의 단일 소스."""
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from database import get_conn


def emit(run_id, ticker, event_type, payload):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO pipeline_event (run_id, ticker, event_type, payload) "
            "VALUES (?, ?, ?, ?)",
            (run_id, ticker, event_type, json.dumps(payload, ensure_ascii=False)),
        )


def save_debate(run_id, ticker, stage, speaker, round_no, content):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO debate_log (run_id, ticker, stage, speaker, round, content) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (run_id, ticker, stage, speaker, round_no, content),
        )
    emit(run_id, ticker, "message",
         {"stage": stage, "speaker": speaker, "round": round_no, "content": content})


def save_decision(run_id, ticker, stage, payload):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO decision_report (run_id, ticker, stage, payload) "
            "VALUES (?, ?, ?, ?)",
            (run_id, ticker, stage, json.dumps(payload, ensure_ascii=False)),
        )
    emit(run_id, ticker, "decision", {"stage": stage, "payload": payload})
