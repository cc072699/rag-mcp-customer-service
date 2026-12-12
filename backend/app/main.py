from __future__ import annotations

from contextlib import asynccontextmanager
import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.app.api.routes import router as api_router
from backend.app.core.config import get_settings
from backend.app.db.seed import ensure_seeded
from backend.app.mcp_server.registry import TOOL_DEFINITIONS, execute_mcp_tool
from backend.app.rag.engine import get_rag_engine


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_seeded()
    get_rag_engine().ensure_initialized()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router)

    # Standard MCP Streamable HTTP JSON-RPC 2.0 endpoint (compatible with Cursor, Claude, Dify, Coze & Remote MCP Client)
    @app.post("/mcp")
    async def mcp_streamable_http_endpoint(request: Request):
        body: dict[str, Any] = await request.json()
        req_id = body.get("id")
        method = str(body.get("method") or "")
        params = body.get("params") or {}

        if method == "initialize":
            return JSONResponse(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {"tools": {"listChanged": False}},
                        "serverInfo": {"name": "shenyu-rental", "version": "1.5.0"},
                    },
                }
            )
        if method in ("notifications/initialized", "ping"):
            return JSONResponse({"jsonrpc": "2.0", "id": req_id, "result": {}})
        if method == "tools/list":
            return JSONResponse(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"tools": TOOL_DEFINITIONS},
                }
            )
        if method == "tools/call":
            t_name = str(params.get("name") or "")
            t_args = params.get("arguments") or {}
            exec_res = execute_mcp_tool(t_name, t_args)
            return JSONResponse(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "isError": not exec_res.get("ok", False),
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(exec_res.get("result", {}), ensure_ascii=False),
                            }
                        ],
                    },
                }
            )
        return JSONResponse(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            },
            status_code=200,
        )

    # Serve compiled Vite static frontend in single-process production mode (2C2G friendly)
    dist_dir = settings.project_root / "frontend" / "dist"
    assets_dir = dist_dir / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    if (dist_dir / "index.html").exists():
        @app.get("/{full_path:path}")
        async def serve_spa(full_path: str):
            candidate = dist_dir / full_path
            if full_path and candidate.is_file():
                return FileResponse(str(candidate))
            return FileResponse(
                str(dist_dir / "index.html"),
                headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
            )

    return app


app = create_app()
