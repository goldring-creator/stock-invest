# Task 4~5 구현 보고 (2026-07-07)

## 범위
- Task 4: `team/universe.py` — 월간 유니버스 갱신 (시총 상위 50, 하드 필터 4종, 리스크 플래그 3종)
- Task 5: `team/scout.py` — 일일 후보 선별 (룰 점수 + 뉴스 스캔, 보유 종목 상시 포함)
- 실 API(pykrx/LLM) 스모크 테스트(Task 4 Step 5)는 지시에 따라 건너뜀. 모든 유닛 테스트는 monkeypatch로 pykrx/LLM을 스텁하여 네트워크 호출 없이 통과.

## 생성/수정 파일
- `07_코드/team/universe.py` (신규)
- `07_코드/tests/test_universe.py` (신규)
- `07_코드/team/scout.py` (신규)
- `07_코드/tests/test_scout.py` (신규)

## 실행 명령 및 결과

```
cd 07_코드 && /usr/bin/python3 -m pytest tests/test_universe.py -v
→ 3 passed

cd 07_코드 && /usr/bin/python3 -m pytest tests/test_scout.py -v
→ 3 passed

cd 07_코드 && /usr/bin/python3 -m pytest tests/ -v
→ 16 passed (Task 0~5 누적 전체)
```

## 커밋
- `95cd8c1` feat: 유니버스 갱신 — 시총 50 수집, 하드 필터 4종, 리스크 플래그 3종
  - `git add 07_코드/team/universe.py 07_코드/tests/test_universe.py`
- `c70721a` feat: 일일 스카우트 — 룰 점수 + 뉴스 스캔으로 후보 선별, 보유 종목 상시 포함
  - `git add 07_코드/team/scout.py 07_코드/tests/test_scout.py`

## 계획 대비 편차 (2건, 둘 다 계획서에 명시적으로 허용된 조정)

### 1. Task 4 — `volatility_pct` 어서션 완화
계획서 707번째 줄 부근 주석에서 미리 경고한 대로, `_risk_flags`가 반환하는 원시 변동성 값(85.0)은
`refresh_universe` 내부의 `_pct()` 백분위 변환을 거치므로 최종 저장값이 85.0과 정확히 같지 않을 수 있다.
계획서가 제시한 대로 해당 assert를
```python
assert hynix["volatility_pct"] == 85.0
```
대신
```python
assert hynix["volatility_pct"] >= 50.0
```
로 완화했다. 핵심 검증(상한가 이력·고변동성 종목이 `tradable=1`로 배제되지 않음, `limit_up_count_60d`가 그대로 보존됨)은 원안 그대로 엄격하게 유지했다.

### 2. Task 5 — `_seed_universe`의 watch 종목 INSERT 문 수정
계획서 원문의 헬퍼 함수:
```python
conn.execute(
    "INSERT INTO universe (snapshot_date, ticker, name, sector, "
    "market_cap_rank, tradable, momentum_state) VALUES "
    "('2026-07-01', ?, ?, ?, 0, 'range')".replace("?, ?, ?,", "?, ?, 40,"),
    (t, "관찰" + t))
```
이 SQL은 7개 컬럼(snapshot_date, ticker, name, sector, market_cap_rank, tradable, momentum_state)에
대해 VALUES 절이 6개 값만 제공하여 즉시 `sqlite3.OperationalError`(컬럼 개수 불일치)가 발생하는 명백한 오타였다.
의도(관찰 전용 종목 = market_cap_rank 40, tradable 0)를 그대로 살려 아래로 교체했다:
```python
conn.execute(
    "INSERT INTO universe (snapshot_date, ticker, name, sector, "
    "market_cap_rank, tradable, momentum_state) VALUES "
    "('2026-07-01', ?, ?, '기타', 40, 0, 'range')",
    (t, "관찰" + t))
```
`select_candidates`의 공개 인터페이스나 테스트가 검증하는 동작(관찰 종목이 candidates에서 제외되고 watch_signals에만 나타남)은 변경하지 않았다.

## CJK 오염 검사
`team/universe.py`, `tests/test_universe.py`, `team/scout.py`, `tests/test_scout.py` 4개 파일 전체를
한자(U+4E00~U+9FFF)·일본어 가나(U+3040~U+30FF) 스캔 — 검출 0건.

## 결론
Task 4, Task 5 모두 계획서의 공개 인터페이스(`refresh_universe`, `get_universe`, `select_candidates`)
그대로 구현 완료, 전체 테스트(16개) 통과, 각 태스크별 targeted 커밋 완료.
후속 Task 6(analysts)은 이번 작업 범위 밖.
