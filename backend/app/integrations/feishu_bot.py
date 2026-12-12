"""Lightweight Feishu IM Bot Bridge for 深域租机智能客服.

Reuses the authenticated local `lark-cli` (no public webhook IP needed!):
    python -m backend.app.integrations.feishu_bot
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys

from backend.app.agent.orchestrator import run_agent_turn
from backend.app.db.seed import ensure_seeded
from backend.app.rag.engine import get_rag_engine


def _send_feishu_reply(chat_id: str, text: str) -> bool:
    cli_bin = shutil.which("lark-cli")
    if not cli_bin:
        return False
    proc = subprocess.run(
        [
            cli_bin,
            "im",
            "+messages-send",
            "--as",
            "bot",
            "--chat-id",
            chat_id,
            "--text",
            text[:1800],
            "--format",
            "json",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
    )
    return proc.returncode == 0


def run_feishu_bot_bridge() -> None:
    cli_bin = shutil.which("lark-cli")
    if not cli_bin:
        print("[FeishuBot] 未检测到 lark-cli，请先安装并登录 lark-cli。", file=sys.stderr)
        sys.exit(1)

    ensure_seeded()
    get_rag_engine().ensure_initialized()
    print("[FeishuBot] 正在监听飞书实时消息事件 (im.message.receive_v1)...", flush=True)

    proc = subprocess.Popen(
        [cli_bin, "event", "consume", "im.message.receive_v1"],
        stdout=subprocess.PIPE,
        stderr=sys.stderr,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        line = line.strip()
        if not line or not line.startswith("{"):
            continue
        try:
            evt = json.loads(line)
            msg = evt.get("event", {}).get("message", {}) or evt.get("message", {})
            chat_id = msg.get("chat_id", "")
            raw_content = msg.get("content", "")
            content_obj = json.loads(raw_content) if raw_content.startswith("{") else {"text": raw_content}
            user_text = (content_obj.get("text") or "").strip()
            if not chat_id or not user_text:
                continue
            print(f"[FeishuBot] 收到消息 ({chat_id}): {user_text}", flush=True)
            result = run_agent_turn(user_text, session_id=f"feishu-{chat_id}", customer_name="飞书在线用户")
            _send_feishu_reply(chat_id, result.reply)
            print(f"[FeishuBot] 已自动回复 ({result.trace.get('latency_ms', 0)}ms)", flush=True)
        except Exception as exc:
            print(f"[FeishuBot] 处理异常: {exc}", file=sys.stderr, flush=True)


if __name__ == "__main__":
    run_feishu_bot_bridge()
