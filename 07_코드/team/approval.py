"""텔레그램 승인 게이트 — inline 버튼 발송 + long polling (설계 4.6)."""
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

import requests
from config_loader import get_telegram_config
from team import events

API = "https://api.telegram.org/bot{token}/{method}"
DEADLINE = "15:20"


def _cfg():
    c = get_telegram_config()
    return c.get("bot_token", ""), c.get("chat_id", "")


def _api(method: str, payload: dict) -> dict:
    token, _ = _cfg()
    try:
        resp = requests.post(API.format(token=token, method=method),
                             json=payload, timeout=35)
        return resp.json()
    except Exception:
        return {"ok": False}


def _now_hhmm() -> str:
    return datetime.now().strftime("%H:%M")


def _get_updates(offset: Optional[int]) -> list:
    payload = {"timeout": 30, "allowed_updates": ["callback_query"]}
    if offset:
        payload["offset"] = offset
    r = _api("getUpdates", payload)
    return r.get("result", []) if r.get("ok") else []


def _answer_callback(cb_id: str, text: str) -> None:
    _api("answerCallbackQuery", {"callback_query_id": cb_id, "text": text})


def format_decision_message(result: dict) -> str:
    scores = result.get("analyst_scores", {})
    rs = result.get("research_summary", {})
    lines = [
        f"🏦 <b>트레이딩팀 결정 — {result['ticker']}</b>",
        "",
        ("📊 애널리스트: 펀더멘털 {f} | 센티먼트 {s} | 뉴스 {n} | 테크니컬 {t}"
         .format(f=scores.get("fundamental", "?"), s=scores.get("sentiment", "?"),
                 n=scores.get("news", "?"), t=scores.get("technical", "?"))),
        (f"⚖️ 토론: {rs.get('winner', '?')} 승 (확신 {rs.get('confidence', '?')}%) "
         f"— {rs.get('thesis', '')}"),
        f"🎯 최종: <b>{result['action']} {result['quantity']}주</b> (시장가)",
        f"💬 근거: {result['rationale'][:200]}",
    ]
    if result.get("constraints_applied"):
        lines.append("🛡️ 적용 제약: " + ", ".join(result["constraints_applied"]))
    if result.get("vetoed"):
        lines.append(f"⛔ {result['veto_reason']}")
    flags = result.get("flags", {})
    if flags.get("limit_up_count_60d", 0) > 0 or flags.get("volatility_pct", 0) >= 80:
        lines.append(f"⚠️ 리스크 플래그: 상한가 {flags.get('limit_up_count_60d')}회 / "
                     f"변동성 {flags.get('volatility_pct')}%")
    upd = result.get("exit_update")
    if upd:
        lines.append(f"🔄 매도 정책 변경안: {upd['reason']}")
    return "\n".join(lines)


def send_approval_request(result: dict) -> Optional[int]:
    _, chat_id = _cfg()
    rid = result["run_id"]
    r = _api("sendMessage", {
        "chat_id": chat_id, "text": format_decision_message(result),
        "parse_mode": "HTML",
        "reply_markup": {"inline_keyboard": [[
            {"text": "✅ 승인", "callback_data": f"approve:{rid}"},
            {"text": "❌ 거부", "callback_data": f"reject:{rid}"},
        ]]},
    })
    if r.get("ok"):
        return r["result"]["message_id"]
    return None


def poll_approvals(pending: dict, deadline_hhmm: str = DEADLINE,
                   poll_interval: int = 10, execute_fn=None) -> dict:
    status = {}
    offset = None
    remaining = dict(pending)
    while remaining:
        if _now_hhmm() >= deadline_hhmm:
            for rid in remaining:
                status[rid] = "expired"
                events.save_decision(rid, remaining[rid]["ticker"], "approval",
                                     {"status": "expired"})
            break
        for upd in _get_updates(offset):
            offset = upd["update_id"] + 1
            cq = upd.get("callback_query", {})
            data = cq.get("data", "")
            if ":" not in data:
                continue
            verb, rid = data.split(":", 1)
            if rid not in remaining:
                continue
            result = remaining.pop(rid)
            if verb == "approve":
                status[rid] = "approved"
                _answer_callback(cq["id"], "승인됨 — 주문 실행")
                if execute_fn:
                    execute_fn(result)
            else:
                status[rid] = "rejected"
                _answer_callback(cq["id"], "거부됨 — 주문 없음")
            events.save_decision(rid, result["ticker"], "approval",
                                 {"status": status[rid]})
        if remaining:
            time.sleep(poll_interval)
    return status
