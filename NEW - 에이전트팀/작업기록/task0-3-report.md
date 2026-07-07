# Task 0~3 구현 보고서

작업 기준: `2026-07-07-구현계획.md` — Global Constraints + Task 0/1/2/3 섹션만 읽고 구현.
실행 파이썬: `/usr/bin/python3` (3.9.6). 모든 명령은 `07_코드/`에서 실행.

## 사전 준비

- pytest 미설치 상태였음 → `/usr/bin/python3 -m pip install --user pytest` 실행, pytest 8.4.2 설치됨.
- 저장소에는 이 작업과 무관한 기존 미커밋 변경사항(예: `07_코드/database.py`의 `analysis_summary`,
  `macro_context` 테이블 추가분, 다른 여러 파일 수정, 신규 폴더 등)이 이미 존재했음.
  이 변경사항은 어느 커밋에도 포함시키지 않았고, 작업 종료 시점까지 그대로 미커밋 상태로 남겨둠
  (`git status --short` 결과가 작업 전후 동일함을 확인).

## Task 0: 테스트 환경 준비

**생성 파일:**
- `07_코드/tests/__init__.py` (빈 파일)
- `07_코드/tests/conftest.py` (`tmp_db` fixture)

**테스트 명령:** `cd 07_코드 && /usr/bin/python3 -m pytest tests/ -v --collect-only`
**결과:** `collected 0 items` — 에러 없이 수집 0건 (기대대로 통과)

**커밋:** `396d6db` — "test: pytest 기반 테스트 환경 준비 (tmp_db fixture)"

**편차:** 없음.

---

## Task 1: DB 신규 테이블 5개

**생성/수정 파일:**
- 수정: `07_코드/database.py` (init_db()의 executescript 문자열 끝에 5개 테이블 추가)
- 생성: `07_코드/tests/test_database.py`

**테스트 절차:**
1. 실패 확인: `cd 07_코드 && /usr/bin/python3 -m pytest tests/test_database.py -v`
   결과: `test_new_team_tables_created` FAIL — `AssertionError: debate_log 테이블 없음` (계획대로 실패)
2. 구현 후 재확인: 동일 명령 → `2 passed`
3. 실 DB 적용: `cd 07_코드 && /usr/bin/python3 -c "import database; database.init_db(); print('OK')"`
   결과: `OK` (기존 테이블 무손실, CREATE IF NOT EXISTS만 사용)

**커밋:** `7a52542` — "feat: 에이전트팀 DB 테이블 5개 추가 (debate_log, decision_report, pipeline_event, universe, position_exit_policy)"

**편차 (절차상, 인터페이스 변경 없음):**
`07_코드/database.py`에는 이 작업과 무관한 기존 미커밋 변경사항(analysis_summary, macro_context 테이블)이
이미 작업 시작 전부터 파일에 존재했다. 계획의 `git add 07_코드/database.py` 명령을 그대로 실행하면
그 무관한 변경사항까지 이번 커밋에 함께 들어가 버리는 문제가 있어, 이를 피하기 위해
`git diff`로 이번 Task 1에서 추가한 부분만 골라낸 패치를 만들어 `git apply --cached`로 인덱스에만
부분 스테이징한 뒤 커밋했다. 커밋 결과물(파일 내용·테이블 정의·인터페이스)은 계획과 완전히 동일하며,
달라진 것은 "어떤 하위 diff를 스테이징했는가"라는 git 작업 방식뿐이다. 커밋 후 `git status`로
`07_코드/database.py`가 여전히 M(수정, 무관한 변경 잔존) 상태로 남아있음을 확인했다.

---

## Task 2: team/llm.py — LLM 래퍼

**생성 파일:**
- `07_코드/team/__init__.py` (빈 파일)
- `07_코드/team/llm.py`
- `07_코드/tests/test_llm.py`

**테스트 절차:**
1. 실패 확인: `cd 07_코드 && /usr/bin/python3 -m pytest tests/test_llm.py -v`
   결과: FAIL — `ImportError: cannot import name 'llm' from 'team'` (계획대로 실패, team 패키지 없음)
2. 구현 후 재확인: 동일 명령 → `5 passed`
   (`test_call_returns_text`, `test_call_logs_event`, `test_call_json_parses_fenced_block`,
   `test_call_json_retries_then_raises`, `test_budget_exceeded`)

**커밋:** `56a72a7` — "feat: LLM 래퍼 (Haiku/Sonnet 이원화, JSON 파싱, 일일 200회 상한)"
add 대상: `07_코드/team/`, `07_코드/tests/test_llm.py` (계획과 동일, 이 시점에 team/ 디렉토리는
untracked 신규 파일만 존재하여 무관한 변경 혼입 없음)

**편차:** 없음. 코드는 계획 원문을 그대로 전사했으며, `Optional[str]` 등 이미 3.9 호환 문법 사용.

---

## Task 3: team/events.py — 이벤트 발행

**생성 파일:**
- `07_코드/team/events.py`
- `07_코드/tests/test_events.py`

**테스트 절차:**
1. 실패 확인: `cd 07_코드 && /usr/bin/python3 -m pytest tests/test_events.py -v`
   결과: FAIL — `ImportError: cannot import name 'events' from 'team'` (계획대로 실패)
2. 구현 후 재확인: 동일 명령 → `3 passed`
   (`test_emit_inserts_event`, `test_save_debate_writes_log_and_event`,
   `test_save_decision_writes_report_and_event`)

**커밋:** `e433d63` — "feat: 파이프라인 이벤트·토론·결정 기록 모듈"
add 대상: `07_코드/team/events.py`, `07_코드/tests/test_events.py` (계획과 동일)

**편차:** 없음.

---

## 최종 검증

- 전체 테스트 재실행: `cd 07_코드 && /usr/bin/python3 -m pytest tests/ -v`
  결과: `10 passed` (Task 1: 2, Task 2: 5, Task 3: 3)
- 한자·일본어 가나 혼입 검사: 이번 작업에서 작성/수정한 8개 파일
  (`tests/__init__.py`, `tests/conftest.py`, `tests/test_database.py`,
  `team/__init__.py`, `team/llm.py`, `tests/test_llm.py`, `team/events.py`, `tests/test_events.py`)에 대해
  U+4E00~U+9FFF(한자), U+3040~U+30FF(가나) 범위 문자 스캔 실행 — 발견 없음.
- 커밋 후 `git status --short` 비교 결과, 작업 시작 전 존재하던 무관한 미커밋 변경사항 목록이
  작업 종료 후에도 동일하게 유지됨을 확인 (이번 작업이 다른 작업물을 스윕하지 않았음).

## 커밋 목록 (순서대로)

1. `396d6db` — Task 0
2. `7a52542` — Task 1
3. `56a72a7` — Task 2
4. `e433d63` — Task 3

## Task 4 이상

계획 파일의 Task 4(`team/universe.py`) 이후 섹션은 지시에 따라 읽지도 구현하지도 않았음.
