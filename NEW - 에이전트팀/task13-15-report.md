# Task 13-15 구현 보고서

## 개요

Task 13 (orchestrator), Task 14 (approval), Task 15 (scheduler 연동 + sell_agent 확장)를
계획서 `2026-07-07-구현계획.md`의 해당 절과 Global Constraints를 기준으로 구현했다.
모든 단계는 TDD 순서(실패 테스트 작성 → 실패 확인 → 구현 → 통과 확인 → 커밋)를 따랐다.

## Task 13: team/orchestrator.py

### 파일
- 생성: `07_코드/team/orchestrator.py`
- 생성: `07_코드/tests/test_orchestrator.py`

### 구현 내용
계획서 Step 3 코드를 그대로 옮기되, **`_get_holdings_and_portfolio` 함수를 수정 지시대로 교정**했다.

**교정 사유**: 계획서 원본 코드는 `bal.get("positions", [])`를 참조하는데, 이는 실제
`kis_trader.KisTrader.get_balance()`의 반환 스키마와 맞지 않는다. 실제 스키마는:
```python
{"cash": int, "total_eval": int, "total_pnl": int,
 "holdings": [ {"ticker","name","quantity","avg_price","current_price",
               "eval_amount","pnl","pnl_rate"}, ... ]}
```
따라서 `bal.get("holdings", [])`를 순회하도록 수정하고, `p["quantity"]` → `qty`,
`p["eval_amount"]` → `value`로 매핑했다. `cash = bal.get("cash", 0)`,
`total = cash + sum(values)`는 계획서와 동일하게 유지했다.
(테스트에서는 `_get_holdings_and_portfolio` 자체를 monkeypatch하므로 이 교정이
테스트 통과 여부에는 영향을 주지 않았지만, 실제 운영 코드 정확성을 위해 필수적인 수정이었다.)

그 외 로직(4단계 파이프라인, 애널리스트 2명 이상 실패 시 스킵, BudgetExceeded 시 중단,
stage_start 이벤트 발행, exit_update 첨부)은 계획서와 동일하게 구현했다.

### 테스트 결과
```
cd 07_코드 && /usr/bin/python3 -m pytest tests/test_orchestrator.py -v
→ 2 passed
```

### 커밋
`3b87006` feat: 5단계 파이프라인 오케스트레이터 (스킵/예산중단/이벤트 발행)
- staged: `07_코드/team/orchestrator.py`, `07_코드/tests/test_orchestrator.py` (신규 파일만, 문제 없음)

---

## Task 14: team/approval.py

### 파일
- 생성: `07_코드/team/approval.py`
- 생성: `07_코드/tests/test_approval.py`

### 구현 내용
계획서 Step 1(테스트)과 Step 3(구현) 코드를 그대로 옮겼다. 수정 사항 없음.
- `format_decision_message(result) -> str`
- `send_approval_request(result) -> Optional[int]`
- `poll_approvals(pending, deadline_hhmm="15:20", poll_interval=10, execute_fn=None) -> dict`

### 테스트 결과
```
cd 07_코드 && /usr/bin/python3 -m pytest tests/test_approval.py -v
→ 3 passed
```

### 커밋
`1705656` feat: 텔레그램 승인 - inline 버튼, long polling, 15:20 만료
- staged: `07_코드/team/approval.py`, `07_코드/tests/test_approval.py` (신규 파일만, 문제 없음)

---

## Task 15: scheduler 연동 + sell_agent 확장

### 파일
- 수정: `07_코드/scheduler.py` (phase_universe / phase_team / phase_approve 추가, argparse choices +
  `--dry-run`/`--live` 추가)
- 수정: `07_코드/agents/sell_agent.py` (`check_domestic`이 `position_exit_policy` 우선 참조)
- 생성: `07_코드/tests/test_scheduler_team.py`

### 사전 수정 파일 문제와 격리 방법 (중요)

`scheduler.py`와 `agents/sell_agent.py`는 작업 시작 전부터 **다른 작업(analysis/macro 에이전트,
펀더멘털 매도 조건 `_check_fundamental_sell`)으로 인한 커밋되지 않은 수정**이 이미 존재했다.
`git add 07_코드/scheduler.py` 처럼 파일 전체를 스테이징하면 이 무관한 기존 수정까지 이번 커밋에
섞여 들어가므로, 다음과 같은 방법으로 **내가 추가한 변경분만** 커밋 인덱스에 반영했다.

1. `git show HEAD:<file>` 로 커밋된 깨끗한 베이스 버전을 확보.
2. 베이스 버전 위에 계획서의 Task 15 변경사항만 적용한 "commit 버전" 파일을 스크래치 디렉토리에 작성.
3. 현재 작업트리 파일(베이스 + 기존 미커밋 수정)에도 동일한 Task 15 변경사항을 적용한
   "final 버전" 파일을 작성.
4. `diff commit버전 final버전` 을 실행해 그 결과가 원래의 (내 작업 이전) `git diff` 결과와
   **완전히 동일함**을 확인 — 즉 "final 버전 − commit 버전 = 순수 기존 미커밋 수정분"임을 검증.
5. `git hash-object -w`로 commit 버전의 blob을 생성하고 `git update-index --add --cacheinfo`로
   해당 blob을 그 경로에 직접 스테이징 (작업트리 파일은 건드리지 않음).
6. `git diff --cached`로 스테이징된 내용이 오직 내 Task 15 추가분만 포함하는지 확인.
7. 작업트리 파일을 "final 버전"(기존 미커밋 수정 + 내 추가분 모두 포함)으로 덮어써서, 테스트가
   실제 통합된 코드에 대해 돌아가도록 함.
8. 커밋 후 `git status`로 `scheduler.py`, `agents/sell_agent.py`가 여전히 "M"(수정됨, 미스테이징)
   상태이고, 그 `git diff` 내용이 작업 시작 전과 완전히 동일한 기존 미커밋 변경분만 남아있음을 확인.

이 과정으로 기존 미커밋 작업(analysis/macro phase, `_check_fundamental_sell`)은 전혀 건드리지
않으면서 Task 15 변경만 정확히 커밋에 포함시켰다.

### scheduler.py 변경
계획서 Step 1/2 코드를 그대로 적용:
- `phase_universe()`, `phase_team(dry_run=True)`, `phase_approve()` 함수 추가 (phase_report() 아래,
  main() 위)
- argparse `--phase` choices에 `"universe", "team", "approve"` 추가
- `--dry-run`(기본 True) / `--live`(dry_run=False) 인자 추가
- main()의 분기에 `universe`/`team`/`approve` elif 추가

### sell_agent.py 변경 — 변수명 어댑테이션

계획서 Step 3의 예시 코드는 `positions` 변수를 가정했지만, 실제
`check_domestic`의 for 루프는 `bal.get("holdings", [])`를 직접 순회하며 루프 변수명은 `h`이다
(별도의 `positions` 변수가 존재하지 않음). 이를 확인 후 다음과 같이 어댑테이션했다:

```python
bal = trader.get_balance()
holdings = bal.get("holdings", [])
# 동적 매도 정책 우선 (position_exit_policy에 있는 종목)
from team.exit_policy import check_triggers
prices = {h["ticker"]: h["current_price"] for h in holdings}
dynamic_hits = {hit["ticker"]: hit for hit in check_triggers(prices)}
for h in holdings:
    ...
    if h["ticker"] in dynamic_hits:
        reason = dynamic_hits[h["ticker"]]["trigger"]
    elif pnl_rate >= TAKE_PROFIT_PCT:
        ...
```
`exit_policy.check_triggers`가 반환하는 각 hit dict의 키가 `"ticker"`/`"trigger"`임을
`team/exit_policy.py` 실제 구현을 읽어 확인 후 `reason`에 `trigger` 값(예: `"trailing_stop"`,
`"target"`, `"stop"` 등)을 대입했다. 이 `elif` 체인은 기존(미커밋) `_check_fundamental_sell`
호출보다 앞에 위치하도록 배치해 "동적 정책이 있으면 그것을 우선, 없으면 고정 룰 → 펀더멘털 조건"
순서를 지켰다.

### 테스트
`07_코드/tests/test_scheduler_team.py`는 계획서 Step 4 코드 그대로.

```
cd 07_코드 && /usr/bin/python3 -m pytest tests/test_scheduler_team.py -v \
  && /usr/bin/python3 -c "import scheduler; print('import OK')"
→ 1 passed, import OK
```

### 전체 회귀
```
cd 07_코드 && /usr/bin/python3 -m pytest tests/ -q
→ 56 passed
```
(Task 13 이전 기준 52개 + Task 14 approval 3개 + Task 15 scheduler_team 1개 = 56개, 일치)

### 커밋
`d236b89` feat: scheduler에 universe/team/approve phase 추가, sell_agent 동적 정책 연동
- staged: `07_코드/scheduler.py`, `07_코드/agents/sell_agent.py` (Task 15 변경분만),
  `07_코드/tests/test_scheduler_team.py` (신규)
- 커밋 후 두 파일 모두 `git status`에서 여전히 "M"으로 남아 있으며, `git diff` 결과가
  작업 시작 전 기존 미커밋 변경(analysis/macro phase, `_check_fundamental_sell`)과 완전히 동일함을
  확인했다 — 기존 미커밋 작업은 전혀 오염되지 않았다.

---

## 커밋 이력 요약

| 커밋 | 내용 |
|---|---|
| `3b87006` | Task 13 — orchestrator.py |
| `1705656` | Task 14 — approval.py |
| `d236b89` | Task 15 — scheduler phase 3개 + sell_agent 동적 정책 연동 |

## 편차 사항 요약

1. **[필수 교정]** `orchestrator._get_holdings_and_portfolio`: `bal.get("positions", [])` →
   `bal.get("holdings", [])`로 교정 (지시받은 대로).
2. **[어댑테이션]** `sell_agent.check_domestic`: 계획서의 `positions` 변수명 대신 실제 코드의
   `holdings`/`h` 변수를 사용하도록 조정. 로직(동적 정책 우선, 미등록 종목은 기존 고정 룰 유지)은
   계획서 의도와 동일.
3. 그 외 모든 코드는 계획서 원본 그대로 구현했으며, CJK(한자/일본어 가나) 오염 없음을 확인했다.

## 남은 주의사항
- `scheduler.py`, `agents/sell_agent.py`에는 여전히 이번 작업과 무관한 기존 미커밋 수정
  (analysis/macro phase, `_check_fundamental_sell`)이 남아 있다 — 의도적으로 그대로 두었다.
- Task 16/17에서 `run_cycle`, `format_decision_message`, `send_approval_request`,
  `poll_approvals`, `phase_universe`/`phase_team`/`phase_approve` 인터페이스를 그대로 사용할 수 있다.
