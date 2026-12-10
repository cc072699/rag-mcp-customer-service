from __future__ import annotations

from typing import Any
import httpx

from backend.app.core.config import get_settings
from backend.app.rag.engine import get_rag_engine


class FeishuWikiSyncAdapter:
    """Syncs Feishu Wiki / Cloud Documents into the local Hybrid RAG index.

    Strictly uses project .env credentials (user's new personal Feishu self-built app).
    Never reads or touches any legacy company CLI profile.
    """

    BASE_URL = "https://open.feishu.cn/open-apis"

    def __init__(self) -> None:
        self.settings = get_settings()

    def status(self) -> dict[str, Any]:
        return {
            "configured": self.settings.has_feishu_wiki,
            "wiki_space_configured": bool(self.settings.feishu_wiki_space_id.strip()),
            "webhook_configured": bool(self.settings.feishu_webhook_url.strip()),
            "hint": (
                "已检测到飞书应用凭证，可直接点击同步个人飞书 Wiki 节点。"
                if self.settings.has_feishu_wiki
                else "未配置飞书凭证（默认纯本地模式运行）。如需连接你个人新建的飞书知识库，请在 .env 填写 FEISHU_APP_ID、FEISHU_APP_SECRET 与 FEISHU_WIKI_SPACE_ID。"
            ),
        }

    def _get_tenant_access_token(self) -> str:
        resp = httpx.post(
            f"{self.BASE_URL}/auth/v3/tenant_access_token/internal",
            json={
                "app_id": self.settings.feishu_app_id.strip(),
                "app_secret": self.settings.feishu_app_secret.strip(),
            },
            timeout=10.0,
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("code") != 0:
            raise RuntimeError(f"Feishu auth failed: {data.get('msg')}")
        return data["tenant_access_token"]

    def sync_wiki_space(self, space_id: str | None = None, limit: int = 10) -> dict[str, Any]:
        if not self.settings.has_feishu_wiki:
            return {"synced": 0, "ok": False, "message": self.status()["hint"]}

        target_space = (space_id or self.settings.feishu_wiki_space_id).strip()
        if not target_space:
            return {"synced": 0, "ok": False, "message": "请提供 FEISHU_WIKI_SPACE_ID（知识空间 ID）。"}

        token = self._get_tenant_access_token()
        headers = {"Authorization": f"Bearer {token}"}

        nodes_resp = httpx.get(
            f"{self.BASE_URL}/wiki/v2/spaces/{target_space}/nodes",
            headers=headers,
            params={"page_size": min(limit, 50)},
            timeout=15.0,
        )
        nodes_resp.raise_for_status()
        items = nodes_resp.json().get("data", {}).get("items", [])

        rag = get_rag_engine()
        synced_docs: list[str] = []
        for item in items:
            if item.get("obj_type") != "docx":
                continue
            obj_token = item.get("obj_token")
            title = item.get("title") or f"飞书文档-{obj_token}"
            raw_resp = httpx.get(
                f"{self.BASE_URL}/docx/v1/documents/{obj_token}/raw_content",
                headers=headers,
                timeout=15.0,
            )
            if raw_resp.status_code != 200:
                continue
            content = raw_resp.json().get("data", {}).get("content", "").strip()
            if not content:
                continue
            rag.ingest_document(
                title=title,
                content=f"# {title}\n\n{content}",
                source_type="feishu_wiki",
                source_ref=f"feishu://docx/{obj_token}",
                doc_id=f"feishu_{obj_token[:16]}",
                reload_after=False,
            )
            synced_docs.append(title)

        if synced_docs:
            rag.reload_index()
        return {"ok": True, "synced": len(synced_docs), "titles": synced_docs}


def send_feishu_hitl_webhook(ticket: dict[str, Any]) -> bool:
    """Optional Feishu group bot alert when a high-risk HITL ticket is created."""
    url = get_settings().feishu_webhook_url.strip()
    if not url:
        return False
    payload = {
        "msg_type": "interactive",
        "card": {
            "header": {
                "title": {"tag": "plain_text", "content": f"🚨 高风险售后审批待处理 | {ticket.get('ticket_id')}"},
                "template": "red",
            },
            "elements": [
                {
                    "tag": "markdown",
                    "content": (
                        f"**关联订单**：{ticket.get('order_id')}\n"
                        f"**工单类型**：{ticket.get('ticket_type')} | **涉及金额**：${ticket.get('amount_usd', 0):.2f}\n"
                        f"**拦截原因**：{ticket.get('hitl_reason') or ticket.get('reason')}\n"
                        f"请登录 ShopPulse 工作台【工单与审批中心】一键批准或驳回。"
                    ),
                }
            ],
        },
    }
    try:
        resp = httpx.post(url, json=payload, timeout=5.0)
        return resp.status_code == 200
    except Exception:
        return False
