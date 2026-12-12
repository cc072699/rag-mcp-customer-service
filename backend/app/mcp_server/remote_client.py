from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from typing import Any

import httpx

from backend.app.db.models import SystemSetting
from backend.app.db.session import get_db_session

_SETTINGS_KEY = "remote_mcp_servers"


def _parse_mcp_response(resp: httpx.Response) -> dict[str, Any]:
    ct = resp.headers.get("content-type", "")
    if "text/event-stream" in ct:
        for line in resp.text.splitlines():
            if line.startswith("data:"):
                raw = line[5:].strip()
                if raw:
                    try:
                        return json.loads(raw)
                    except Exception:
                        continue
        return {}
    try:
        return resp.json()
    except Exception:
        return {"raw_text": resp.text[:500]}


def _rpc_call(url: str, method: str, params: dict[str, Any] | None = None, api_token: str = "") -> tuple[bool, Any]:
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    if api_token.strip():
        headers["Authorization"] = f"Bearer {api_token.strip()}"

    body = {
        "jsonrpc": "2.0",
        "id": int(time.time() * 1000) % 100000,
        "method": method,
        "params": params or {},
    }
    try:
        resp = httpx.post(url.strip(), headers=headers, json=body, timeout=15.0)
        resp.raise_for_status()
        data = _parse_mcp_response(resp)
        if "error" in data:
            return False, data["error"]
        return True, data.get("result", data)
    except Exception as exc:
        return False, str(exc)


def probe_remote_mcp(url: str, api_token: str = "") -> dict[str, Any]:
    """Perform standard MCP JSON-RPC `initialize` + `tools/list` discovery against any Streamable HTTP MCP server."""
    t0 = time.perf_counter()
    # 1. Optional initialize handshake (some hosted MCP servers require or ignore it)
    _rpc_call(
        url,
        "initialize",
        {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "shenyu-rental-mcp-client", "version": "1.0.0"},
        },
        api_token=api_token,
    )
    # 2. Discover tools dynamically
    ok, res = _rpc_call(url, "tools/list", {}, api_token=api_token)
    latency_ms = int((time.perf_counter() - t0) * 1000)
    if not ok:
        return {"ok": False, "latency_ms": latency_ms, "error": str(res), "tools": []}

    raw_tools = res.get("tools", []) if isinstance(res, dict) else []
    tools = [
        {
            "name": t.get("name", ""),
            "description": (t.get("description") or "")[:180],
            "inputSchema": t.get("inputSchema") or {},
        }
        for t in raw_tools
        if isinstance(t, dict) and t.get("name")
    ]
    return {"ok": True, "latency_ms": latency_ms, "tools_count": len(tools), "tools": tools}


def list_remote_mcp_servers() -> list[dict[str, Any]]:
    try:
        with get_db_session() as db:
            row = db.get(SystemSetting, _SETTINGS_KEY)
            if not row:
                return []
            items = json.loads(row.value or "[]")
            return items if isinstance(items, list) else []
    except Exception:
        return []


def _save_remote_mcp_servers(servers: list[dict[str, Any]]) -> None:
    now = datetime.now(timezone.utc)
    raw = json.dumps(servers, ensure_ascii=False)
    with get_db_session() as db:
        row = db.get(SystemSetting, _SETTINGS_KEY)
        if row:
            row.value = raw
            row.updated_at = now
        else:
            db.add(SystemSetting(key=_SETTINGS_KEY, value=raw, updated_at=now))


def register_remote_mcp_server(name: str, url: str, description: str = "", api_token: str = "") -> dict[str, Any]:
    probe = probe_remote_mcp(url, api_token=api_token)
    servers = [s for s in list_remote_mcp_servers() if s.get("name") != name]
    entry = {
        "name": name.strip(),
        "url": url.strip(),
        "description": description.strip() or f"外部 Hosted MCP（已发现 {probe.get('tools_count', 0)} 个工具）",
        "has_token": bool(api_token.strip()),
        "api_token": api_token.strip(),
        "status": "online" if probe["ok"] else "offline",
        "tools": probe.get("tools", []),
        "latency_ms": probe.get("latency_ms", 0),
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
    }
    servers.append(entry)
    _save_remote_mcp_servers(servers)
    safe_entry = {k: v for k, v in entry.items() if k != "api_token"}
    return {"ok": probe["ok"], "server": safe_entry, "error": probe.get("error")}


def delete_remote_mcp_server(name: str) -> bool:
    servers = list_remote_mcp_servers()
    next_list = [s for s in servers if s.get("name") != name]
    if len(next_list) == len(servers):
        return False
    _save_remote_mcp_servers(next_list)
    return True


def call_remote_mcp_tool(server_name: str, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    t0 = time.perf_counter()
    servers = list_remote_mcp_servers()
    target = next((s for s in servers if s.get("name") == server_name), None)
    if not target:
        return {"ok": False, "error": f"未找到外部 MCP 服务：{server_name}"}

    ok, res = _rpc_call(
        target["url"],
        "tools/call",
        {"name": tool_name, "arguments": arguments},
        api_token=target.get("api_token", ""),
    )
    latency_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "ok": ok,
        "server": server_name,
        "tool": tool_name,
        "latency_ms": latency_ms,
        "result" if ok else "error": res,
    }
