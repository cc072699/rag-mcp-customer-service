from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any

import httpx

from backend.app.core.config import get_settings
from backend.app.db.models import AfterSalesTicket, SystemSetting, utcnow
from backend.app.db.session import get_db_session

_TYPE_CN = {
    "refund": "退租退款",
    "replacement": "配件补发",
    "address_change": "修改地址",
    "logistics_exception": "闪送异常",
    "escalation": "客诉升级",
    "sales_lead": "企业团租",
}

_STATUS_CN = {
    "PENDING_APPROVAL": "待主管审批",
    "OPEN": "处理中",
    "APPROVED": "已批准执行",
    "RESOLVED": "已完结",
    "REJECTED": "已驳回",
}


def get_feishu_webhook_url() -> str:
    """Read Feishu Group Bot Webhook URL from DB SystemSetting first, then .env."""
    try:
        with get_db_session() as db:
            row = db.get(SystemSetting, "feishu_webhook_url")
            if row and row.value.strip():
                return row.value.strip()
    except Exception:
        pass
    return get_settings().feishu_webhook_url.strip()


def save_feishu_webhook_url(url: str) -> dict[str, Any]:
    clean = url.strip()
    with get_db_session() as db:
        row = db.get(SystemSetting, "feishu_webhook_url")
        if row:
            row.value = clean
            row.updated_at = utcnow()
        else:
            db.add(SystemSetting(key="feishu_webhook_url", value=clean))
    return get_bitable_status()


_CACHED_CLI_USER_OPEN_ID: str | None = None
_CACHED_TENANT_TOKEN: tuple[str, float] = ("", 0.0)


def _has_feishu_openapi() -> bool:
    s = get_settings()
    return bool(s.feishu_app_id.strip() and s.feishu_app_secret.strip())


def _get_feishu_tenant_token() -> str:
    """Fetch and cache Feishu tenant_access_token using FEISHU_APP_ID / FEISHU_APP_SECRET."""
    global _CACHED_TENANT_TOKEN
    import time

    tok, exp = _CACHED_TENANT_TOKEN
    if tok and time.time() < exp:
        return tok
    s = get_settings()
    app_id = s.feishu_app_id.strip()
    app_secret = s.feishu_app_secret.strip()
    if not app_id or not app_secret:
        return ""
    try:
        resp = httpx.post(
            "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
            json={"app_id": app_id, "app_secret": app_secret},
            timeout=10.0,
        )
        body = resp.json() if resp.status_code == 200 else {}
        token = str(body.get("tenant_access_token") or "").strip()
        expire = int(body.get("expire") or 3600)
        if token:
            _CACHED_TENANT_TOKEN = (token, time.time() + max(60, expire - 300))
            return token
    except Exception:
        pass
    return ""


def _send_openapi_bot_dm(title: str, lines: list[str], button_url: str = "") -> dict[str, Any]:
    """Send Feishu Bot DM via OpenAPI when running on Linux cloud without lark-cli."""
    import os

    token = _get_feishu_tenant_token()
    open_id = os.getenv("FEISHU_NOTIFY_OPEN_ID", "").strip()
    if not token:
        return {"ok": False, "skipped": True, "message": "飞书 OpenAPI Token 获取失败"}
    if not open_id:
        return {"ok": True, "skipped": True, "channel": "feishu_openapi", "message": "飞书 OpenAPI 应用凭证已就绪（配置 FEISHU_NOTIFY_OPEN_ID 或群 Webhook 后可定向推送消息）"}
    md_lines = [f"**{title}**", ""] + lines
    if button_url:
        md_lines.append(f"\n[点击打开飞书多维表格]({button_url})")
    try:
        resp = httpx.post(
            "https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=open_id",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "receive_id": open_id,
                "msg_type": "text",
                "content": json.dumps({"text": "\n".join(md_lines)}, ensure_ascii=False),
            },
            timeout=10.0,
        )
        body = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
        ok = resp.status_code == 200 and body.get("code", 0) == 0
        return {"ok": ok, "channel": "feishu_openapi_dm", "message": "已通过飞书应用机器人 OpenAPI 推送" if ok else (body.get("msg") or f"HTTP {resp.status_code}")}
    except Exception as exc:
        return {"ok": False, "channel": "feishu_openapi_dm", "message": str(exc)}


def _get_cli_user_open_id() -> str:
    """Resolve current authenticated lark-cli user open_id for zero-config Feishu Bot DM alerts."""
    global _CACHED_CLI_USER_OPEN_ID
    if _CACHED_CLI_USER_OPEN_ID is not None:
        return _CACHED_CLI_USER_OPEN_ID
    cli_bin = shutil.which("lark-cli")
    if not cli_bin:
        _CACHED_CLI_USER_OPEN_ID = ""
        return ""
    try:
        proc = subprocess.run(
            [cli_bin, "auth", "status"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=8,
        )
        data = json.loads(proc.stdout or "{}")
        oid = str((data.get("identities") or {}).get("user", {}).get("openId") or "").strip()
        _CACHED_CLI_USER_OPEN_ID = oid
        return oid
    except Exception:
        _CACHED_CLI_USER_OPEN_ID = ""
        return ""


def _send_lark_cli_bot_dm(title: str, lines: list[str], button_url: str = "") -> dict[str, Any]:
    """Zero-config real Feishu Bot DM via authenticated lark-cli (--as bot --user-id <open_id>)."""
    cli_bin = shutil.which("lark-cli")
    open_id = _get_cli_user_open_id()
    if not cli_bin or not open_id:
        return {"ok": False, "skipped": True, "message": "未配置 Webhook 且未检测到 lark-cli 登录态"}

    md_lines = [f"**{title}**", ""] + lines
    if button_url:
        md_lines.append(f"\n[点击打开飞书多维表格]({button_url})")
    md_text = "\n".join(md_lines)
    try:
        proc = subprocess.run(
            [
                cli_bin,
                "im",
                "+messages-send",
                "--as",
                "bot",
                "--user-id",
                open_id,
                "--markdown",
                "-",
            ],
            input=md_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        data = json.loads((proc.stdout or "").strip() or "{}")
        ok = bool(data.get("ok"))
        return {
            "ok": ok,
            "channel": "lark_cli_bot_dm",
            "message": "已通过飞书应用机器人直推至本人飞书" if ok else (data.get("error", {}).get("message") or proc.stderr.strip() or "推送失败"),
        }
    except Exception as exc:
        return {"ok": False, "channel": "lark_cli_bot_dm", "message": str(exc)}


def send_feishu_bot_alert(
    title: str,
    lines: list[str],
    *,
    color: str = "orange",
    button_text: str = "",
    button_url: str = "",
) -> dict[str, Any]:
    """Send an interactive Feishu Group Bot card alert, falling back to zero-config Feishu Bot DM via lark-cli."""
    url = get_feishu_webhook_url()
    if not url:
        if shutil.which("lark-cli"):
            return _send_lark_cli_bot_dm(title, lines, button_url=button_url)
        if _has_feishu_openapi():
            return _send_openapi_bot_dm(title, lines, button_url=button_url)
        return _send_lark_cli_bot_dm(title, lines, button_url=button_url)

    elements: list[dict[str, Any]] = [
        {"tag": "markdown", "content": "\n".join(lines)},
    ]
    if button_text and button_url:
        elements.append(
            {
                "tag": "action",
                "actions": [
                    {
                        "tag": "button",
                        "text": {"tag": "plain_text", "content": button_text},
                        "type": "primary",
                        "url": button_url,
                    }
                ],
            }
        )

    payload = {
        "msg_type": "interactive",
        "card": {
            "header": {
                "title": {"tag": "plain_text", "content": title},
                "template": color,
            },
            "elements": elements,
        },
    }
    try:
        resp = httpx.post(url, json=payload, timeout=6.0)
        body = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
        ok = resp.status_code == 200 and body.get("code", 0) == 0
        return {
            "ok": ok,
            "message": "飞书群机器人提醒已发送" if ok else (body.get("msg") or f"HTTP {resp.status_code}"),
        }
    except Exception as exc:
        return {"ok": False, "message": str(exc)}


def get_bitable_status() -> dict[str, Any]:
    s = get_settings()
    base_token = s.feishu_bitable_base_token.strip()
    table_id = s.feishu_bitable_table_id.strip()
    cli_ok = bool(shutil.which("lark-cli"))
    openapi_ok = _has_feishu_openapi()
    configured = bool(base_token and table_id and (cli_ok or openapi_ok))
    url = s.feishu_bitable_url.strip() or (f"https://feishu.cn/base/{base_token}" if base_token else "")
    webhook = get_feishu_webhook_url()
    cli_open_id = _get_cli_user_open_id() if cli_ok else ""
    bot_ready = bool(cli_open_id or openapi_ok)
    masked_webhook = (
        f"{webhook[:38]}****{webhook[-6:]}"
        if len(webhook) > 48
        else (
            "已配置群 Webhook"
            if webhook
            else ("飞书应用机器人直推已就绪" if cli_open_id else ("飞书应用 OpenAPI 直连已就绪" if openapi_ok else ""))
        )
    )
    return {
        "configured": configured,
        "base_token": base_token,
        "table_id": table_id,
        "url": url,
        "webhook_configured": bool(webhook or bot_ready),
        "webhook_masked": masked_webhook,
        "bot_dm_ready": bot_ready,
    }


def _find_bitable_record_id(base_token: str, table_id: str, ticket_id: str) -> str:
    """Resolve existing Feishu Bitable record_id for a ticket_id so updates modify the row in place."""
    if not ticket_id:
        return ""
    cache_key = f"bitable_rec:{ticket_id}"
    try:
        with get_db_session() as db:
            row = db.get(SystemSetting, cache_key)
            if row and row.value.strip():
                return row.value.strip()
    except Exception:
        pass

    cli_bin = shutil.which("lark-cli")
    if not cli_bin:
        return ""
    try:
        proc = subprocess.run(
            [
                cli_bin,
                "base",
                "+record-list",
                "--as",
                "user",
                "--base-token",
                base_token,
                "--table-id",
                table_id,
                "--format",
                "json",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        data = json.loads((proc.stdout or "").strip() or "{}")
        inner = data.get("data") or {}

        # Shape 1: lark-cli matrix format: fields[], record_id_list[], data[][]
        field_names = inner.get("fields") or []
        rec_ids = inner.get("record_id_list") or []
        rows = inner.get("data") or []
        if isinstance(field_names, list) and isinstance(rec_ids, list) and isinstance(rows, list) and "工单号" in field_names:
            tid_idx = field_names.index("工单号")
            # Iterate in reverse so if duplicates ever existed we match the latest row
            for idx in range(min(len(rec_ids), len(rows)) - 1, -1, -1):
                row_vals = rows[idx]
                if not isinstance(row_vals, list) or tid_idx >= len(row_vals):
                    continue
                val = row_vals[tid_idx]
                if isinstance(val, list) and val:
                    val = val[0].get("text") if isinstance(val[0], dict) else str(val[0])
                if str(val or "").strip() == ticket_id:
                    rid = str(rec_ids[idx]).strip()
                    if rid:
                        _cache_bitable_record_id(ticket_id, rid)
                        return rid

        # Shape 2: fallback records[] / items[] format
        records = inner.get("records") or inner.get("items") or []
        for rec in records:
            rid = str(rec.get("record_id") or rec.get("id") or "").strip()
            fields = rec.get("fields") or {}
            raw_tid = fields.get("工单号")
            if isinstance(raw_tid, list) and raw_tid:
                raw_tid = raw_tid[0].get("text") if isinstance(raw_tid[0], dict) else str(raw_tid[0])
            if rid and str(raw_tid or "").strip() == ticket_id:
                _cache_bitable_record_id(ticket_id, rid)
                return rid
    except Exception:
        pass
    return ""


def _cache_bitable_record_id(ticket_id: str, record_id: str) -> None:
    if not ticket_id or not record_id:
        return
    try:
        with get_db_session() as db:
            key = f"bitable_rec:{ticket_id}"
            row = db.get(SystemSetting, key)
            if row:
                row.value = record_id
                row.updated_at = utcnow()
            else:
                db.add(SystemSetting(key=key, value=record_id))
    except Exception:
        pass


def _upsert_record_openapi(
    base_token: str,
    table_id: str,
    record: dict[str, Any],
    *,
    ticket_id: str = "",
) -> tuple[bool, str]:
    token = _get_feishu_tenant_token()
    if not token:
        return False, "无法获取飞书 tenant_access_token"
    headers = {"Authorization": f"Bearer {token}"}
    record_id = ""
    if ticket_id:
        try:
            with get_db_session() as db:
                row = db.get(SystemSetting, f"bitable_rec:{ticket_id}")
                if row and row.value.strip():
                    record_id = row.value.strip()
        except Exception:
            pass
    try:
        if record_id:
            resp = httpx.put(
                f"https://open.feishu.cn/open-apis/bitable/v1/apps/{base_token}/tables/{table_id}/records/{record_id}",
                headers=headers,
                json={"fields": record},
                timeout=15.0,
            )
        else:
            resp = httpx.post(
                f"https://open.feishu.cn/open-apis/bitable/v1/apps/{base_token}/tables/{table_id}/records",
                headers=headers,
                json={"fields": record},
                timeout=15.0,
            )
        body = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
        if resp.status_code == 200 and body.get("code", 0) == 0:
            new_rid = str(((body.get("data") or {}).get("record") or {}).get("record_id") or record_id or "").strip()
            if ticket_id and new_rid:
                _cache_bitable_record_id(ticket_id, new_rid)
            return True, "updated" if record_id else "created"
        return False, body.get("msg") or f"HTTP {resp.status_code}"
    except Exception as exc:
        return False, str(exc)


def _upsert_record(
    base_token: str,
    table_id: str,
    record: dict[str, Any],
    *,
    ticket_id: str = "",
) -> tuple[bool, str]:
    cli_bin = shutil.which("lark-cli")
    if not cli_bin:
        if _has_feishu_openapi():
            return _upsert_record_openapi(base_token, table_id, record, ticket_id=ticket_id)
        return False, "未检测到 lark-cli 且未配置飞书 OpenAPI 凭证"
    record_id = _find_bitable_record_id(base_token, table_id, ticket_id) if ticket_id else ""
    payload = json.dumps(record, ensure_ascii=False)
    cmd = [
        cli_bin,
        "base",
        "+record-upsert",
        "--as",
        "user",
        "--base-token",
        base_token,
        "--table-id",
        table_id,
    ]
    if record_id:
        cmd.extend(["--record-id", record_id])
    cmd.extend(["--json", payload, "--format", "json"])
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
        )
        raw = (proc.stdout or "").strip()
        data = json.loads(raw) if raw else {}
        if data.get("ok"):
            new_rid = str(
                (data.get("data") or {}).get("record_id")
                or ((data.get("data") or {}).get("record") or {}).get("record_id")
                or record_id
                or ""
            ).strip()
            if ticket_id and new_rid:
                _cache_bitable_record_id(ticket_id, new_rid)
            return True, "updated" if record_id else "created"
        return False, data.get("error", {}).get("message") or proc.stderr.strip() or "写入失败"
    except Exception as exc:
        return False, str(exc)


def sync_ticket_to_bitable(ticket: dict[str, Any], *, notify_bot: bool = True) -> dict[str, Any]:
    """Push or update a single ticket/lead dict in the configured Feishu Bitable and optionally alert Feishu bot."""
    st = get_bitable_status()
    if not st["configured"]:
        return {"ok": False, "skipped": True, "message": "未配置飞书多维表格"}
    ticket_id = str(ticket.get("ticket_id", "")).strip()
    t_type = _TYPE_CN.get(str(ticket.get("ticket_type", "")), "客诉升级")
    t_status = _STATUS_CN.get(str(ticket.get("status", "")), "处理中")
    amount = round(float(ticket.get("amount_usd") or ticket.get("amount_cny") or 0.0), 2)
    res_note = str(ticket.get("resolution_note") or "").strip()
    reason_full = str(ticket.get("reason", ""))
    if res_note and res_note not in reason_full:
        reason_full = f"{reason_full}｜审批意见：{res_note}"
    record = {
        "工单号": ticket_id,
        "关联订单": str(ticket.get("order_id", "")),
        "工单类型": [t_type],
        "状态": [t_status],
        "涉及金额": amount,
        "风险等级": ["高风险(HITL)" if ticket.get("requires_hitl") else "常规"],
        "诉求与备注": reason_full[:400],
        "创建时间": str(ticket.get("created_at", "")),
    }
    ok, msg = _upsert_record(st["base_token"], st["table_id"], record, ticket_id=ticket_id)
    bot_notified = False
    if ok and notify_bot and st.get("webhook_configured"):
        action_word = "工单状态已更新" if msg == "updated" else "新工单已入表"
        alert = send_feishu_bot_alert(
            title=f"{action_word} | {ticket_id}（{t_status}）",
            lines=[
                f"**关联订单**：`{ticket.get('order_id')}` ｜ **类型**：{t_type}",
                f"**最新状态**：{t_status} ｜ **涉及金额**：¥{amount:.0f}",
                f"**诉求与审批意见**：{reason_full[:180]}",
            ],
            color="red" if ticket.get("status") == "REJECTED" else ("green" if ticket.get("status") in ("APPROVED", "RESOLVED") else "blue"),
            button_text="打开飞书多维表格查看",
            button_url=st["url"],
        )
        bot_notified = bool(alert.get("ok"))
    return {"ok": ok, "message": msg, "url": st["url"], "bot_notified": bot_notified}


def sync_all_tickets_to_bitable(limit: int = 20) -> dict[str, Any]:
    """Batch-sync latest tickets from SQLite into the real Feishu Bitable."""
    st = get_bitable_status()
    if not st["configured"]:
        return {"ok": False, "synced": 0, "message": "未配置 FEISHU_BITABLE_BASE_TOKEN / TABLE_ID 或未登录 lark-cli"}

    with get_db_session() as db:
        rows = db.query(AfterSalesTicket).order_by(AfterSalesTicket.created_at.desc()).limit(limit).all()
        items = [
            {
                "ticket_id": r.ticket_id,
                "order_id": r.order_id,
                "ticket_type": r.ticket_type,
                "status": r.status,
                "amount_usd": r.amount_usd,
                "requires_hitl": r.requires_hitl,
                "reason": r.reason + (f"｜处理备注：{r.resolution_note}" if r.resolution_note else ""),
                "created_at": r.created_at.strftime("%Y-%m-%d %H:%M"),
            }
            for r in rows
        ]

    synced = 0
    errors: list[str] = []
    for item in items:
        res = sync_ticket_to_bitable(item, notify_bot=False)
        if res.get("ok"):
            synced += 1
        elif res.get("message"):
            errors.append(res["message"])

    return {
        "ok": synced > 0 or len(items) == 0,
        "synced": synced,
        "total": len(items),
        "url": st["url"],
        "message": f"已将 {synced}/{len(items)} 条工单实时同步至飞书多维表格" + (f"（部分异常：{errors[0]}）" if errors and synced == 0 else ""),
    }
