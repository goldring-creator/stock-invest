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
