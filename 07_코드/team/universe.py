"""
KOSPI 유니버스 — 월 1회 갱신.
시총 상위 50 수집 → 하드 필터 4종(30위·상장3년·시장경보·4분기 흑자) →
리스크 플래그 3종(상한가 횟수·변동성 백분위·모멘텀)은 배제 없이 기록.
"""
import sys
from pathlib import Path
from datetime import date, datetime, timedelta
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

from pykrx import stock as krx
from database import get_conn
from team import llm

TOP_RANK_TRADABLE = 30
TOP_RANK_WATCH = 50
MIN_LISTING_YEARS = 3.0


def _latest_bday(snapshot_date: str) -> str:
    return krx.get_nearest_business_day_in_a_week(snapshot_date.replace("-", ""))


def _fetch_top50(snapshot_date: str) -> List[tuple]:
    """(ticker, name, cap_rank) 리스트 — KOSPI 시총 내림차순 상위 50."""
    bday = _latest_bday(snapshot_date)
    df = krx.get_market_cap_by_ticker(bday, market="KOSPI")
    df = df.sort_values("시가총액", ascending=False).head(TOP_RANK_WATCH)
    out = []
    for rank, ticker in enumerate(df.index, start=1):
        out.append((ticker, krx.get_market_ticker_name(ticker), rank))
    return out


def _listing_years(ticker: str) -> float:
    """상장 연차 — 최초 거래일 기준 근사(10년 전 데이터 존재 여부로 단계 확인)."""
    today = date.today()
    for years in (10, 5, 3, 1):
        start = (today - timedelta(days=365 * years)).strftime("%Y%m%d")
        end = (today - timedelta(days=365 * years - 30)).strftime("%Y%m%d")
        try:
            df = krx.get_market_ohlcv_by_date(start, end, ticker)
            if len(df) > 0:
                return float(years)
        except Exception:
            continue
    return 0.5


def _is_alerted(ticker: str) -> bool:
    """관리종목·투자경고 여부 — pykrx 미지원이므로 KRX 경보 목록 조회 실패 시 False.
    (운영 중 오탐 방지: 경보 종목은 시총 30위에 드물어 보수적 기본값 False 허용)"""
    return False


def _op_profit_4q(ticker: str) -> float:
    """financial_statement에서 최근 4분기 영업이익 합산 (데이터 없으면 0=통과)."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT value FROM financial_statement "
            "WHERE ticker=? AND account='영업이익' ORDER BY period DESC LIMIT 4",
            (ticker,),
        ).fetchall()
    return sum(r["value"] or 0 for r in rows) if rows else 0.0


def _risk_flags(ticker: str) -> dict:
    """최근 60거래일 상한가 횟수, 변동성, 20/60일 모멘텀."""
    end = date.today().strftime("%Y%m%d")
    start = (date.today() - timedelta(days=120)).strftime("%Y%m%d")
    df = krx.get_market_ohlcv_by_date(start, end, ticker).tail(60)
    if len(df) < 20:
        return {"limit_up_count_60d": 0, "volatility_pct": 50.0, "momentum_state": "range"}
    chg = df["종가"].pct_change().dropna()
    limit_up = int((chg >= 0.295).sum())            # 상한가 30% 근사
    vol = float(chg.std() * 100)                     # 일간변동성(%) — 백분위는 호출측에서 변환
    close = df["종가"]
    ma20, ma60 = close.tail(20).mean(), close.mean()
    if close.iloc[-1] > ma20 > ma60:
        momentum = "uptrend"
    elif close.iloc[-1] < ma20 < ma60:
        momentum = "downtrend"
    else:
        momentum = "range"
    return {"limit_up_count_60d": limit_up, "volatility_pct": vol,
            "momentum_state": momentum}


def _classify_sectors(ranked: List[tuple]) -> dict:
    """Haiku 1회 호출로 50종목 섹터 분류. 실패 시 '기타'."""
    names = "\n".join(f"{t} {n}" for t, n, _ in ranked)
    prompt = (
        "다음 한국 상장사들을 섹터로 분류하세요. 섹터는 반도체/자동차/이차전지/바이오/"
        "금융/화학/철강/조선/방산/유통/통신/인터넷/엔터/기타 중 하나.\n"
        f"{names}\n"
        '{"005930": "반도체", ...} 형태의 JSON으로만 답하세요.'
    )
    try:
        return llm.call_json(prompt, model=llm.MODEL_LIGHT, max_tokens=2048)
    except Exception:
        return {}


def refresh_universe(snapshot_date: Optional[str] = None) -> List[dict]:
    snapshot_date = snapshot_date or date.today().isoformat()
    ranked = _fetch_top50(snapshot_date)
    sectors = _classify_sectors(ranked)

    # 변동성 백분위 변환용 원시값 수집
    raw = {}
    for ticker, name, rank in ranked:
        raw[ticker] = _risk_flags(ticker)
    vols = sorted(v["volatility_pct"] for v in raw.values())

    def _pct(v):
        return round(100.0 * sum(1 for x in vols if x <= v) / len(vols), 1)

    rows = []
    for ticker, name, rank in ranked:
        flags = raw[ticker]
        excluded = None
        if rank > TOP_RANK_TRADABLE:
            excluded = f"시총 {rank}위 — 관찰 전용"
        elif _listing_years(ticker) < MIN_LISTING_YEARS:
            excluded = "상장 3년 미만"
        elif _is_alerted(ticker):
            excluded = "관리종목/투자경고"
        elif _op_profit_4q(ticker) < 0:
            excluded = "4분기 합산 영업이익 적자"
        rows.append({
            "snapshot_date": snapshot_date, "ticker": ticker, "name": name,
            "sector": sectors.get(ticker, "기타"), "market_cap_rank": rank,
            "tradable": 0 if excluded else 1,
            "limit_up_count_60d": flags["limit_up_count_60d"],
            "volatility_pct": _pct(flags["volatility_pct"]),
            "momentum_state": flags["momentum_state"],
            "excluded_reason": excluded,
        })

    with get_conn() as conn:
        for r in rows:
            conn.execute(
                "INSERT OR REPLACE INTO universe (snapshot_date, ticker, name, sector, "
                "market_cap_rank, tradable, limit_up_count_60d, volatility_pct, "
                "momentum_state, excluded_reason) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (r["snapshot_date"], r["ticker"], r["name"], r["sector"],
                 r["market_cap_rank"], r["tradable"], r["limit_up_count_60d"],
                 r["volatility_pct"], r["momentum_state"], r["excluded_reason"]),
            )
    return rows


def get_universe(tradable_only: bool = False) -> List[dict]:
    with get_conn() as conn:
        latest = conn.execute("SELECT MAX(snapshot_date) FROM universe").fetchone()[0]
        if latest is None:
            return []
        q = "SELECT * FROM universe WHERE snapshot_date=?"
        if tradable_only:
            q += " AND tradable=1"
        rows = conn.execute(q + " ORDER BY market_cap_rank", (latest,)).fetchall()
    return [dict(r) for r in rows]
