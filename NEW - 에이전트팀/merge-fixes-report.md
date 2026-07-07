# 병합 전 안전 수정 3건 — 작업 보고서

작업일: 2026-07-07
작업 디렉토리: `07_코드/`
인터프리터: `/usr/bin/python3` (3.9.6)
커밋: `2e11eab` — "fix: pre-merge safety — risk no direction-flip, fund_manager per-order cap, Buffett fail-safe"

## 요약

| 항목 | 이전 | 이후 |
|---|---|---|
| 전체 테스트 수 | 56 | 60 |
| 전체 결과 | 56 passed | 60 passed (회귀 없음) |

---

## Fix A — `team/risk.py`: 리스크 매니저 방향 반전 금지

### 문제
`review()`의 판정(judge) 단계에서 LLM이 반환한 `action`을 그대로 채택하고 있어,
트레이더가 BUY로 결정했는데 judge가 SELL을 반환하면 방향이 뒤집힐 수 있었다
(반대로 SELL → BUY도 마찬가지).

### 수정
```python
# 방향 반전 금지: HOLD로 낮추는 것만 허용, 원래 방향(BUY/SELL)은 유지
action = verdict.get("action", trader_decision["action"])
if action == "HOLD":
    result["action"] = "HOLD"
else:
    result["action"] = trader_decision["action"]
```
수량 축소 로직(`min(qty, trader_decision["quantity"])`, reduce-only)과
"판정 실패" 폴백은 그대로 유지.

### 테스트 (선-실패 확인 → 수정 후 통과)
`tests/test_risk.py`에 추가:
- `test_judge_cannot_flip_direction` — 트레이더 BUY 7주, judge가 SELL 5주 반환 →
  결과 `action == "BUY"`(반전 무시), `quantity == 5`(축소는 적용).
- `test_judge_can_downgrade_to_hold` — judge가 HOLD 반환 → 결과 `action == "HOLD"`,
  `quantity == 0`.

수정 전 실행 결과 (증거):
```
FAILED tests/test_risk.py::test_judge_cannot_flip_direction
AssertionError: assert 'SELL' == 'BUY'
```
수정 후: `test_judge_cannot_flip_direction PASSED`, `test_judge_can_downgrade_to_hold PASSED`.
기존 `test_manager_cannot_increase_quantity`, `test_judge_failure_keeps_trader_decision`,
`test_three_perspectives_speak` 모두 통과 유지.

---

## Fix B — `team/fund_manager.py`: 건당 50만원 한도 이중 방어

### 문제
Fix A로 방향 반전 경로는 막혔지만, 펀드매니저 단계에도 건당 금액 상한이
직접 걸려 있지 않아 방어 심층화(defense in depth) 관점에서 공백이 있었다.

### 수정
모듈 상단에 상수 추가:
```python
MAX_ORDER_KRW = 500_000
```
BUY 분기, 비중(20%)/현금(10%) 축소 캡 다음 — 매크로 배율 적용 전에 추가:
```python
# 6-1. 건당 50만원 한도 — 이중 방어
if price <= 0:
    d.update(action="HOLD", quantity=0)
else:
    cap_order = MAX_ORDER_KRW // price
    if cap_order < d["quantity"]:
        d["quantity"] = cap_order
        d["constraints_applied"].append("건당 50만원 한도로 축소")
```
매크로 배율 로직은 별도의 `if d["action"] == "BUY":` 블록으로 분리해
가독성과 순서를 유지했다 (섹터 → 비중/현금/건당한도 → 매크로 → 최종 HOLD 체크
순서는 변경 없음).

### 테스트
`tests/test_fund_manager.py`에 `test_buy_capped_to_per_order_limit` 추가:
가격 70,000원, 요청 수량 1,000주, 총자산/현금을 충분히 크게 잡아
(총자산 2억, 현금 1억) 섹터·비중·현금 한도에는 걸리지 않고
건당 50만원 한도만 적용되도록 구성 → `quantity == 500_000 // 70000 == 7`.

(주의: 섹터 집중 체크는 "선차단" 로직으로 축소 전 원래 요청 수량 기준으로
검사하므로, 총자산을 작게 잡으면 섹터 한도에서 먼저 HOLD 처리되어 버림 —
테스트 설계 시 이를 확인하고 총자산을 2억으로 조정함.)

수정 전 실행 결과 (증거):
```
FAILED tests/test_fund_manager.py::test_buy_capped_to_per_order_limit
AssertionError: assert 1000 == 7
```
수정 후: `test_buy_capped_to_per_order_limit PASSED`.
기존 `test_weight_cap_shrinks_quantity`, `test_macro_multiplier_applied`,
`test_sell_passes_through`, `test_sell_of_unheld_ticker_blocked`,
`test_sell_clamped_to_holdings`, `test_sector_cap_blocks_buy`,
`test_min_cash_shrinks_quantity`, `test_buffett_veto_blocks_buy`,
`test_max_positions_blocks_new_buy` 모두 통과 유지.

---

## Fix C — `team/orchestrator.py`: 버핏 게이트 fail-safe

### 문제
```python
guardian = next(
    (r.raw_metrics.get("guardian_decision", "FLAG")
     for r in reports if r.analyst == "fundamental"), "FLAG")
```
펀더멘털 애널리스트가 실패(`failed_report`, `raw_metrics == {}`)하면
`guardian_decision`이 없어 기본값 "FLAG"로 떨어지고, 이는 버핏 거부권을
발동시키지 않아 가디언 심사 없이 BUY가 그대로 진행될 수 있었다.

### 수정
```python
fundamental_report = next(
    (r for r in reports if r.analyst == "fundamental"), None)
guardian = (
    fundamental_report.raw_metrics.get("guardian_decision")
    if fundamental_report else None) or "REJECT"
```
`guardian_decision`이 없거나 falsy면 "REJECT"로 대체 — 가디언을 신뢰할 수 없을 때는
안전한 쪽(매수 차단)으로 fail한다.

### 테스트
`tests/test_orchestrator.py`에 `test_failed_fundamental_vetoes_buy` 추가:
`_stub_all` 패턴을 재사용하되 fundamental 애널리스트만
`failed_report("fundamental", ticker)`를 반환하도록 스텁 (나머지 3개는 성공 →
ok==3이므로 스킵되지 않음). `fund_manager.finalize`는 스텁하지 않고 실제 구현을
그대로 실행시켜, guardian이 "REJECT"로 넘어가 BUY가 실제로 거부되는지 확인.
최종 결과 `action == "HOLD"`, `vetoed == True` 검증.

수정 전 실행 결과 (증거):
```
FAILED tests/test_orchestrator.py::test_failed_fundamental_vetoes_buy
AssertionError: assert 'BUY' == 'HOLD'
```
수정 후: `test_failed_fundamental_vetoes_buy PASSED`.
기존 `test_full_cycle_produces_final_decision`, `test_two_analyst_failures_skip_ticker`
모두 통과 유지.

---

## 실행 명령어 (재현용)

```bash
cd 07_코드
# 커버리지 테스트만
/usr/bin/python3 -m pytest tests/test_risk.py tests/test_fund_manager.py tests/test_orchestrator.py -v
# 전체 스위트
/usr/bin/python3 -m pytest tests/ -q
```

결과: 커버리지 테스트 18개 전체 통과, 전체 스위트 60개 전체 통과 (기존 56 + 신규 4).

## 커밋

```
git add team/risk.py team/fund_manager.py team/orchestrator.py \
        tests/test_risk.py tests/test_fund_manager.py tests/test_orchestrator.py
git commit -m "fix: pre-merge safety — risk no direction-flip, fund_manager per-order cap, Buffett fail-safe"
```
커밋 해시: `2e11eab`

기존에 추적되지 않은/수정된 다른 작업(agents/*.py, database.py 등)은 이번 커밋에
포함시키지 않았으며 (targeted add만 사용), `git status`로 그대로 남아있음을 확인함.
