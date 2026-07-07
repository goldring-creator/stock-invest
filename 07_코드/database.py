"""
SQLite 데이터베이스 스키마 초기화 및 공통 연결 관리
"""
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "08_데이터" / "stock.db"


def get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    with get_conn() as conn:
        conn.executescript("""
        -- 일별 OHLCV + 밸류에이션
        CREATE TABLE IF NOT EXISTS daily_price (
            ticker      TEXT NOT NULL,
            date        TEXT NOT NULL,
            open        INTEGER,
            high        INTEGER,
            low         INTEGER,
            close       INTEGER,
            volume      INTEGER,
            per         REAL,
            pbr         REAL,
            div_yield   REAL,
            created_at  TEXT DEFAULT (datetime('now', 'localtime')),
            PRIMARY KEY (ticker, date)
        );

        -- DART 재무제표 (분기별)
        CREATE TABLE IF NOT EXISTS financial_statement (
            ticker      TEXT NOT NULL,
            period      TEXT NOT NULL,   -- 예: 2024Q4
            account     TEXT NOT NULL,   -- 예: 매출액, 영업이익
            value       REAL,
            unit        TEXT DEFAULT '원',
            created_at  TEXT DEFAULT (datetime('now', 'localtime')),
            PRIMARY KEY (ticker, period, account)
        );

        -- 뉴스 감성 점수
        CREATE TABLE IF NOT EXISTS news_sentiment (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker      TEXT NOT NULL,
            date        TEXT NOT NULL,
            title       TEXT,
            url         TEXT,
            score       REAL,           -- -1.0(부정) ~ +1.0(긍정)
            summary     TEXT,
            created_at  TEXT DEFAULT (datetime('now', 'localtime'))
        );
        CREATE INDEX IF NOT EXISTS idx_news_ticker_date ON news_sentiment(ticker, date);

        -- 버핏 가디언 판단 로그
        CREATE TABLE IF NOT EXISTS buffett_decisions (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker      TEXT NOT NULL,
            date        TEXT NOT NULL,
            decision    TEXT NOT NULL,  -- APPROVE / REJECT / FLAG
            score       INTEGER,        -- 0~100
            reason      TEXT,
            citations   TEXT,           -- 버핏 서한 인용 (JSON 배열)
            created_at  TEXT DEFAULT (datetime('now', 'localtime'))
        );

        -- 매매 주문 로그
        CREATE TABLE IF NOT EXISTS trade_log (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker      TEXT NOT NULL,
            date        TEXT NOT NULL,
            order_type  TEXT NOT NULL,  -- BUY / SELL
            quantity    INTEGER,
            price       INTEGER,
            amount      INTEGER,
            order_id    TEXT,           -- KIS 주문번호
            status      TEXT DEFAULT 'PENDING',  -- PENDING / FILLED / CANCELLED
            market      TEXT DEFAULT 'KR',       -- KR / US
            exchange    TEXT DEFAULT '',          -- NASD / NYSE / AMEX
            currency    TEXT DEFAULT 'KRW',       -- KRW / USD
            price_usd   REAL DEFAULT 0.0,
            created_at  TEXT DEFAULT (datetime('now', 'localtime'))
        );

        -- ===== 에이전트팀 신규 테이블 =====
        CREATE TABLE IF NOT EXISTS debate_log (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id      TEXT NOT NULL,      -- YYYYMMDD-ticker
            ticker      TEXT NOT NULL,
            stage       TEXT NOT NULL,      -- research | risk
            speaker     TEXT NOT NULL,      -- bull|bear|risky|neutral|safe|manager
            round       INTEGER DEFAULT 1,
            content     TEXT,
            created_at  TEXT DEFAULT (datetime('now', 'localtime'))
        );
        CREATE INDEX IF NOT EXISTS idx_debate_run ON debate_log(run_id);

        CREATE TABLE IF NOT EXISTS decision_report (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id      TEXT NOT NULL,
            ticker      TEXT NOT NULL,
            stage       TEXT NOT NULL,      -- analyst_*|research|trader|risk|fund_manager|approval
            payload     TEXT,               -- JSON 전문
            created_at  TEXT DEFAULT (datetime('now', 'localtime'))
        );
        CREATE INDEX IF NOT EXISTS idx_decision_run ON decision_report(run_id);

        CREATE TABLE IF NOT EXISTS pipeline_event (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id      TEXT,
            ticker      TEXT,
            event_type  TEXT NOT NULL,      -- stage_start|message|decision|approval|order|error|llm_call
            payload     TEXT,
            created_at  TEXT DEFAULT (datetime('now', 'localtime'))
        );
        CREATE INDEX IF NOT EXISTS idx_event_id ON pipeline_event(id);

        CREATE TABLE IF NOT EXISTS universe (
            id                 INTEGER PRIMARY KEY AUTOINCREMENT,
            snapshot_date      TEXT NOT NULL,
            ticker             TEXT NOT NULL,
            name               TEXT,
            sector             TEXT,
            market_cap_rank    INTEGER,     -- 1~50
            tradable           INTEGER,     -- 1=매수가능 0=관찰만
            limit_up_count_60d INTEGER DEFAULT 0,
            volatility_pct     REAL,        -- 0~100 백분위
            momentum_state     TEXT,        -- uptrend|range|downtrend
            excluded_reason    TEXT,        -- NULL=통과
            UNIQUE (snapshot_date, ticker)
        );

        CREATE TABLE IF NOT EXISTS position_exit_policy (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker         TEXT NOT NULL UNIQUE,
            entry_date     TEXT,
            entry_price    REAL,
            target_pct     REAL DEFAULT 15.0,
            stop_pct       REAL DEFAULT -8.0,
            trailing       INTEGER DEFAULT 0,
            trailing_high  REAL,
            updated_at     TEXT DEFAULT (datetime('now', 'localtime')),
            updated_reason TEXT
        );
        """)
    # 기존 테이블에 신규 컬럼 마이그레이션 (이미 있으면 무시)
    with get_conn() as conn:
        for col_def in [
            "ALTER TABLE trade_log ADD COLUMN market TEXT DEFAULT 'KR'",
            "ALTER TABLE trade_log ADD COLUMN exchange TEXT DEFAULT ''",
            "ALTER TABLE trade_log ADD COLUMN currency TEXT DEFAULT 'KRW'",
            "ALTER TABLE trade_log ADD COLUMN price_usd REAL DEFAULT 0.0",
        ]:
            try:
                conn.execute(col_def)
            except Exception:
                pass
    print(f"[database] DB 초기화 완료: {DB_PATH}")


if __name__ == "__main__":
    init_db()
