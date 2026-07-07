# Task 8-10 구현 보고서

작업일: 2026-07-07
범위: 계획 파일 `2026-07-07-구현계획.md`의 Task 8, Task 9, Task 10 (Global Constraints 준수)

## 결과 요약

- STATUS: 완료 (블로킹 이슈 없음)
- 계획 코드와 100% 동일하게 전사(transcription) — 로직 변경 없음
- 전체 테스트 스위트: 33 passed (기존 24 + 신규 9)

## Task 8: team/research.py — Bull/Bear 토론

**생성 파일:**
- `07_코드/team/research.py`
- `07_코드/tests/test_research.py`

**구현 내용:**
- `run_debate(run_id, ticker, reports, rounds=2) -> dict` — bull R1 → bear R1 → bull R2(반박) → bear R2(반박) 순서로 `llm.call` 호출, 이후 `llm.call_json`으로 리서치 매니저 판정
- 각 발언·판정을 `events.save_debate(run_id, ticker, "research", speaker, round_no, content)`로 기록
- 판정 JSON의 `winner`가 `"BULL"`/`"BEAR"` 이외 값이면 보수적으로 `"BEAR"`로 강등 (안전 요건 3 충족)
- `_reports_text(reports)` 모듈 레벨 헬퍼 — Task 9/10에서 재사용

**테스트 명령 및 결과:**
```
cd 07_코드 && /usr/bin/python3 -m pytest tests/test_research.py -v
```
- Step 2 (구현 전): FAIL — `ImportError: cannot import name 'research' from 'team'` (예상대로 import 오류)
- Step 4 (구현 후): **2 passed**
  - `test_debate_speaks_in_order_and_judges`
  - `test_manager_invalid_winner_defaults_to_bear`

**커밋:** `40c80e7` — "feat: Bull/Bear 토론 + 리서치 매니저 판정 (판정 불능 시 보수적 BEAR)"

## Task 9: team/trader.py — 매매 결정

**생성 파일:**
- `07_코드/team/trader.py`
- `07_코드/tests/test_trader.py`

**구현 내용:**
- `decide(run_id, ticker, reports, research_result, portfolio, price) -> dict`
- LLM(`llm.call_json`)이 제안한 action/quantity를 받되, BUY 수량은 코드에서
  `min(LLM 제안 수량, 500_000 // price, portfolio["cash"] // price)`로 강제 캡
- action이 `BUY`/`SELL`/`HOLD` 이외이면 HOLD, quantity 0
- SELL인데 보유 수량이 0이면 HOLD로 강등 (`qty = min(qty, held_qty)` → 0이면 HOLD)
- `events.save_decision(run_id, ticker, "trader", decision)` 기록

**테스트 명령 및 결과:**
```
cd 07_코드 && /usr/bin/python3 -m pytest tests/test_trader.py -v
```
- Step 2 (구현 전): FAIL — `ImportError: cannot import name 'trader' from 'team'` (예상대로 import 오류)
- Step 4 (구현 후): **3 passed**
  - `test_buy_quantity_capped_by_order_limit` (100주 제안 → 500,000/70,000=7주로 캡 확인)
  - `test_invalid_action_becomes_hold`
  - `test_sell_without_position_becomes_hold`

**커밋:** `c774eb8` — "feat: 트레이더 결정 (수량 코드 캡: 건당 50만원·가용현금·보유수량)"

## Task 10: team/risk.py — 리스크팀 3관점 토론

**생성 파일:**
- `07_코드/team/risk.py`
- `07_코드/tests/test_risk.py`

**구현 내용:**
- `review(run_id, ticker, trader_decision, reports, flags) -> dict`
- 발언 순서: risky → neutral → safe (1라운드), 이후 리스크 매니저가 `llm.call_json`으로 판정
- 수량은 `min(verdict_qty, trader_decision["quantity"])`로만 조정 가능 — 늘리는 방향은 코드에서 클램프 (안전 요건 2 충족)
- `llm.call_json`이 `LLMJsonError`를 던지면 트레이더 결정을 그대로 유지하고 `risk_adjustment`에 "판정 실패 — 트레이더 결정 유지" 문자열 설정 (안전 요건 2 충족)
- 발언 3건 + 매니저 판정 1건을 `events.save_debate(run_id, ticker, "risk", ...)`로 기록

**테스트 명령 및 결과:**
```
cd 07_코드 && /usr/bin/python3 -m pytest tests/test_risk.py -v
```
- Step 2 (구현 전): FAIL — `ImportError: cannot import name 'risk' from 'team'` (예상대로 import 오류)
- Step 4 (구현 후): **3 passed**
  - `test_three_perspectives_speak`
  - `test_manager_cannot_increase_quantity` (99주 제안해도 원래 7주로 클램프 확인)
  - `test_judge_failure_keeps_trader_decision` (`LLMJsonError` 발생 시 트레이더 결정 유지 + "판정 실패" 문구 확인)

**커밋:** `169b233` — "feat: 리스크팀 3관점 토론 (수량 확대 금지, 판정 실패 시 트레이더 결정 유지)"

## 전체 스위트 재검증

```
cd 07_코드 && /usr/bin/python3 -m pytest -q
```
결과: **33 passed** (경고는 matplotlib/pyparsing deprecation 경고뿐, 테스트 실패 없음)

## 안전 요건(Critical Safety Behaviors) 검증 결과

1. 트레이더 BUY 캡: `min(LLM qty, 500000//price, cash//price)` 코드에서 강제 — `test_buy_quantity_capped_by_order_limit`로 검증. SELL인데 보유 없음 → HOLD — `test_sell_without_position_becomes_hold`로 검증. 무효 action → HOLD/qty 0 — `test_invalid_action_becomes_hold`로 검증.
2. 리스크 매니저 수량 확대 불가 (`min(risk_qty, trader_qty)`) — `test_manager_cannot_increase_quantity`로 검증. `LLMJsonError` 시 트레이더 결정 유지 + "판정 실패" 문구 — `test_judge_failure_keeps_trader_decision`으로 검증.
3. 리서치 매니저 winner 무효 시 "BEAR" 기본값 — `test_manager_invalid_winner_defaults_to_bear`로 검증.
4. 모든 토론 발언·판정이 `events.save_debate`로 기록 — research(5건: 발언 4 + 판정 1), risk(4건: 발언 3 + 판정 1) 각각 DB COUNT로 검증.

## 계획과의 편차

없음. 계획 파일에 명시된 코드를 그대로 전사했으며, 기존 `team/events.py`, `team/analysts/base.py`(`AnalystReport`, `flags_text`), `team/llm.py`(`call`, `call_json`, `LLMJsonError`, `MODEL_REASONING`), `tests/conftest.py`(`tmp_db` fixture), `database.py`(`debate_log`, `decision_report` 테이블 스키마)가 모두 계획이 전제한 인터페이스와 정확히 일치하여 테스트 픽스처 수정이 전혀 필요하지 않았음.

## CJK 오염 검증

`team/research.py`, `team/trader.py`, `team/risk.py`, `tests/test_research.py`, `tests/test_trader.py`, `tests/test_risk.py` 전체를 U+4E00-U+9FFF(한자) 및 U+3040-U+30FF(가나) 범위로 스캔 — 검출 없음.

## 생성/수정 파일 전체 목록 (절대 경로)

- `/Users/goldring/Library/CloudStorage/GoogleDrive-goldringedu@gmail.com/내 드라이브/브랜딩-코딩/주식투자/07_코드/team/research.py`
- `/Users/goldring/Library/CloudStorage/GoogleDrive-goldringedu@gmail.com/내 드라이브/브랜딩-코딩/주식투자/07_코드/tests/test_research.py`
- `/Users/goldring/Library/CloudStorage/GoogleDrive-goldringedu@gmail.com/내 드라이브/브랜딩-코딩/주식투자/07_코드/team/trader.py`
- `/Users/goldring/Library/CloudStorage/GoogleDrive-goldringedu@gmail.com/내 드라이브/브랜딩-코딩/주식투자/07_코드/tests/test_trader.py`
- `/Users/goldring/Library/CloudStorage/GoogleDrive-goldringedu@gmail.com/내 드라이브/브랜딩-코딩/주식투자/07_코드/team/risk.py`
- `/Users/goldring/Library/CloudStorage/GoogleDrive-goldringedu@gmail.com/내 드라이브/브랜딩-코딩/주식투자/07_코드/tests/test_risk.py`

## Fix wave (2026-07-07) — 리뷰 지적 2건 수정

작업 범위: 이미 구현된 team/trader.py, team/research.py, team/risk.py에 대한 리뷰에서 발견된
중요(Important) 등급 안전성/견고성 이슈 2건을 최소 변경으로 수정.

### Fix 1 — team/trader.py `decide()`: price <= 0일 때 BUY 캡 우회 방지

**문제:** 기존 코드는 `if action == "BUY" and price > 0:` 블록 안에서만 수량을 캡했다.
호가가 0 이하(불량/거래정지 시세)인 경우 이 블록 자체가 건너뛰어지므로, LLM이 제안한
캡 안 된 원본 수량이 그대로 BUY 주문으로 남는 문제가 있었다.

**수정:** 기존 `if action == "BUY" and price > 0:` 블록 앞에 다음 가드를 추가:
```python
if action == "BUY" and price <= 0:
    action = "HOLD"
    qty = 0
```
그 아래 기존 로직(캡 계산, SELL 처리, `if action == "HOLD": qty = 0` 꼬리 처리)은 그대로 유지.

### Fix 2 — confidence 파싱 미보호 (research.py / trader.py / risk.py)

**문제:** 세 파일 모두 `int(...confidence...)` 변환이 quantity 파싱과 달리 try/except로
보호되지 않아, LLM이 confidence로 "high" 같은 비숫자 문자열을 반환하면 처리되지 않은
ValueError가 발생했다.

**수정:**
- `team/trader.py`: `confidence = int(raw.get("confidence", 0) or 0)`를
  `try/except (TypeError, ValueError): confidence = 0`으로 감싸고 decision dict에서 참조하도록 변경.
- `team/research.py`: 동일하게 `try/except (TypeError, ValueError): confidence = 0`으로 감싸
  result dict에서 참조.
- `team/risk.py`: 기존 폴백 패턴(quantity 파싱 실패 시 `trader_decision["quantity"]`로 복귀)과
  일치하도록, 실패 시 `result["confidence"] = trader_decision["confidence"]`로 폴백.

### 추가된 테스트 (tests/test_trader.py)

- `test_nonpositive_price_forces_hold` — LLM이 `{"action":"BUY","quantity":10}` 반환,
  `price=0`으로 `decide()` 호출 시 `action == "HOLD"`, `quantity == 0` 확인.
- `test_nonnumeric_confidence_defaults` — LLM이 `{"action":"HOLD","quantity":0,"confidence":"high"}`
  반환 시 예외 없이 `confidence == 0`(int)로 처리되는지 확인.

### 테스트 명령 및 결과

**수정 전 (신규 테스트만, 실패 확인):**
```
cd 07_코드 && /usr/bin/python3 -m pytest tests/test_trader.py -v
```
결과: `2 failed, 3 passed`
- `test_nonpositive_price_forces_hold` — FAILED (AssertionError: action이 HOLD가 아니라 원래대로 BUY로 남음)
- `test_nonnumeric_confidence_defaults` — FAILED (`ValueError: invalid literal for int() with base 10: 'high'`)

**수정 후 (커버 테스트):**
```
cd 07_코드 && /usr/bin/python3 -m pytest tests/test_trader.py tests/test_research.py tests/test_risk.py -v
```
결과: **10 passed** (전원 통과, 회귀 없음)

**전체 스위트:**
```
cd 07_코드 && /usr/bin/python3 -m pytest tests/ -q
```
결과: **35 passed** (기존 33 + 신규 2, 경고는 matplotlib/pyparsing/urllib3 관련 뿐 실패 없음)

### 커밋

`625eebf` — "fix: trader price<=0 forces HOLD + guard confidence parsing (research/trader/risk)"

스테이징은 `git add team/trader.py team/research.py team/risk.py tests/test_trader.py`로
대상 파일만 한정, 그 외 워킹 트리의 기존 미커밋 변경사항(`agents/*.py`, `database.py` 등)은
그대로 유지됨.

### CJK 오염 검증 (수정본)

`team/trader.py`, `team/research.py`, `team/risk.py`, `tests/test_trader.py`를
U+4E00-U+9FFF(한자) 및 U+3040-U+30FF(가나) 범위로 재스캔 — 검출 없음.
