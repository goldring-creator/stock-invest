# 대시보드 따뜻한 사무실 무드 개편 리포트

파일: `dashboard/index.html` (단일 파일, 자체 완결) · 커밋: `b948ca7`

## 아트 디렉션
다크 네온 관제실 → 따뜻한 플랫 일러스트 사무실. 밝은 원목 바닥(반복 그라디언트 우드 플랭크 + 좌상단 자연광 워시), 뉴트럴 벽, 부드러운 그림자. 캐릭터는 좌석에 앉은 플랫 일러스트 인물(SVG, 픽셀 아트 아님)로 idle/working 상태 구분. 스캔라인·비네트 오버레이 제거.

## 레이아웃 (존 배치)
`#floor .floor-inner`를 3개 수직 존을 가로로 늘어놓은 flex로 재구성 (min-width 1680px → 파노라마 와이드, 넘치면 `.floor` 안에서만 가로 스크롤; body는 가로 스크롤 없음).

- **LEFT — 분석(ANALYSIS)**: 위 애널리스트팀(펀더멘털/센티먼트/뉴스/테크니컬 + 팀장 5데스크), 아래 리서치팀(Bull 🐂 / Bear 🐻 + 팀장). 세로로 스택.
- **CENTER — 실행(EXECUTION)**: 트레이더 데스크. 존은 세로 가운데 정렬(양쪽 팀에서 수렴).
- **RIGHT — 결정(DECISION)**: 위 리스크팀(공격/중립/보수 + 팀장), 중간 펀드매니저, 아래 텔레그램 승인 터미널.
- **FAR RIGHT**: 보유종목 시세 보드(별도 flex 형제, `#floor` 밖).
- 존 헤더 라벨(`.zone-head`) + 존 사이 흐름 화살표(`.flow .arw`, drift 애니메이션).

## 파티션(칸막이) / 맥북 SVG
- **파티션**: 각 `.team`을 반투명 큐비클 패널로 스타일 — 라운드 상단, `::before`로 대각선 패브릭 텍스처, inset 하이라이트 + 소프트 그림자. `lit` 상태에서 팀 액센트 색(`--tc`/`--tcbg`, `TEAM_ACCENT` 맵)으로 테두리·배경 강조. 팀 라벨은 알약형 칩.
- **맥북**: 인라인 SVG `macbook()` — 실버 클램셸(라운드 리드 베젤 + 얇은 원근 베이스 슬랩 + 트랙패드 노치), 어두운 스크린, 리드에 은은한 애플형 로고(원+잎). `working` 상태(`.desk.active`)에서 스크린이 파랗게 켜지고 로고 글로우 + 스캔라인 애니메이션, `err`에서 붉게 점멸. 기존 `rec.monitor`는 이제 `.mac-screen` 요소를 가리키도록 유지.
- **인물**: `sprite(hair, shirt)` — 의자 등받이 + 어깨/토르소(셔츠색) + 목/머리/헤어캡 + 눈·미소, 타이핑 팔(`arm arm-l`/`arm-r` 클래스 유지 → 기존 타이핑 애니메이션 재사용).

## 기존 JS 보존 (데이터 흐름 무변경)
`renderEvent(ev)` 및 6개 이벤트 타입 핸들러(stage_start/message/decision/llm_call/order/approval/error) 전부 그대로 유지. 데스크 레지스트리(`TEAMS`, `STAGE_DESKS`, `STAGE_ANCHOR`, `ANALYST_DESK`, `speakerToDesk`)와 데스크 ID는 변경 없음 — **DOM 재구성은 `buildFloor`만 존 컨테이너로 바꿔 데스크 ID/레코드 구조(`deskEls`, `teamEls`)를 100% 보존**했으므로 레지스트리 수정 불필요. 폴링 엔드포인트 4종(`/events?after=`, `/replay?run_id=`, `/summary`, `/held_prices`)·주기(1s/5s/10s)·리플레이 순차(400ms)·팩킷 비행·count-up rAF 모두 동일. `flyPacket`에 `floor.scrollLeft` 보정만 추가(가로 스크롤 상황에서 좌표 정확도).

- **보유종목 패널**: 데이터 로직·페이지네이션(5개씩)·회전(4s)·도트 인디케이터 그대로. rowHtml만 재작성 — 코드/한글명 2줄 표시. **price ≤ 0 행은 "0원" 대신 `—` + "해외/미지원" 표기**(NVDA/MSFT 등).

## 한글 종목명
`STOCK_NAMES` 맵(005930 삼성전자 / 000660 SK하이닉스 / 012450 한화에어로스페이스) + `stockLabel(code, name)` 헬퍼(payload `name` 우선, 없으면 맵, 그래도 없으면 코드). 적용처: 상단 티커 스트립, 펀드매니저 결정 시 상태 스크린(`005930 삼성전자 · BUY`), 보유종목 보드 행.

## 검증 결과
- 서버 스모크(port 8791): `/` HTML 정상, `/replay?run_id=DEMO-005930` → **18 events**, `/summary` 키 `['balance','runs','tickers']` 정상.
- 자체 완결 grep `https?://|cdn|@import url\(|src="//"` → **CLEAN** (외부 참조 없음).
- CJK/가나 스캔(U+4E00–9FFF, U+3040–30FF) → **0 hits**.
- server.py·07_코드 무수정, DB 읽기 전용 유지. `git show --stat` → dashboard/index.html 단일 파일만 커밋.

## 브라우저에서 확인할 3가지
1. **리플레이 시네마틱**: RUN에서 DEMO-005930 재생 → 좌(분석)→중(트레이더)→우(리스크→펀드매니저→텔레그램)로 문서 팩킷이 날아가고, 말풍선 타이핑이 잘리지 않고 줄바꿈되는지.
2. **한글 종목명**: 티커 스트립·펀드매니저 최종 결정 시 상태 스크린에 `005930 삼성전자` 형태로 표시되는지.
3. **와이드 캔버스 + 파티션**: 플로어가 뷰포트보다 넓을 때 페이지 본문이 아니라 플로어 안에서만 가로 스크롤되는지, 팀 큐비클 파티션과 맥북(활성 시 파란 스크린 글로우)이 의도대로 보이는지. (+ 보유종목 패널에서 해외 티커가 "해외/미지원"으로 뜨는지)

---

## 팀장 계층배치·실행존 여백 (커밋 `c92f148`)

### 배경
애널리스트팀·리서치팀·리스크팀은 팀장(팀 리드) 데스크가 팀원 데스크와 한 줄(`.desks` flex row)에 나란히 놓여 있어서 팀 내 위계가 시각적으로 드러나지 않았다. 또한 실행(EXECUTION) 존은 트레이더 데스크 하나만 들어 있는데도 존 박스가 다른 존과 같은 높이로 늘어나(`align-items: stretch`) 하단에 긴 빈 공간이 남았다.

### 1) 팀장 상단 · 팀원 하단 2단 배치
`buildTeam(team)`에서 `team.desks`를 순회하며 `mgr: true` 데스크 1개를 `leader`로, 나머지를 `members`로 분리한 뒤:
- `leader && members.length`인 팀(애널리스트/리서치/리스크)만 **리드 행**(`.desks` 컨테이너, 팀장 1개만 포함·가운데 정렬)을 먼저 만들고, 그 아래 **멤버 행**(`.desks` 컨테이너, 나머지 팀원)을 추가 — `.team`이 이미 `flex-direction: column`이라 DOM 순서만으로 상/하 배치가 된다.
- 리더가 없거나(트레이더/펀드매니저) 팀원이 없는 팀(펀드매니저 단독 팀장)은 기존처럼 단일 행 그대로 유지.
- **데스크 id·`deskEls`·`DESK_TEAM`·`teamEls` 매핑은 전혀 손대지 않음** — `buildDesk(d)` 호출과 등록 로직 그대로 재사용, DOM 트리에 붙는 위치만 바뀜. 따라서 `flyPacket`(id 기반 좌표 조회), `speakerToDesk`(id 반환), `ANALYST_DESK`(stage→id 맵), `STAGE_DESKS`/`STAGE_ANCHOR` 전부 그대로 정상 동작.
- CSS: `.desks + .desks { margin-top: 6px; }` 로 리드 행과 멤버 행 사이 여백만 살짝 추가. 기존 `.desks { align-items: flex-start; }` (캐릭터 높이 정렬 고정)는 두 행 모두에 그대로 적용되므로 유지.

### 2) 실행 존 여백 제거 + 위치
`.zone.center`에 `align-self: center`를 추가해 `.floor-inner`(기본 `align-items: stretch`)의 늘어남을 무시하고 **콘텐츠(존 헤더 라벨 + 트레이더 데스크)만큼만 박스 높이가 잡히도록** 변경. `align-self: center`이므로 늘어난 분석/결정 존 사이에서 세로 가운데에 위치해 좌→중→우 흐름이 자연스럽게 이어진다. 기존에 수동으로 넣었던 `.zone.center .team { margin-top: 40px; }` 보정값은 제거(더 이상 필요 없음 — align-self가 위치를 잡아줌). 흐름 화살표(`.flow`)는 원래부터 `align-self: center`라 그대로 정렬 유지.

### 3) fitFloor 재보정 (스케일 재계산)
애널리스트/리서치/리스크 팀이 2행 구조가 되며 디자인 높이가 늘어나므로, `buildFloor()` IIFE 끝에서 `.floor`(스케일 대상 캔버스) 높이를 일시적으로 `auto`로 풀어 실제 렌더링된 콘텐츠 높이(`getBoundingClientRect().height`)를 측정 → `DESIGN_H = Math.max(760, neededH)`로 갱신 → 다시 `px`로 고정 → `fitFloor()` 호출. 하드코딩된 760px 상수 대신 실제 콘텐츠 높이 기준으로 스케일을 계산하므로, 2행 팀 구조로 늘어난 높이도 정확히 반영되어 뷰포트에 맞춰 축소되고 스크롤이 생기지 않는다.

### 검증
- 서버 스모크(port 8795): `/` → 200, `/replay?run_id=DEMO-005930` → **21 events** 정상.
- 자체 완결 grep(`https?://|src="http|@import|googleapis|gstatic`) → **CLEAN**.
- CJK/가나 스캔(U+4E00–9FFF, U+3040–30FF) → **0 hits**.
- 정적 점검: 애널리스트/리서치/리스크 3팀 모두 `buildTeam`에서 leader 행 + member 행으로 분리됨 확인, `TEAMS`/`STAGE_DESKS`/`STAGE_ANCHOR`/`ANALYST_DESK`/`speakerToDesk` 원본 그대로(데스크 id 무변경), 실행존 CSS에 `align-self: center` 반영, `DESIGN_H` 동적 재계산 로직 추가 확인.
- `server.py`, `07_코드` 디렉터리 무수정. `git show --stat c92f148` → `dashboard/index.html` 단일 파일만 변경(45 insertions, 9 deletions).

---

## 레이아웃 압축·말풍선 수정 (커밋 `d0bc4a8`)

기존 개편본이 가로 `min-width:1680px` + 세로로 매우 긴 DECISION 존 때문에 양쪽 스크롤이 생기던 문제, DECISION 존이 지나치게 늘어져 보이던 문제, 디베이트 중 말풍선이 서로 겹치고 화면 오른쪽에서 잘리던 문제 세 가지를 파일 하나(`dashboard/index.html`)만 수정해 해결했다. `server.py`·`07_코드`는 손대지 않았다.

### 1) 한 화면 맞춤 — scale-to-fit
- DOM 구조를 `.mid-row > .floor-wrap(뷰포트 슬롯, position:relative; overflow:hidden) > .floor(고정 디자인 캔버스 1500×760, position:absolute)`로 재구성. `.floor` 안의 `#floor`(`.floor-inner`)는 `width:100%; height:100%`로 캔버스를 꽉 채운다.
- JS `fitFloor()`가 `floor-wrap`의 실제 `clientWidth/clientHeight`를 읽어 `s = min(w/1500, h/760)`(0.35~1.6로 클램프)를 계산하고, `.floor`에 `left/top`(중앙 정렬 오프셋)과 `transform: scale(s)`를 적용한다. `window.resize`·`window.load`·빌드 직후·초기 로드 시 각각 호출.
- `html, body`를 `height:100%; overflow:hidden`으로 바꿔(기존 `min-height:100vh; overflow-x:hidden`) 페이지 자체가 세로로도 절대 스크롤되지 않게 고정. 상단 상태바+티커, 하단 리플레이 바는 그대로 전체 폭 유지, 보유종목 패널은 우측에 고정 폭(250px)으로 도킹 — 오직 오피스 플로어만 스케일된다.
- **flyPacket 좌표 보정**: `getBoundingClientRect()`는 스케일 적용 후(화면 px) 값을 돌려주지만, 팩킷 자신의 `transform: translate()`는 스케일 조상 안쪽(로컬 px) 좌표계에서 동작한다. 그대로 쓰면 이중 스케일링이 나므로, 화면 px 차이를 `curScale`로 나눠 로컬 px로 환산한 뒤 팩킷에 적용하도록 수정: `ax = (ea.left - fi.left + ea.width/2)/s - 12` 형태. 기존의 `floor.scrollLeft` 보정은 더 이상 가로 스크롤이 없으므로 제거.

### 2) DECISION 존 압축
- `.zone` 간격 `gap:26px → 12px`(DECISION은 `10px`), `justify-content: flex-start → center`(분석/결정 존 모두 중앙 정렬로 바꿔 위쪽에 몰리고 아래가 텅 비는 현상 제거).
- `.floor-inner` 패딩 `30px 40px 26px → 14px 22px 12px`, 존 사이 `gap: 46px → 22px`.
- `.team` 파티션 패딩 `14px 18px 12px → 9px 14px 8px`, 라벨 마진/패딩 축소.
- `.desk` 폭 `108px → 100px`(mgr `112→104`), 데스크 상단 여백(말풍선 공간) `padding-top: 60px → 46px`, `.desks` 데스크 간 `gap: 18px → 14px`, 네임플레이트 상단 마진 `9px → 6px`.
- 결과: 리스크팀 → 펀드매니저 → 텔레그램이 촘촘히 쌓이고, 좌측 분석 존과 우측 결정 존의 체감 높이가 비슷해져 3존 파노라마가 균형 잡힌 컴팩트한 형태가 됨. (스케일-투-핏이 안전망이라 정확한 픽셀 균형이 아니어도 화면을 절대 벗어나지 않음.)

### 3) 팀별 단일 말풍선 + 겹침/잘림 방지
- **팀당 활성 말풍선 1개**: 데스크 등록 시 `DESK_TEAM[deskId] = team.stage` 맵을 만들고, `lastBubbleDesk[team]`으로 각 팀에서 마지막으로 말풍선을 띄운 데스크를 추적. 새 화자가 말할 때(`showBubbleExclusive`) 같은 팀의 이전 화자 말풍선을 `show` 클래스 제거로 페이드아웃하고 타이핑 토큰을 증가시켜 진행 중이던 타이핑도 중단시킨 뒤, 새 화자의 말풍선만 보여준다. `onMessage`(리서치 Bull→Bear→팀장, 리스크 공격→중립→보수→팀장 등 실시간 메시지)와 `onDecision`의 애널리스트/트레이더/펀드매니저 분기 모두에 동일하게 적용. `clearBoard()`에서 `lastBubbleDesk = {}`로 리셋. "활성 상태"(타이핑 중 bob/scan 애니메이션)는 데스크별로 그대로 유지되어 누가 말하는 중인지는 계속 보임.
- **폭 제한 + 클램프**: `.bubble` 폭을 `176px 고정 → 220px(최대 240px)`로 변경, 패딩 확대(`9px 12px`)로 텍스트가 가장자리에 닿지 않게 함. `overflow-wrap: anywhere` 유지로 줄바꿈 보장.
- **좌측 오픈(flip)**: `positionBubble(deskId)`가 데스크 중심 X좌표 + 말풍선 절반 폭(스케일 반영 `120*curScale`)이 플로어 우측 경계를 넘는지 검사해 `.bubble.flip` 클래스를 토글. `.flip`은 `left:auto; right:0`으로 말풍선의 오른쪽 끝을 데스크 오른쪽 끝에 맞춰 왼쪽으로 펼쳐지도록(화살표 위치도 함께 이동) 해, 존/화면 오른쪽에서 절대 잘리지 않는다.

### 검증
- 서버 스모크(port 8792): `/` HTTP 200, `/replay?run_id=DEMO-005930` → **18 events** 정상.
- 자체 완결 grep `https?://` → **CLEAN**(외부 참조 없음).
- CJK/가나 스캔(U+4E00–9FFF, U+3040–30FF) → **0 hits**.
- 정적 점검: `renderEvent`의 6개 이벤트 타입(stage_start/message/decision/llm_call/order/approval/error) 핸들러, 데스크 레지스트리(`TEAMS`/`STAGE_DESKS`/`STAGE_ANCHOR`/`ANALYST_DESK`/`speakerToDesk`), 보유종목 패널 폴링(10s)·페이지네이션(5개씩)·회전(4s)·도트 인디케이터 모두 무변경 확인.
- `server.py`·`07_코드` 무수정, `git add dashboard/index.html`(단일 파일)로만 커밋.
- 커밋: `d0bc4a8` — "fix: 대시보드 한 화면 맞춤(scale-to-fit)·결정존 압축·말풍선 겹침/잘림 해결"

## 라벨정렬·하단정렬·브리핑피드

세 가지 레이아웃 개선. 커밋: `9edbc62`.

### 1) 존 헤더 라벨 3개 수평 정렬
기존 `.zone { justify-content: center }`(각 존을 세로 가운데 정렬)라 존별 콘텐츠 높이가 달라 "분석·ANALYSIS/실행·EXECUTION/결정·DECISION" 헤더가 서로 다른 높이에 위치했다. `.zone`, `.zone.center`, `.zone.decision` 모두 `justify-content: flex-start`로 바꿔 세 헤더를 동일한 최상단 라인에 정렬. 이후 정렬 기준이 위로 이동하면서 중앙(트레이더 단일 데스크)과 우측(리스크팀→펀드매니저→텔레그램 스택)이 헤더 바로 아래 뜬 채로 어색해지지 않도록 `.zone.center .team { margin-top: 40px }`, `.zone.decision .team:first-child { margin-top: 6px }`로 보정해 좌→중→우 파이프라인이 시각적으로 자연스럽게 흐르도록 함.

### 2) 오피스 플로어 하단 정렬(보유종목 패널과 바닥선 맞춤)
`fitFloor()`의 세로 배치를 가운데 정렬 `(h - DESIGN_H*s)/2`에서 하단 정렬 `Math.max(0, h - DESIGN_H*s - bottomGap)`(`bottomGap = 10px` 여유)로 변경. 가로 정렬(`left`)은 그대로 가운데 유지 — 세로 앵커만 변경하라는 요구사항 그대로 반영. 이로써 플로어가 살짝 아래로 내려가고, 바닥의 아래쪽 끝이 오른쪽 보유종목 패널의 아래쪽 끝과 같은 선에 맞춰진다. `flyPacket`/`positionBubble`은 매 호출 시 `getBoundingClientRect()`로 실제 렌더링된 위치를 읽어 좌표를 계산하므로(사전에 "가운데 정렬"을 가정한 상수가 없음) 앵커를 하단으로 바꿔도 패킷 비행·말풍선 위치 계산에 영향 없음을 확인.

### 3) "실시간 브리핑" 통합 발언 피드 패널 신설
헤더(`.board`)와 오피스 플로어 사이(`.mid-row` 앞)에 다크 헤더 톤과 통일된 새 밴드 `.briefing-panel`을 추가. 헤더에 "🗞 실시간 브리핑" 타이틀 + 라이브 점(pulse 애니메이션 재사용) + "최근 5건" 힌트, 본문은 고정 높이(108px, 최근 5줄 분량)의 스크롤 컨테이너.

- **훅 위치**: `onMessage(p, ticker)` 최상단에 `pushFeed(p.stage, p.speaker, p.content)` 한 줄 추가. 기존 데스크 말풍선 로직(`speakerToDesk`/`showBubbleExclusive`/`positionBubble`/`typeInto`)은 그대로 두고, 피드에도 "추가로" 밀어넣기만 한다.
- **화자→라벨/색상 매핑**: `FEED_MAP` 테이블 — `analysts|manager`→🔎 애널리스트(blue), `research|bull`→🐂 Bull(green), `research|bear`→🐻 Bear(red), `research|manager`→⚖ 리서치팀장(gold), `risk|risky`→⚡ 공격형, `risk|neutral`→⚖ 중립형, `risk|safe`→🛡 보수형(amber 3종), `risk|manager`→🛡 리스크팀장(gold). 매핑에 없는 조합(예: `fund_manager|manager`)은 `STAGE_LABEL[stage]`(팀 라벨) + `TEAM_ACCENT[stage].c`(팀 액센트 색)로 폴백.
- **표시 로직**: `feedItems` 배열에 최대 50개까지 이력 보관(메모리 캡), 화면에는 `renderFeed()`가 최근 5개(`FEED_MAX`)만 렌더링, 최신이 맨 아래에 오도록 `body.scrollTop = body.scrollHeight`로 자동 스크롤. 오래된 항목일수록 `opacity`를 0.16씩 낮춰(최소 0.42) 살짝 바래 보이게 함.
- **리셋**: `clearBoard()`(리플레이 재생 시작 시 호출되는 지점)에 `clearFeed()` 호출을 추가해 런/리플레이가 (재)시작될 때 피드도 함께 비워짐.
- **레이아웃 영향**: 피드 패널은 고정 높이(CSS)라 데이터가 쌓여도 `.mid-row` 높이가 변하지 않음 — `fitFloor()`는 기존과 동일하게 `load`/`resize` 시점에 `.floor-wrap`의 실측 `clientHeight`를 읽어 스케일을 재계산하므로, 새 패널이 차지한 공간만큼 자동으로 반영되어 한 화면 안에 스크롤 없이 들어간다(추가 JS 트리거 불필요).

### 검증
- 서버 스모크(port 8793): `/` HTTP 200, `/summary` 200, `/events?after=0` 200, `/held_prices` 200, `/replay?run_id=DEMO-005930` → **21 events** 정상.
- 자체 완결 grep(`http://`/`https://`/cdn 등) → **CLEAN**.
- CJK 한자·가나 스캔(U+4E00–9FFF, U+3040–30FF) 전체 파일 대상 → **0 hits**.
- 정적 점검: `justify-content: flex-start` 3곳, `briefing-panel`/`pushFeed`/`clearFeed`/`bottomGap` 모두 파일에 존재 확인. 기존 6종 이벤트 핸들러, 데스크 레지스트리, 보유종목 패널 폴링/페이지네이션/회전, scale-to-fit 로직 무변경.
- `server.py`·`07_코드` 무수정, `git add dashboard/index.html`(단일 파일)만 스테이징.
- 커밋: `9edbc62` — "feat: 존 라벨 정렬·플로어 하단정렬·실시간 통합 브리핑 피드 패널"

## 브리핑 폭 축소·보유패널 복원

전체 폭을 차지하던 🗞 실시간 브리핑 패널이 헤더와 중단 행(mid-row) 사이 별도 슬롯에 있어, 그 위 공간을 다 먹고 오른쪽 보유종목 패널(`.held-panel`)의 세로 높이가 짧아진 문제를 해결.

### DOM/flex 재구성
- 새 컨테이너 `.left-col`을 `.mid-row` 안에 추가: `flex:1; min-width:0; min-height:0; display:flex; flex-direction:column; gap:8px;`.
- `.briefing-panel`을 헤더(`.board`)와 `.mid-row` 사이의 독립 슬롯에서 꺼내 `.left-col` 내부, `.floor-wrap` 바로 위로 이동. `margin`을 `6px 16px 0`(전체폭 기준 좌우 여백)에서 `0 0 8px; width:100%`(컬럼 내부, 부모 폭에 맞춤)로 변경.
- `.floor-wrap`은 `.left-col`의 두 번째 자식으로 유지(`flex:1; min-width:0; min-height:0`, `min-height:0` 신규 추가 — flex 열 안에서 축소 가능하도록).
- `.held-panel`은 이제 `.left-col`의 형제로 `.mid-row` 최상위에 남음 — `.mid-row`의 `align-items: stretch`(기존 값, 무변경)에 의해 `.left-col`(브리핑+플로어 합산 높이) 전체 높이만큼 자동으로 늘어남 → 원래의 더 큰 높이로 복원.
- 결과 구조: `mid-row = flex row [ left-col( briefing-panel(고정높이) + floor-wrap(flex:1) ) | held-panel(전체높이) ]`.
- 미디어 쿼리(`max-width:900px`)에 `.left-col { width:100%; }` 한 줄 추가, 기존 `.mid-row{flex-direction:column}` 세로 스택 동작과 호환.

### fitFloor 재계산
- `fitFloor()` 로직 자체는 무변경 — 여전히 `floorWrapEl.clientWidth/clientHeight`를 실측해 `DESIGN_W/H`(1500×760) 대비 스케일을 계산하고 `load`/`resize`에 바인딩. `.floor-wrap`이 이제 `.left-col`(브리핑 아래) 안에 있으므로, 브리핑 패널이 차지한 높이만큼 `.floor-wrap`의 실측 `clientHeight`가 자동으로 줄어들어 별도 JS 수정 없이 정확히 재계산됨.

### 보존 확인
- `renderEvent`(replay+live), `flyPacket`, `pushFeed`/`clearFeed`(🗞 피드, 5줄 롤링·자동스크롤·리셋 시 클리어), 보유패널 폴링/페이지네이션/회전, 4개 엔드포인트(`/events`, `/replay`, `/summary`, `/held_prices`) 전부 DOM 위치 변경과 무관하게 로직 그대로.

### 검증
- 서버 스모크(port 8794): `/` HTTP 200, `/replay?run_id=DEMO-005930` → **21 events** 정상. 검증 후 서버 종료.
- 자체 완결 grep(`https?://`/cdn 등) → **CLEAN**.
- CJK 한자·가나 스캔(U+4E00–9FFF, U+3040–30FF) 전체 파일 대상 → **0 hits**.
- `git diff --stat` → `dashboard/index.html` 1 file changed(33 insertions, 19 deletions) — `server.py`·`07_코드` 무수정.
- 정적 확인: `.briefing-panel`이 `.left-col` 내부 `.floor-wrap` 바로 위에 위치, `.held-panel`이 `.left-col`의 형제(전체 높이 stretch), `fitFloor`가 `load`/`resize`에서 재계산되는 것 확인.
- 커밋: `3ff7a2c` — "fix: 실시간 브리핑 폭을 사무실 넓이로 축소·보유종목 패널 원래 높이 복원"

## 3컬럼 대칭 배치·브리핑 라이트톤

기존 mid-row 구조 `[left-col: (브리핑 밴드 위) + (사무실 플로어 아래) | 보유종목 시세(우)]`를 대칭적인 3컬럼 배치로 재구성. 커밋: `9b59dcb`.

### flex 재구성 (2컬럼 → 3컬럼)
- `.left-col` 래퍼(및 그 안에 브리핑을 세로로 쌓던 구조)를 완전히 제거. `.mid-row`의 직계 자식을 `.briefing-panel | .floor-wrap | .held-panel` 3개로 평탄화.
- `.briefing-panel`을 가로 밴드(`width:100%`, 사무실 위)에서 **세로 좌측 컬럼**(`flex:0 0 250px; width:250px`)으로 전환 — 우측 `.held-panel`(기존 `flex:0 0 250px`)과 동일한 폭·`mid-row` 전체 높이로 stretch(둘 다 `align-items:stretch` 유지)해 좌우 대칭.
- `.floor-wrap`은 기존 `flex:1` 그대로 유지 — 이제 브리핑 밴드가 위에서 사라져 3컬럼의 가운데 자리를 그대로 차지하며, 세로 공간도 브리핑 밴드(약 116px)가 빠지며 늘어남.
- 미디어 쿼리(`max-width:900px`)도 3컬럼에 맞게 갱신: `.briefing-panel{flex:0 0 220px;width:100%}`, `.floor-wrap{flex:1 1 auto;width:100%;min-height:260px}` — 세로 스택 시 브리핑(상)→플로어(중)→보유종목(하) 순.

### 브리핑 패널 라이트톤 리스타일
- 배경을 다크 스크린 그라디언트(`--screen`/`--screen2`)에서 밝은 종이 톤(`--panel`/`--panel2`, 헤더 바·리플레이 바와 동일 톤)으로 교체, 텍스트 컬러를 밝은 회백색(`#e9eef7`/`#dbe3f2`)에서 어두운 잉크색(`var(--ink)`/`var(--ink2)`)으로 전환. 라이브 점(`.bf-dot`)은 레드 계열 유지(`#d1495b`), 역할 태그(`.bf-tag`)는 팀 컬러(`FEED_MAP`) 유지 — 배경만 밝아지고 태그 색상 체계는 그대로.
- 세로로 좁아진 컬럼에 맞춰 각 줄(`.bf-row`)을 가로 한 줄 말줄임(`white-space:nowrap; text-overflow:ellipsis`)에서 **세로 스택**(태그 위 / 본문 아래, `white-space:normal; word-break:keep-all`)으로 바꿔 좁은 폭에서도 줄바꿈으로 전체 텍스트가 보이도록 함. 줄 사이 점선 구분선(`border-bottom: dashed`) 추가.
- `FEED_MAX`를 5 → **12**로 확대(`bf-hint`도 "최근 5건" → "최근 12건"), 오래된 줄의 페이드 감쇠율을 0.16 → 0.055로 완화(12줄이어도 최소 0.45 밝기 유지, 여전히 최신이 맨 아래·자동 스크롤).
- `pushFeed`/`clearFeed`/`onMessage` 훅 위치와 시그니처는 완전히 동일 — 스타일·표시 개수만 변경.

### fitFloor 재계산
- `fitFloor()` 함수 자체는 무수정 — `floorWrapEl.clientWidth/clientHeight`를 실측해 스케일을 계산하는 방식이므로, `.floor-wrap`이 3컬럼 구조에서 더 넓고(브리핑 밴드가 옆으로 이동해 가로 폭 일부 양보) 더 높은(브리핑 밴드가 위에서 사라져 세로 공간 회복) 새 치수를 `load`/`resize` 시점에 그대로 읽어 자동 재계산됨.

### 검증
- 서버 스모크(port 8796): `/` HTTP 200, `/replay?run_id=DEMO-005930` → **21 events** 정상. 검증 후 서버 종료.
- 자체 완결 grep(`https?://|href="http|src="http|@import|googleapis|fonts\.`) → **CLEAN**.
- CJK 한자·가나 스캔(U+4E00–9FFF, U+3040–30FF) 전체 파일 대상 → **0 hits**.
- 정적 확인: `left-col` 문자열이 파일에서 완전히 제거됨, `.mid-row`의 직계 자식이 `briefing-panel`/`floor-wrap`/`held-panel` 3개, `.briefing-panel`이 `--panel`/`--panel2` 배경 + `var(--ink)` 텍스트로 전환, `FEED_MAX=12`, `held-panel` 스타일·폴링/페이지네이션/회전 로직 무변경.
- `server.py`·`07_코드` 무수정, `git add dashboard/index.html`(단일 파일)만 스테이징(45 insertions, 52 deletions).
- 커밋: `9b59dcb` — "feat: 3컬럼 대칭 배치(브리핑 좌·사무실 중앙·시세 우)·브리핑 라이트톤"

---

## 사무실 꽉채우기·확대 (커밋 931bff0)

**문제**: `fitFloor()`의 `scale = min(availW/DESIGN_W, availH/DESIGN_H)` 레터박스 방식에서, 디자인 캔버스가 고정 `1500×760`으로 지나치게 넓고(수평 파이프라인·존 간 빈 tan·좌우 여백) 중앙 컬럼은 정사각형에 가까워 min-스케일이 작게 잡혀 캐릭터·글자가 작고 tan 바닥이 텅 비어 보였다.

**요소 확대(가독성, 대략 +30~45%)**
- 캐릭터: `.sprite` 52→70px, `.char` 56×52→74×66px, `.desk` 100→126px(팀장 104→130), `padding-top` 46→56.
- 맥북: `.mac` 74→96px, `.macwrap` margin -8→-10.
- 이름표 `.plate` 10.5→14px, 결과칩 `.chip` 9.5→12.5px, 말풍선 `.bubble` 11.5→15px(min 72→92·max 240→300), 팀라벨 13.5px, 존헤드 12.5→15px, 흐름화살표 26→30px.
- 텔레그램 터미널: 화면 96×92→120×116, 아이콘 30→38, 메시지 9.5→12px, desk 128→158px.
- 패킷 문서 24×18→30×22(비행 오프셋 -12/-9→-15/-11, `positionBubble` half 120→150 동기화).

**레이아웃 조이기(빈 tan 최소화)**
- `.floor-inner` 존 간격 gap 22→14px, 패딩 14/22→14/16px. 존 패딩 8/14→8/11px.
- `.floor`를 `width/height: max-content`로 shrink-wrap → 나무 바닥(rug)이 콘텐츠를 딱 감싸고, 남는 영역은 tan이 아니라 벽(크림) 배경이 되어 "빈 tan"이 사라짐.

**디자인 캔버스 재보정**
- 빌드 후 `.floor`를 `max-content`로 두고 `getBoundingClientRect()`로 실제 콘텐츠 **너비·높이 모두** 측정 → `DESIGN_W`/`DESIGN_H`에 대입(기존엔 높이만 보정, 너비는 1500 고정이었음). 종횡비가 실제 콘텐츠 모양에 근접해 min-스케일이 극대화됨.
- 인위적 상한 캡 1.6→2.4로 완화(넓은 화면에서 확대 허용), 하한 0.35→0.4.
- 세로 앵커를 하단 고정 → 양축 중앙 정렬로 변경(잔여 레터박스 균형 배치).

**개선치(근사)**: DESIGN_W가 ~1500 → 측정된 tight bbox(약 1150 내외)로 줄고 요소 기본크기가 ~1.35× 커져, 좁은 창(~1100px)에서 유효 요소 크기 약 1.8×, 전체화면(~2560px)에서 약 1.3× 증가. 넓은 화면에선 높이가 스케일을 지배해 세로로 꽉 차고, 좁은 화면에선 확대된 콘텐츠가 중앙 정렬로 채워짐.

**검증**: 포트 8797 기동 → `/`=index.html, `/replay?run_id=DEMO-005930`=21 events 정상. 외부 리소스 grep 0건(자기완결), CJK/가나 스캔 0건. `renderEvent`/`onMessage`/`onDecision`(리플레이+라이브)·엔드포인트·데스크 레지스트리·`flyPacket`·브리핑 피드(FEED_MAX 12)·보유패널·데모 `DEMO-005930` 무변경. `server.py`·`07_코드` 미수정, `git add dashboard/index.html` 단일 파일만 커밋.

- 커밋: `931bff0` — "fix: 중앙 사무실 꽉 채우기·요소 확대·scale-to-fit 재보정(전 화면 크기 대응)"
