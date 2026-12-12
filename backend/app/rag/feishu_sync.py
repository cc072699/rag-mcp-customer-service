from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
from typing import Any

import httpx

from backend.app.core.config import get_settings
from backend.app.rag.engine import get_rag_engine


class FeishuWikiSyncAdapter:
    """Syncs Feishu Wiki / Cloud Documents into the local Hybrid RAG index.

    Supports both:
    1. Official `lark-cli` (--as user) when a real Wiki space_id is configured and CLI is authenticated.
    2. Direct Feishu OpenAPI when FEISHU_APP_ID / FEISHU_APP_SECRET are configured in .env.
    """

    BASE_URL = "https://open.feishu.cn/open-apis"

    def __init__(self) -> None:
        self.settings = get_settings()

    def _has_cli(self) -> bool:
        return bool(shutil.which("lark-cli"))

    def status(self) -> dict[str, Any]:
        space_id = self.settings.feishu_wiki_space_id.strip()
        cli_ready = self._has_cli() and bool(space_id)
        openapi_ready = self.settings.has_feishu_wiki and bool(space_id)
        configured = cli_ready or openapi_ready
        mode = "lark-cli" if cli_ready else ("openapi" if openapi_ready else "unconfigured")
        return {
            "configured": configured,
            "mode": mode,
            "space_id": space_id,
            "wiki_space_configured": bool(space_id),
            "webhook_configured": bool(self.settings.feishu_webhook_url.strip()),
            "hint": (
                f"已关联飞书知识空间（ID: {space_id}，通道：{mode}），可一键拉取云端文档并重建切片索引。"
                if configured
                else "未配置飞书知识空间 ID。请在 .env 填写 FEISHU_WIKI_SPACE_ID（配合本机 lark-cli 或自建应用凭证）。"
            ),
        }

    def _run_lark_cli(self, args: list[str]) -> dict[str, Any]:
        cli_bin = shutil.which("lark-cli") or "lark-cli"
        proc = subprocess.run(
            [cli_bin, *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=25,
        )
        raw = (proc.stdout or "").strip()
        if not raw:
            raise RuntimeError(proc.stderr.strip() or "lark-cli 无输出")
        data = json.loads(raw)
        if not data.get("ok"):
            err = data.get("error", {})
            raise RuntimeError(err.get("message") or "lark-cli 调用失败")
        return data.get("data", {})

    def _collect_cli_nodes(self, space_id: str, parent_token: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        args = ["wiki", "+node-list", "--as", "user", "--space-id", space_id, "--format", "json"]
        if parent_token:
            args.extend(["--parent-node-token", parent_token])
        data = self._run_lark_cli(args)
        nodes = data.get("nodes") or data.get("items") or []
        collected: list[dict[str, Any]] = []
        for n in nodes:
            if len(collected) >= limit:
                break
            collected.append(n)
            if n.get("has_child") and n.get("node_token") and len(collected) < limit:
                children = self._collect_cli_nodes(space_id, n["node_token"], limit - len(collected))
                collected.extend(children)
        return collected[:limit]

    @staticmethod
    def _docx_xml_to_markdown(raw: str) -> str:
        """Convert Feishu DocxXML returned by `lark-cli docs +fetch` into clean heading-aware Markdown."""
        if not raw:
            return ""
        text = raw
        text = re.sub(r"<title[^>]*>.*?</title>", "", text, flags=re.S)
        text = re.sub(r"<h1[^>]*>(.*?)</h1>", r"\n# \1\n", text, flags=re.S)
        text = re.sub(r"<h2[^>]*>(.*?)</h2>", r"\n## \1\n", text, flags=re.S)
        text = re.sub(r"<h3[^>]*>(.*?)</h3>", r"\n### \1\n", text, flags=re.S)
        text = re.sub(r"<h4[^>]*>(.*?)</h4>", r"\n#### \1\n", text, flags=re.S)
        text = re.sub(r"<li[^>]*>(.*?)</li>", r"\n- \1", text, flags=re.S)
        text = re.sub(r"<tr[^>]*>(.*?)</tr>", lambda m: "\n| " + " | ".join(re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", m.group(1), flags=re.S)) + " |", text, flags=re.S)
        text = re.sub(r"</p>|<br\s*/?>", "\n", text, flags=re.S)
        text = re.sub(r"<[^>]+>", "", text)
        text = html.unescape(text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def _sync_via_cli(self, target_space: str, limit: int) -> dict[str, Any]:
        nodes = self._collect_cli_nodes(target_space, limit=limit)
        rag = get_rag_engine()
        synced_docs: list[str] = []
        for item in nodes:
            if item.get("obj_type") != "docx":
                continue
            node_token = item.get("node_token") or item.get("obj_token")
            title = item.get("title") or f"飞书文档-{node_token}"
            try:
                doc_data = self._run_lark_cli(
                    ["docs", "+fetch", "--doc", node_token, "--as", "user", "--format", "json"]
                )
            except Exception:
                continue
            raw_content = (
                doc_data.get("markdown")
                or doc_data.get("document", {}).get("content")
                or doc_data.get("content")
                or ""
            ).strip()
            markdown = self._docx_xml_to_markdown(raw_content) if "<" in raw_content else raw_content
            if not markdown or len(markdown) < 12:
                continue
            rag.ingest_document(
                title=f"[飞书Wiki] {title}",
                content=f"# {title}\n\n{markdown}" if not markdown.startswith("#") else markdown,
                source_type="feishu_wiki",
                source_ref=f"feishu://wiki/{node_token}",
                doc_id=f"feishu_{node_token[:16]}",
                reload_after=False,
            )
            synced_docs.append(title)

        if synced_docs:
            # Single Source of Truth: remove local_md seed duplicates once live Feishu Wiki docs are synced
            from backend.app.db.models import KnowledgeChunk, KnowledgeDoc
            from backend.app.db.session import get_db_session

            with get_db_session() as db:
                local_ids = [d.doc_id for d in db.query(KnowledgeDoc).filter(KnowledgeDoc.source_type == "local_md").all()]
                if local_ids:
                    db.query(KnowledgeChunk).filter(KnowledgeChunk.doc_id.in_(local_ids)).delete(synchronize_session=False)
                    db.query(KnowledgeDoc).filter(KnowledgeDoc.doc_id.in_(local_ids)).delete(synchronize_session=False)
            rag.reload_index()
        return {
            "ok": True,
            "mode": "lark-cli",
            "space_id": target_space,
            "synced": len(synced_docs),
            "titles": synced_docs,
            "message": f"已通过 lark-cli 同步 {len(synced_docs)} 篇飞书 Wiki 主知识库文档（已自动去重清理本地种子副本）。",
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

    def sync_wiki_space(self, space_id: str | None = None, limit: int = 15) -> dict[str, Any]:
        target_space = (space_id or self.settings.feishu_wiki_space_id).strip()
        if not target_space:
            return {"synced": 0, "ok": False, "message": "请先配置 FEISHU_WIKI_SPACE_ID（知识空间 ID）。"}

        if self._has_cli():
            try:
                return self._sync_via_cli(target_space, limit=limit)
            except Exception as exc:
                if not self.settings.has_feishu_wiki:
                    return {"synced": 0, "ok": False, "message": f"飞书 CLI 同步失败：{exc}"}

        if not self.settings.has_feishu_wiki:
            return {"synced": 0, "ok": False, "message": self.status()["hint"]}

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
                title=f"[飞书Wiki] {title}",
                content=f"# {title}\n\n{content}",
                source_type="feishu_wiki",
                source_ref=f"feishu://docx/{obj_token}",
                doc_id=f"feishu_{obj_token[:16]}",
                reload_after=False,
            )
            synced_docs.append(title)

        if synced_docs:
            rag.reload_index()
        return {"ok": True, "mode": "openapi", "space_id": target_space, "synced": len(synced_docs), "titles": synced_docs}


def send_feishu_hitl_webhook(ticket: dict[str, Any]) -> bool:
    """Optional Feishu group bot alert when a high-risk HITL ticket is created."""
    url = get_settings().feishu_webhook_url.strip()
    if not url:
        return False
    payload = {
        "msg_type": "interactive",
        "card": {
            "header": {
                "title": {"tag": "plain_text", "content": f"高风险售后审批待处理 | {ticket.get('ticket_id')}"},
                "template": "red",
            },
            "elements": [
                {
                    "tag": "markdown",
                    "content": (
                        f"**关联订单**：{ticket.get('order_id')}\n"
                        f"**工单类型**：{ticket.get('ticket_type')} | **涉及金额**：¥{ticket.get('amount_usd', 0):.0f}\n"
                        f"**拦截原因**：{ticket.get('hitl_reason') or ticket.get('reason')}\n"
                        f"请登录深域租机智能客服运营台【转人工与审批工单】进行审批。"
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
