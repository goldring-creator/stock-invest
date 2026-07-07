# Task 16 — 실시간 대시보드 구현 보고서

## 생성 파일
- `dashboard/server.py` — 계획서 코드 그대로 구현 (stdlib `http.server`, ThreadingHTTPServer, 4개 라우트: `/`, `/events`, `/replay`, `/summary`)
- `dashboard/index.html` — 단일 파일, 외부 의존성 없음 (CSS/JS 인라인). 섹션 1~6 전체 구현

## 계획서 대비 구현 내용

### server.py
계획서의 코드 블록을 그대로 사용. 변경 없음.
- `ROOT = dashboard/`, `DB = 주식투자/08_데이터/stock.db`, `sys.path`에 `07_코드/` 추가 → `kis_trader.KisTrader` import 정상 동작 확인
- 엔드포인트 4개: `/`(index.html 서빙), `/events?after=<id>`, `/replay?run_id=<id>`, `/summary`

### index.html
계획서 섹션 1~6 + JS 골격을 기반으로 전체 구현. 실제 파이프라인 코드(`team/orchestrator.py`, `team/events.py`, `team/research.py`, `team/risk.py`, `team/fund_manager.py`)를 확인해 payload 구조를 맞춤:

- **stage_start**: `{"stage": "analysts|research|trader|risk|fund_manager"}` — orchestrator.py 실제 5단계 이름과 일치 확인 후 실행 사이클 바 데이터셋(`data-stage`)에 반영
- **message (토론)**: speaker 값 `bull/bear`(research.py), `risky/neutral/safe`(risk.py), `manager`(양쪽 합의 요약) — 아이콘 매핑 🐂/🐻/⚡/⚖️/🛡️/👔 전부 반영, 말풍선은 bull/risky는 좌측, bear/safe는 우측, neutral은 중앙, manager는 강조된 전체너비 다크 버블
- **decision**: `save_decision(run_id, ticker, "fund_manager", d)` → payload `{"stage": "fund_manager", "payload": d}`. `d`에는 `action`, `quantity`, `vetoed`, `veto_reason`, `constraints_applied` 키 존재 확인 → 결정 카드에 전부 매핑 (거부권 발동 시 빨간 배너, 제약사항 칩 리스트)
- **summary.balance**: `kis_trader.KisTrader.get_balance()` 반환 키 `cash`, `total_eval`, `total_pnl`, `holdings` 확인 → 계좌 평가액/현금 카드에 반영
- **llm_call**: 카운터만 집계 (payload 세부 구조 미확인이나 이벤트 타입 존재만으로 카운트 증가하도록 구현 — 계획서 골격과 동일)

### 디자인
- 크림 배경(`#f5f1e8`) + 모노스페이스 폰트 스택 + 검정 1px 보더 카드, 상승 초록(`#1a7f37`)/하락 빨강(`#c9302c`) 팔레트 적용
- 상단 티커 바: 다크 배경 + 빨간 LIVE 배지(펄스 애니메이션) + 가로 스크롤 종목 리스트
- 상태 카드 3장, 실행 사이클 바(5칸, 진행중 노랑/완료 초록), 토론 스트림(채팅 버블 + 자동 스크롤), 결정 카드(액션별 색상·거부권 배너·제약칩), 리플레이 바(드롭다운+재생 버튼+상태 텍스트)
- 반응형: `max-width: 1100px` 중앙 정렬, 640px 이하에서 상태 카드 1열로 전환

## 검증 결과

### Step 3: 서버 스모크 테스트
```
/usr/bin/python3 dashboard/server.py --port 8787
GET /events?after=0 → {"events": [], "last_id": 0}  (200)
GET /summary → {"runs": [], "tickers": [...실제 종목 8개...], "balance": {}}  (200)
GET / → 200 (index.html 서빙 확인)
```
- `pipeline_event` 테이블은 현재 비어있음(runs: []) — 이전 태스크(9~15) 실행 전이므로 정상. 실제 라이브 검증은 Task 17 dry-run과 함께 진행 예정.
- `daily_price` 테이블에서 실제 종목 8개(005930, 000660 등) 종가 정상 조회됨.
- 콘솔에 `urllib3 NotOpenSSLWarning` 1건 발생 — 시스템 환경(LibreSSL) 관련 경고이며 서버 코드와 무관, 응답에는 영향 없음.
- 서버는 검증 후 정상 종료(kill) 확인.

### Step 4: 브라우저 확인 (대체 검증)
- 외부 URL 스캔(`http://`, `https://`, `cdn.`, 외부 `src="..."`) 결과: 0건 — 완전 자체완결 파일 확인
- JS의 `fetch()` 호출 3곳(`/events`, `/summary`, `/replay`)이 server.py의 라우트 3곳과 정확히 일치 확인
- 실제 브라우저 렌더링(티커바 표시·리플레이 애니메이션·콘솔 에러 없음)은 육안 확인이 불가능하므로 **사용자 브라우저 확인으로 이관**. `http://localhost:8787` 접속 후 확인 권장.

### CJK 문자 검증
- `server.py`, `index.html` 전체 스캔 — 한자(U+4E00-9FFF), 일본어 가나(U+3040-30FF) 0건.

## 편차 (Deviation)
- 계획서 코드/스펙 그대로 구현, 편차 없음.
- `llm_call` 이벤트의 payload 세부 필드는 team/llm.py 발행 코드를 별도로 확인하지 않았으나, JS는 이벤트 타입 존재만으로 카운터를 증가시키므로 필드 구조와 무관하게 동작.

## Git
- `git add dashboard/` (타겟 지정, `-A`/`.` 미사용)
- 커밋 메시지: `feat: 실시간 대시보드 — 이벤트 폴링, 토론 스트림, 리플레이 모드`
