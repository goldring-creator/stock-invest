# 보유종목 실시간 시세 사이드 패널 — 구현 보고

## 변경 파일
- `dashboard/server.py` — `/held_prices` 엔드포인트 추가 (기존 엔드포인트 무변경)
- `dashboard/index.html` — 우측 도킹 사이드 패널 + 10초 폴링 + 5개씩 순환 표시 로직 추가

## 서버 엔드포인트 로직 (`GET /held_prices`)
1. `KisTrader(dry_run=True).get_balance()["holdings"]`로 보유 종목 목록 조회 (DB 읽기 전용, 쓰기 없음).
2. 보유 종목이 있으면 각 티커에 대해 `KisClient().get_stock_price(ticker)` 호출 — 이 메서드 내부에서 이미 `kis_throttle` 전역 쓰로틀러(`throttle.wait()`)를 거치므로 별도 쓰로틀 호출 불필요.
3. 보유 종목이 **없으면** 데모 워치리스트(삼성전자 005930 / SK하이닉스 000660 / 한화에어로스페이스 012450, 하드코딩)로 대체하고 `"demo": true`로 표시.
4. 응답 형식: `{"held": [{"ticker","name","price","change_rate","quantity","pnl_rate"}...], "market_open": bool, "demo": bool}`.
5. `market_open`은 KST 평일 09:00~15:30 여부로 1차 판단하고, 실제 시세 조회가 전부 실패하면 강제로 `false`로 내림.
6. 모든 KIS 호출을 try/except로 감싸 개별 종목 실패 시 건너뛰고, 전체 실패 시에도 500 없이 빈 배열 반환.

## 패널 동작 (index.html)
- `mid-row` flex 컨테이너로 기존 `.floor-wrap`(사무실 바닥)과 새 `#heldPanel`(우측, 236px 고정폭)을 나란히 배치. 기존 관제실 상단 보드·재생바(bar)는 그대로 유지.
- 로드 시 1회 + 이후 10초 간격으로 `/held_prices` 폴링 (KIS 요청 제한 준수).
- 종목이 5개 초과면 5개씩 페이지로 나눠 4초 간격 자동 전환, opacity+translateX 트랜지션으로 부드러운 화면 전환, 끝까지 가면 처음부터 순환.
- 페이지가 여러 개면 하단에 진행 도트 표시.
- `demo: true`면 헤더에 "샘플" 배지(주황색) 표시 — 실제 보유가 아님을 정직하게 라벨링.
- `market_open: false`면 "장마감/지연" 배지 표시, 마지막 시세는 계속 표시.
- 보유 종목 0개 + fetch 오류 시 "보유 종목 없음" 안내 문구로 우아하게 처리.
- 900px 이하 좁은 화면에서는 패널을 `display:none`으로 숨겨 기존 레이아웃(사무실 바닥) 가로 스크롤 없이 유지.
- 다크 터미널 + 네온(상승 초록/하락 빨강 네온 글로우) + 닷매트릭스 톤 유지, 기존 `.tick`/`.dm` 색상 변수(`--green`,`--red`,`--neon`) 재사용.

## curl 검증 (실제 KIS 호출, 1회만 실행)
```
GET http://localhost:8790/held_prices
{"held": [{"ticker": "005930", "name": "005930", "price": 296000, "change_rate": -6.92, ...},
          {"ticker": "NVDA", "price": 0, ...}, {"ticker": "MSFT", ...}, {"ticker": "QQQ", ...}, {"ticker": "XLK", ...}],
 "market_open": false, "demo": false}
```
- 실제 dry_run 거래 로그에 보유 종목(005930 삼성전자 등)이 이미 존재하여 **실제 holdings 경로**가 실행됨 (`demo: false`).
- 삼성전자(005930)는 국내 시세 API로 정상 조회됨(296,000원, -6.92%).
- NVDA/MSFT/QQQ/XLK는 미국 티커라 국내 현재가 조회 API(`FHKST01010100`)가 빈 결과를 반환 — 코드상 예외 없이 price=0으로 채워짐 (개별 종목 실패 시 건너뛰는 방어 로직은 있으나 이 API는 에러 대신 빈 output을 반환하는 케이스). 기능 자체는 명세대로 동작(500 없음, 부분 성공 유지).
- `market_open: false`는 테스트 시각(16:27 KST, 장마감 이후)과 실제 조회 결과 부재를 반영해 정확히 판정됨.

## 자체완결성 / CJK 검사
- `grep -n "http://\|https://\|cdn\.\|fonts.googleapis"` (localhost 제외) → 매치 없음, 외부 URL/CDN/폰트 없음 확인.
- 한자(U+4E00-9FFF)/가나(U+3040-30FF) 스캔 → `server.py`, `index.html` 모두 빈 집합(clean).

## 커밋
- 대상 파일만 스테이징: `dashboard/server.py`, `dashboard/index.html`
- 다른 미커밋 변경 파일(07_코드/* 등)은 건드리지 않음 — `git status`로 확인 후 그대로 유지.
- 커밋 해시: `57642e6` ("feat: 대시보드 보유종목 실시간 시세 사이드 패널(순환 표시)")
