import json
import database
from team import events


def test_emit_inserts_event(tmp_db):
    events.emit("r1", "005930", "stage_start", {"stage": "analyst"})
    with database.get_conn() as conn:
        row = conn.execute("SELECT * FROM pipeline_event").fetchone()
    assert row["run_id"] == "r1"
    assert json.loads(row["payload"])["stage"] == "analyst"


def test_save_debate_writes_log_and_event(tmp_db):
    events.save_debate("r1", "005930", "research", "bull", 1, "매수 논리")
    with database.get_conn() as conn:
        d = conn.execute("SELECT * FROM debate_log").fetchone()
        n = conn.execute(
            "SELECT COUNT(*) FROM pipeline_event WHERE event_type='message'"
        ).fetchone()[0]
    assert d["speaker"] == "bull" and d["content"] == "매수 논리"
    assert n == 1


def test_save_decision_writes_report_and_event(tmp_db):
    events.save_decision("r1", "005930", "trader", {"action": "BUY"})
    with database.get_conn() as conn:
        r = conn.execute("SELECT * FROM decision_report").fetchone()
        n = conn.execute(
            "SELECT COUNT(*) FROM pipeline_event WHERE event_type='decision'"
        ).fetchone()[0]
    assert json.loads(r["payload"])["action"] == "BUY"
    assert n == 1
