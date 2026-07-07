import sqlite3
import database


def _tables(db_file):
    conn = sqlite3.connect(db_file)
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    conn.close()
    return {r[0] for r in rows}


def test_new_team_tables_created(tmp_db):
    tables = _tables(tmp_db)
    for t in ("debate_log", "decision_report", "pipeline_event",
              "universe", "position_exit_policy"):
        assert t in tables, f"{t} 테이블 없음"


def test_existing_tables_still_created(tmp_db):
    tables = _tables(tmp_db)
    for t in ("daily_price", "financial_statement", "news_sentiment",
              "buffett_decisions"):
        assert t in tables
