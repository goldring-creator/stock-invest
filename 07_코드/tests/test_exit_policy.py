import database
from team import exit_policy as ep


def test_init_policy_volatility_widens_stop(tmp_db):
    low = ep.init_policy("005930", 70000, volatility_pct=10.0)
    high = ep.init_policy("000660", 200000, volatility_pct=95.0)
    assert -8.5 < low["stop_pct"] <= -8.0
    assert -12.0 <= high["stop_pct"] < -11.0


def test_propose_update_needs_uptrend_and_confidence(tmp_db):
    ep.init_policy("005930", 70000, 50.0)
    assert ep.propose_update("005930", "uptrend", 74) is not None
    assert ep.propose_update("005930", "range", 74) is None
    assert ep.propose_update("005930", "uptrend", 50) is None


def test_apply_update_persists(tmp_db):
    ep.init_policy("005930", 70000, 50.0)
    upd = ep.propose_update("005930", "uptrend", 80)
    ep.apply_update("005930", upd)
    with database.get_conn() as conn:
        row = conn.execute("SELECT * FROM position_exit_policy "
                           "WHERE ticker='005930'").fetchone()
    assert row["trailing"] == 1 and row["target_pct"] == 25.0


def test_fixed_target_trigger(tmp_db):
    ep.init_policy("005930", 70000, 50.0)          # target +15%
    hits = ep.check_triggers({"005930": 81000})     # +15.7%
    assert hits and hits[0]["trigger"] == "target"


def test_fixed_stop_trigger(tmp_db):
    ep.init_policy("005930", 70000, 10.0)          # stop 약 -8%
    hits = ep.check_triggers({"005930": 64000})     # -8.6%
    assert hits and hits[0]["trigger"] == "stop"


def test_trailing_stop_updates_high_then_triggers(tmp_db):
    ep.init_policy("005930", 70000, 50.0)
    ep.apply_update("005930", {"trailing": 1, "target_pct": 25.0, "reason": "x"})
    assert ep.check_triggers({"005930": 90000}) == []      # 고점 갱신만
    hits = ep.check_triggers({"005930": 84000})            # 고점 대비 -6.7% > 5%
    assert hits and hits[0]["trigger"] == "trailing_stop"
