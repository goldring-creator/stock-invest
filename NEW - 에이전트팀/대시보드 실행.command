#!/bin/bash
# ── 트레이딩 에이전트팀 관제실 대시보드 실행기 ──
# 이 파일을 더블클릭하면 서버가 켜지고 브라우저에서 대시보드가 열립니다.
# 종료하려면 이 터미널 창을 닫거나 Control + C 를 누르세요.

PROJECT="/Users/goldring/Library/CloudStorage/GoogleDrive-goldringedu@gmail.com/내 드라이브/브랜딩-코딩/주식투자"
cd "$PROJECT" || { echo "프로젝트 폴더를 찾을 수 없습니다."; exit 1; }

echo "관제실 대시보드를 시작합니다..."

# 이미 8787 포트에서 돌고 있는 서버가 있으면 종료
lsof -ti:8787 2>/dev/null | xargs kill 2>/dev/null

# 1.5초 뒤 브라우저 자동 열기 (서버 기동 대기)
( sleep 1.5 && open "http://localhost:8787" ) &

echo "브라우저가 곧 열립니다 → http://localhost:8787"
echo "하단 RUN 에서 DEMO-005930 을 골라 재생하면 시연을 볼 수 있어요."
echo "종료: 이 창을 닫거나 Control + C"
echo "──────────────────────────────────────────"

# 서버 실행 (포그라운드 — 이 창이 열려 있는 동안 유지됨)
/usr/bin/python3 dashboard/server.py --port 8787
