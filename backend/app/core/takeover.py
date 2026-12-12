from __future__ import annotations

import json
import time
from typing import Any

from backend.app.db.models import ConversationLog, SystemSetting, utcnow
from backend.app.db.session import get_db_session

HUMAN_TIMEOUT_SECONDS = 180  # 3 minutes inactivity auto-exit


def _setting_key(session_id: str) -> str:
    return f"takeover:{session_id}"


def _read_raw_state(session_id: str) -> dict[str, Any] | None:
    with get_db_session() as db:
        row = db.get(SystemSetting, _setting_key(session_id))
        if not row:
            return None
        try:
            return json.loads(row.value)
        except Exception:
            return None


def _write_raw_state(session_id: str, state: dict[str, Any]) -> None:
    payload = json.dumps(state, ensure_ascii=False)
    with get_db_session() as db:
        row = db.get(SystemSetting, _setting_key(session_id))
        if row:
            row.value = payload
            row.updated_at = utcnow()
        else:
            db.add(SystemSetting(key=_setting_key(session_id), value=payload))


def _append_system_notice(session_id: str, text: str, customer_name: str = "在线顾客") -> None:
    with get_db_session() as db:
        last = (
            db.query(ConversationLog)
            .filter(ConversationLog.session_id == session_id)
            .order_by(ConversationLog.id.desc())
            .first()
        )
        cname = last.customer_name if last else customer_name
        db.add(
            ConversationLog(
                session_id=session_id,
                customer_name=cname,
                user_message="",
                assistant_reply=text,
                model_used="系统提示",
                skill_used="human_takeover_notice",
                sentiment_label="系统通知",
                rag_confidence=1.0,
                latency_ms=0,
                cost_cny=0.0,
                check_steps_json="[]",
                tool_calls_json="[]",
                cards_json="[]",
            )
        )


def get_takeover_state(session_id: str, *, auto_expire: bool = True) -> dict[str, Any]:
    """Return live human takeover status for a session, auto-exiting after 3 minutes of inactivity."""
    raw = _read_raw_state(session_id)
    if not raw or not raw.get("active"):
        return {
            "active": False,
            "started_by": "",
            "operator_name": "",
            "remaining_seconds": 0,
            "timeout_seconds": HUMAN_TIMEOUT_SECONDS,
            "auto_expired": False,
        }

    timeout_sec = int(raw.get("timeout_seconds") or HUMAN_TIMEOUT_SECONDS)
    last_ts = float(raw.get("last_activity_at") or raw.get("started_at") or 0)
    elapsed = time.time() - last_ts
    remaining = max(0, int(round(timeout_sec - elapsed)))

    if auto_expire and remaining <= 0:
        raw["active"] = False
        raw["ended_by"] = "timeout"
        raw["ended_at"] = time.time()
        _write_raw_state(session_id, raw)
        _append_system_notice(
            session_id,
            "超过 3 分钟未收到新消息，已自动退出人工服务并切回 AI 智能顾问「林小夏」，随时欢迎继续咨询～",
        )
        return {
            "active": False,
            "started_by": raw.get("started_by", ""),
            "operator_name": raw.get("operator_name", ""),
            "remaining_seconds": 0,
            "timeout_seconds": timeout_sec,
            "auto_expired": True,
        }

    return {
        "active": True,
        "started_by": str(raw.get("started_by") or "agent"),
        "operator_name": str(raw.get("operator_name") or "客服主管"),
        "remaining_seconds": remaining,
        "timeout_seconds": timeout_sec,
        "auto_expired": False,
    }


def enter_human_takeover(
    session_id: str,
    *,
    started_by: str = "customer",
    operator_name: str = "客服主管",
    customer_name: str = "在线顾客",
    reason: str = "",
    write_notice: bool = True,
) -> dict[str, Any]:
    """Activate human takeover mode for a session (pauses AI auto-replies)."""
    prev = get_takeover_state(session_id, auto_expire=False)
    was_active = bool(prev.get("active"))
    now = time.time()
    state = {
        "active": True,
        "started_by": started_by,
        "operator_name": operator_name,
        "started_at": now if not was_active else now,
        "last_activity_at": now,
        "timeout_seconds": HUMAN_TIMEOUT_SECONDS,
        "reason": reason[:200],
    }
    _write_raw_state(session_id, state)

    if write_notice and not was_active:
        if started_by == "customer":
            _append_system_notice(
                session_id,
                "已为您接入人工客服（当前 AI 自动回复已暂停）。超过 3 分钟无新消息将自动切回 AI 顾问，您也可以随时点击上方「结束人工」自主关闭。",
                customer_name=customer_name,
            )
        else:
            _append_system_notice(
                session_id,
                f"人工坐席「{operator_name}」已接管本次会话（AI 自动回复已暂停）。超过 3 分钟无新消息将自动切回 AI 顾问。",
                customer_name=customer_name,
            )

    return get_takeover_state(session_id, auto_expire=False)


def touch_takeover_activity(session_id: str) -> dict[str, Any]:
    """Reset the 3-minute inactivity countdown when customer or human agent sends a message."""
    raw = _read_raw_state(session_id)
    if not raw or not raw.get("active"):
        return get_takeover_state(session_id, auto_expire=False)
    raw["last_activity_at"] = time.time()
    _write_raw_state(session_id, raw)
    return get_takeover_state(session_id, auto_expire=False)


def exit_human_takeover(
    session_id: str,
    *,
    ended_by: str = "customer",
    customer_name: str = "在线顾客",
) -> dict[str, Any]:
    """Exit human takeover mode and resume AI assistant replies."""
    raw = _read_raw_state(session_id) or {}
    was_active = bool(raw.get("active"))
    raw["active"] = False
    raw["ended_by"] = ended_by
    raw["ended_at"] = time.time()
    _write_raw_state(session_id, raw)

    if was_active:
        if ended_by == "customer":
            msg = "您已主动结束人工客服服务，已为您切回 AI 智能顾问「林小夏」，随时可继续提问～"
        else:
            msg = "人工坐席已结束本次接管，AI 智能顾问「林小夏」已恢复在线为您服务～"
        _append_system_notice(session_id, msg, customer_name=customer_name)

    return get_takeover_state(session_id, auto_expire=False)
