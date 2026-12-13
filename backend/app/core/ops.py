from __future__ import annotations

import shutil
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from backend.app.core.config import get_settings
from backend.app.db.session import get_db_session

_STARTED_AT = time.time()


def _sqlite_path() -> Path | None:
    url = get_settings().database_url
    if url.startswith("sqlite:///"):
        return Path(url.replace("sqlite:///", "", 1))
    return None


def deep_health() -> dict[str, Any]:
    """Readiness probe that actually touches every dependency (DB, RAG, LLM, Amap, Feishu, disk)."""
    from sqlalchemy import text

    from backend.app.mcp_server.feishu_bitable import get_bitable_status
    from backend.app.rag.engine import get_rag_engine

    s = get_settings()
    checks: dict[str, Any] = {}

    t0 = time.perf_counter()
    try:
        with get_db_session() as db:
            db.execute(text("SELECT 1"))
        checks["database"] = {"ok": True, "latency_ms": int((time.perf_counter() - t0) * 1000)}
    except Exception as exc:  # pragma: no cover - defensive
        checks["database"] = {"ok": False, "error": str(exc)[:120]}

    rag = get_rag_engine()
    chunk_n = len(getattr(rag, "_chunks", []) or [])
    checks["knowledge_base"] = {"ok": chunk_n > 0, "chunks": chunk_n}
    checks["llm"] = {"ok": s.has_live_llm, "mode": "live" if s.has_live_llm else "local-deterministic"}
    checks["amap"] = {"ok": bool(s.amap_api_key.strip())}
    bt = get_bitable_status()
    checks["feishu"] = {
        "ok": bool(bt.get("configured")),
        "bitable": bool(bt.get("configured")),
        "bot_dm": bool(bt.get("bot_dm_ready")),
    }

    p = _sqlite_path()
    if p and p.exists():
        total, used, free = shutil.disk_usage(p.parent)
        checks["storage"] = {
            "ok": free > 200 * 1024 * 1024,
            "db_size_mb": round(p.stat().st_size / 1024 / 1024, 2),
            "disk_free_gb": round(free / 1024**3, 1),
        }

    backups = list_backups()
    checks["backup"] = {
        "ok": bool(backups),
        "latest": backups[0]["name"] if backups else None,
        "count": len(backups),
    }

    critical_ok = checks["database"]["ok"] and checks["knowledge_base"]["ok"]
    return {
        "status": "ok" if critical_ok else "degraded",
        "uptime_seconds": int(time.time() - _STARTED_AT),
        "auth_enabled": bool(s.admin_password),
        "checks": checks,
    }


def backup_dir() -> Path:
    d = get_settings().project_root / "data" / "backups"
    d.mkdir(parents=True, exist_ok=True)
    return d


def list_backups() -> list[dict[str, Any]]:
    items = sorted(backup_dir().glob("shenyu-*.db"), key=lambda f: f.stat().st_mtime, reverse=True)
    return [
        {
            "name": f.name,
            "size_mb": round(f.stat().st_size / 1024 / 1024, 2),
            "created_at": datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
        }
        for f in items
    ]


def backup_database() -> dict[str, Any]:
    """Online consistent SQLite backup (safe while the service is running in WAL mode), keeps last N copies."""
    src_path = _sqlite_path()
    if not src_path or not src_path.exists():
        return {"ok": False, "message": "当前不是 SQLite 数据库，请使用 pg_dump 备份"}
    dest = backup_dir() / f"shenyu-{datetime.now().strftime('%Y%m%d-%H%M%S')}.db"
    src = sqlite3.connect(str(src_path))
    dst = sqlite3.connect(str(dest))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()

    keep = max(1, get_settings().backup_keep)
    for old in sorted(backup_dir().glob("shenyu-*.db"), key=lambda f: f.stat().st_mtime, reverse=True)[keep:]:
        old.unlink(missing_ok=True)
    return {
        "ok": True,
        "file": dest.name,
        "size_mb": round(dest.stat().st_size / 1024 / 1024, 2),
        "kept": min(keep, len(list_backups())),
    }
