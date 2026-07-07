# 대시보드 관제실 뷰 — 구현 리포트

파일: `dashboard/index.html` (단일 파일, 완전 자체 완결)
서버: `dashboard/server.py` (변경 없음, 읽기 전용 재사용)
커밋: `5c3709b` (feature/trading-agent-team) — 이 파일만 커밋

---

## 1. 파일 구조

단일 HTML. 외부 리소스 0개. 3개 영역 + 인라인 CSS/JS.

- `<head><style>` — 전체 스타일. 다크 네온 관제실 톤(`--bg #05070e`, `--neon`, `--green`, `--red`, `--amber`, `--gold`). 스캔라인/비네트 오버레이는 `body::after`.
- 상단 `.board` — LED 도트매트릭스 전광판
  - `.board-top`: 펄스 ● LIVE 배지, 타이틀, 현재 단계명(`#stageName`, 도트매트릭스 글로우), run id, 시계
  - `.stats`: 4개 타일 — 계좌 평가액 / 현금 가용 / 오늘 결정 / LLM 호출. 숫자는 count-up.
  - `.tickers`: 관심종목 마퀴 스트립, 네온 ▲/▼
  - 도트매트릭스 룩: `.board::before` 라디얼그라디언트 점격자 + `.dm` 클래스의 다중 text-shadow 글로우 + 스캔라인.
- 중앙 `.floor-wrap > .floor(스크롤) > .floor-inner(relative)` — 픽셀 사무실 바닥
  - 바닥 격자무늬(repeating-linear-gradient), 팀 클러스터가 좌→우 파이프라인 순서로 배열, 팀 사이 점선 커넥터(`.conn ▸`).
  - `.packet-layer`가 floor-inner 안에 절대배치 → 패킷은 스크롤 좌표계 공유.
- 하단 `.bar` — RUN 드롭다운 + `▶ 재생` 버튼 + LIVE 토글(스위치) + 상태 텍스트.
- `<script>` — 데이터/렌더 로직.

### 픽셀 캐릭터
`sprite(hair, shirt)` 함수가 인라인 SVG(`shape-rendering="crispEdges"`, viewBox 16×18, rect 픽셀)로 사람 생성. 역할별 머리/셔츠 색. idle vs working 상태: `.desk.active` → 스프라이트 bob + 양팔(`.arm-l/.arm-r`) 타이핑 애니메이션 + 모니터 글로우/스캔.

각 데스크 유닛: 말풍선(`.bubble`, 위쪽 타이핑) · 캐릭터(`.char`) · 책상+모니터(`.table/.monitor`) · 명패(`.plate`) + 결과칩(`.chip`). 승인 데스크는 캐릭터 대신 `.term-screen` 📱 터미널.

---

## 2. 데스크 레지스트리 + renderEvent

### 레지스트리 (JS 단일 진실원천)
- `TEAMS`: 6개 팀(애널리스트팀 4+팀장 / 리서치팀 Bull·Bear+팀장 / 트레이더 / 리스크팀 3+팀장 / 펀드매니저 / 승인)을 선언 → `buildFloor()`가 DOM 생성, `deskEls[id]`(root/bubble/monitor/chip/char/termMsg)와 `teamEls[stage]` 캐시.
- `STAGE_DESKS`: 스테이지 → 밝힐 데스크 id 배열.
- `STAGE_ANCHOR`: 스테이지 → 패킷 종단 데스크(analysts→analyst-mgr, research→research-mgr, trader→trader, risk→risk-mgr, fund_manager→fund-mgr, approval→approval).
- `ANALYST_DESK`: analyst_fundamental/sentiment/news/technical → 해당 데스크.
- `speakerToDesk(stage, speaker)`: manager는 stage로 팀장 좌석 분기(analysts/research/risk/fund_manager), bull·bear·risky·neutral·safe·trader는 동일 id.

### renderEvent(ev) — 리플레이·라이브 공통 단일 진입점
payload(JSON 문자열) 파싱 후 event_type 분기, **Promise 반환**:
- `stage_start` → `onStageStart`: 전체 dim → 해당 팀/데스크 활성, 전광판 단계명 갱신, 직전 anchor→현재 anchor로 `flyPacket` 핸드오프.
- `message` → `onMessage`: `speakerToDesk`로 데스크 찾아 활성화 + `typeInto`(타이핑).
- `decision` → `onDecision`:
  - `analyst_*` → 해당 애널리스트 데스크에 stance/score 칩 + summary 타이핑.
  - `trader` → 트레이더 데스크에 BUY/HOLD/SELL+수량 칩 + rationale.
  - `fund_manager` → 결정 카운트 count-up, fund-mgr 칩, 전광판에 `티커 · ACTION`(색상 전환), rationale/거부사유 타이핑, `flyPacket(fund-mgr→approval)` 후 텔레그램 터미널 점등(거부 시 red flash + "거부됨").
- `llm_call` → LLM 카운터 +1 count-up.
- `order` → 트레이더 칩, `approval` → 터미널 상태, `error` → 해당 anchor 데스크 red flash, 미지 타입은 무시.

### 핵심 애니메이션 함수(모두 wired)
- `countUp(el,to,suffix)` — requestAnimationFrame ease-out 후두두.
- `typeInto(deskId,text)` — 문자수 기반 가변속도 타이핑, 토큰으로 중복 호출 취소, caret 깜빡임.
- `flyPacket(fromId,toId)` — floor 기준 좌표 계산, CSS transform transition(.78s), 방향 회전 트레일, transitionend/타임아웃 정리.

### 리플레이 vs 라이브
- 리플레이: `/replay?run_id=`→ 순차 `await renderEvent` + `await sleep(400)` (타이핑·패킷 완결 후 진행) → 시네마틱. 재생 중 `replaying=true`로 폴링 정지.
- 라이브: 1초마다 `/events?after=lastId`, 이벤트별 렌더(fire-and-forget)+120ms 간격, lastId 전진. LIVE 토글로 on/off.
- 드롭다운은 `/summary`의 `runs`에서 채우며 최신 run 기본 선택.

---

## 3. 검증 출력

- 서버 스모크(포트 8788):
  - `GET /` → HTML (`<!DOCTYPE html> ... lang="ko"`)
  - `GET /replay?run_id=DEMO-005930` → **18 events** JSON
- 자체 완결 grep: `grep -nE 'https?://|cdn|src="//|@import url\(' dashboard/index.html` → **clean** (외부 URL 없음)
- CJK 스캔(U+4E00–9FFF, U+3040–30FF): **clean: no CJK ideographs / kana** (파일 내 한자/가나 0)
  - 참고: DEMO 데이터 event id 7 content에 `向`(U+5411) 한자가 있으나 이는 DB 런타임 데이터이며 HTML 파일에는 없음. 제약(파일 내 한자 금지) 충족.
- 정적 sanity: `/events` `/summary` `/replay` 각 1회 참조, `renderEvent`/`countUp`/`typeInto`/`flyPacket` 함수 각 1개 존재 확인.
- 커밋: `5c3709b`, 1 file changed (dashboard/index.html만). 트리의 기존 미커밋 07_코드 작업은 건드리지 않음.

---

## 4. 브라우저에서 눈으로 확인할 것

1. `DEMO-005930` 재생 시 상단 전광판 단계명이 애널리스트→리서치→트레이더→리스크→펀드매니저로 바뀌고, 마지막에 `005930 · BUY`로 초록 전환. 오늘 결정 1, LLM 카운터는 이 데모엔 llm_call 이벤트가 없어 0 유지(정상).
2. 데스크→데스크로 빛나는 데이터 패킷이 날아가고(핸드오프), 받는 팀/데스크가 네온으로 점등. 마지막 패킷은 펀드매니저→📱 텔레그램 터미널로 날아가 터미널이 초록 점등("BUY 5주 / 전송 완료").
3. 말풍선 타이핑(caret 깜빡임), 활성 캐릭터 타이핑 손동작·모니터 스캔라인, 관심종목 마퀴 네온 ▲/▼, 계좌 평가액·현금 count-up 후두두, 좌우 스크롤이 페이지 가로스크롤 없이 floor 안에서만 발생하는지.

주의: 관심종목 ▲/▼ 등락률은 전일 종가 데이터가 없어 티커 해시 기반 의사값(쇼케이스 연출용)이며 실제 등락이 아님.
