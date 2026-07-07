import database
from team import universe


FAKE_RANKED = [  # (ticker, name, cap_rank)
    ("005930", "삼성전자", 1),
    ("000660", "SK하이닉스", 2),
    ("999999", "신규상장사", 3),
    ("888888", "적자기업", 4),
]


def _stub_market_data(monkeypatch):
    monkeypatch.setattr(universe, "_fetch_top50", lambda date: FAKE_RANKED)
    monkeypatch.setattr(universe, "_listing_years", lambda t: 1.0 if t == "999999" else 10.0)
    monkeypatch.setattr(universe, "_is_alerted", lambda t: False)
    monkeypatch.setattr(universe, "_op_profit_4q", lambda t: -100.0 if t == "888888" else 500.0)
    monkeypatch.setattr(universe, "_risk_flags", lambda t: {
        "limit_up_count_60d": 2 if t == "000660" else 0,
        "volatility_pct": 85.0 if t == "000660" else 30.0,
        "momentum_state": "uptrend",
    })
    monkeypatch.setattr(universe, "_classify_sectors",
                        lambda names: {t: "반도체" for t, _, _ in FAKE_RANKED})


def test_hard_filters_set_tradable_and_reason(tmp_db, monkeypatch):
    _stub_market_data(monkeypatch)
    rows = universe.refresh_universe("2026-07-07")
    by = {r["ticker"]: r for r in rows}
    assert by["005930"]["tradable"] == 1 and by["005930"]["excluded_reason"] is None
    assert by["999999"]["tradable"] == 0 and "상장" in by["999999"]["excluded_reason"]
    assert by["888888"]["tradable"] == 0 and "적자" in by["888888"]["excluded_reason"]


def test_limit_up_and_volatility_do_not_exclude(tmp_db, monkeypatch):
    """상한가 이력·고변동성은 배제 사유가 아니다 — 플래그로만 남는다."""
    _stub_market_data(monkeypatch)
    rows = universe.refresh_universe("2026-07-07")
    hynix = next(r for r in rows if r["ticker"] == "000660")
    assert hynix["tradable"] == 1
    assert hynix["limit_up_count_60d"] == 2
    # 변동성 백분위 변환을 거치므로 원시값 85.0과 정확히 같지 않을 수 있다.
    # 핵심 검증은 '배제되지 않음(tradable==1)'과 상대적으로 높은 백분위 유지.
    assert hynix["volatility_pct"] >= 50.0


def test_get_universe_returns_latest_snapshot(tmp_db, monkeypatch):
    _stub_market_data(monkeypatch)
    universe.refresh_universe("2026-06-02")
    universe.refresh_universe("2026-07-07")
    rows = universe.get_universe(tradable_only=True)
    assert all(r["tradable"] == 1 for r in rows)
    assert len({r["ticker"] for r in rows}) == len(rows)  # 중복 없음(최신만)
