import database
from team import fund_manager as fm

RISK_BUY = {"action": "BUY", "ticker": "005930", "quantity": 7,
            "order_type": "MARKET", "rationale": "r", "confidence": 70,
            "risk_adjustment": ""}


def _portfolio(cash=5_000_000, positions=None, total=10_000_000):
    return {"cash": cash, "positions": positions or {}, "total_value": total}


def _seed_sector(ticker="005930", sector="반도체"):
    with database.get_conn() as conn:
        conn.execute(
            "INSERT INTO universe (snapshot_date, ticker, name, sector, "
            "market_cap_rank, tradable) VALUES ('2026-07-01', ?, 'n', ?, 1, 1)",
            (ticker, sector))


def test_buffett_veto_blocks_buy(tmp_db):
    _seed_sector()
    d = fm.finalize("r1", "005930", RISK_BUY, "REJECT", _portfolio(), 70000)
    assert d["action"] == "HOLD" and d["vetoed"] is True
    assert "거부권" in d["veto_reason"]


def test_max_positions_blocks_new_buy(tmp_db):
    _seed_sector()
    positions = {f"00000{i}": {"qty": 1, "value": 100_000} for i in range(6)}
    d = fm.finalize("r1", "005930", RISK_BUY, "FLAG",
                    _portfolio(positions=positions), 70000)
    assert d["action"] == "HOLD"
    assert any("6종목" in c for c in d["constraints_applied"])


def test_weight_cap_shrinks_quantity(tmp_db):
    _seed_sector()
    # 총자산 1000만원, 이미 보유 150만원 → 20% 한도(200만원)까지 50만원 여유 → 7주 캡
    positions = {"005930": {"qty": 21, "value": 1_500_000}}
    d = fm.finalize("r1", "005930", RISK_BUY, "FLAG",
                    _portfolio(positions=positions), 70000)
    assert d["action"] == "BUY" and d["quantity"] == 7


def test_macro_multiplier_applied(tmp_db):
    _seed_sector()
    with database.get_conn() as conn:
        conn.execute("INSERT INTO macro_context (date, risk_level, multiplier, summary) "
                     "VALUES (date('now'), 'MEDIUM', 0.7, 's')")
    d = fm.finalize("r1", "005930", RISK_BUY, "FLAG", _portfolio(), 70000)
    assert d["quantity"] == 4          # floor(7 * 0.7)


def test_sell_passes_through(tmp_db):
    _seed_sector()
    sell = dict(RISK_BUY, action="SELL", quantity=3)
    d = fm.finalize("r1", "005930", sell, "REJECT",
                    _portfolio(positions={"005930": {"qty": 5, "value": 350_000}}),
                    70000)
    assert d["action"] == "SELL" and d["vetoed"] is False   # 거부권은 BUY에만


def test_sell_of_unheld_ticker_blocked(tmp_db):
    _seed_sector()
    sell = dict(RISK_BUY, action="SELL", quantity=3)
    d = fm.finalize("r1", "005930", sell, "FLAG", _portfolio(), 70000)
    assert d["action"] == "HOLD" and d["quantity"] == 0
    assert d["vetoed"] is False


def test_sell_clamped_to_holdings(tmp_db):
    _seed_sector()
    sell = dict(RISK_BUY, action="SELL", quantity=10)
    d = fm.finalize("r1", "005930", sell, "FLAG",
                    _portfolio(positions={"005930": {"qty": 4, "value": 280_000}}),
                    70000)
    assert d["action"] == "SELL" and d["quantity"] == 4


def test_sector_cap_blocks_buy(tmp_db):
    _seed_sector()
    # 총자산 1000만원, 섹터 한도 40%(400만원). 기존 보유 360만원 + 매수 49만원 = 409만원 → 초과
    positions = {"005930": {"qty": 30, "value": 3_600_000}}
    d = fm.finalize("r1", "005930", RISK_BUY, "FLAG",
                    _portfolio(positions=positions), 70000)
    assert d["action"] == "HOLD"
    assert any("섹터" in c for c in d["constraints_applied"])


def test_min_cash_shrinks_quantity(tmp_db):
    _seed_sector()
    # 총자산 1000만원, 현금 10% 유지선 100만원. 현금 130만원 → 여유 30만원 → 4주 한도
    d = fm.finalize("r1", "005930", RISK_BUY, "FLAG",
                    _portfolio(cash=1_300_000), 70000)
    assert d["action"] == "BUY" and d["quantity"] == 4


def test_buy_capped_to_per_order_limit(tmp_db):
    _seed_sector()
    big_buy = dict(RISK_BUY, quantity=1000)
    # 총자산·현금을 충분히 크게 잡아 섹터/비중/현금 한도에 걸리지 않게 하고
    # 건당 50만원 한도만 남긴다 (섹터 선차단은 축소 전 수량으로 검사되므로
    # 1000주 × 7만원 = 7천만원이 섹터 한도 40%를 넘지 않을 만큼 총자산을 키운다).
    d = fm.finalize("r1", "005930", big_buy, "FLAG",
                    _portfolio(cash=100_000_000, total=200_000_000), 70000)
    assert d["action"] == "BUY"
    assert d["quantity"] == 500_000 // 70000
    assert any("50만원" in c for c in d["constraints_applied"])
