from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any

from backend.app.core.config import get_settings
from backend.app.db.models import AfterSalesTicket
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


def get_bitable_status() -> dict[str, Any]:
    s = get_settings()
    base_token = s.feishu_bitable_base_token.strip()
    table_id = s.feishu_bitable_table_id.strip()
    cli_ok = bool(shutil.which("lark-cli"))
    configured = bool(base_token and table_id and cli_ok)
    url = s.feishu_bitable_url.strip() or (f"https://feishu.cn/base/{base_token}" if base_token else "")
    return {
        "configured": configured,
        "base_token": base_token,
        "table_id": table_id,
        "url": url,
    }


def _upsert_record(base_token: str, table_id: str, record: dict[str, Any]) -> tuple[bool, str]:
    cli_bin = shutil.which("lark-cli")
    if not cli_bin:
        return False, "未检测到 lark-cli"
    payload = json.dumps(record, ensure_ascii=False)
    try:
        proc = subprocess.run(
            [
                cli_bin,
                "base",
                "+record-upsert",
                "--as",
                "user",
                "--base-token",
                base_token,
                "--table-id",
                table_id,
                "--json",
                payload,
                "--format",
                "json",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
        )
        raw = (proc.stdout or "").strip()
        data = json.loads(raw) if raw else {}
        if data.get("ok"):
            return True, "ok"
        return False, data.get("error", {}).get("message") or proc.stderr.strip() or "写入失败"
    except Exception as exc:
        return False, str(exc)


def sync_ticket_to_bitable(ticket: dict[str, Any]) -> dict[str, Any]:
    """Push a single ticket/lead dict into the configured Feishu Bitable."""
    st = get_bitable_status()
    if not st["configured"]:
        return {"ok": False, "skipped": True, "message": "未配置飞书多维表格"}
    record = {
        "工单号": str(ticket.get("ticket_id", "")),
        "关联订单": str(ticket.get("order_id", "")),
        "工单类型": [_TYPE_CN.get(str(ticket.get("ticket_type", "")), "客诉升级")],
        "状态": [_STATUS_CN.get(str(ticket.get("status", "")), "处理中")],
        "涉及金额": round(float(ticket.get("amount_usd") or ticket.get("amount_cny") or 0.0), 2),
        "风险等级": ["高风险(HITL)" if ticket.get("requires_hitl") else "常规"],
        "诉求与备注": str(ticket.get("reason", ""))[:400],
        "创建时间": str(ticket.get("created_at", "")),
    }
    ok, msg = _upsert_record(st["base_token"], st["table_id"], record)
    return {"ok": ok, "message": msg, "url": st["url"]}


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
        res = sync_ticket_to_bitable(item)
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
