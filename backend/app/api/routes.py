from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from backend.app.agent.orchestrator import run_agent_turn
from backend.app.agent.skills_loader import get_skills_registry
from backend.app.core.config import get_settings
from backend.app.db.models import (
    AfterSalesTicket,
    ChatFeedback,
    ConversationLog,
    Customer,
    Inventory,
    KnowledgeChunk,
    KnowledgeDoc,
    Order,
    Product,
    Shipment,
    UsageMetric,
)
from backend.app.db.seed import ensure_seeded
from backend.app.db.session import get_db_session
from backend.app.mcp_server.registry import (
    TOOL_DEFINITIONS,
    execute_mcp_tool,
    load_mcp_servers_config,
)
from backend.app.rag.chunker import extract_pdf_text
from backend.app.rag.engine import get_rag_engine
from backend.app.rag.feishu_sync import FeishuWikiSyncAdapter

router = APIRouter(prefix="/api")


# ---------- Schemas ----------
class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    session_id: str = "demo-session"
    customer_name: str = "在线客户"
    history: list[dict[str, str]] = Field(default_factory=list)


class AmapConfigRequest(BaseModel):
    amap_api_key: str = Field(..., min_length=8, max_length=128)


class InventoryUpdateRequest(BaseModel):
    available_qty: int = Field(..., ge=0, le=99999)
    restock_eta: str | None = None


class OrderStatusUpdateRequest(BaseModel):
    status: str = Field(..., pattern="^(PROCESSING|SHIPPED|DELIVERED|REFUNDED)$")


class TicketDecisionRequest(BaseModel):
    decision: str = Field(..., pattern="^(approve|reject|resolve)$")
    resolution_note: str = ""


class TicketReflowRequest(BaseModel):
    question: str = ""
    answer: str = ""


class SearchDebugRequest(BaseModel):
    query: str = Field(..., min_length=1)
    top_k: int = 5


class ReflowFAQRequest(BaseModel):
    question: str = Field(..., min_length=2)
    answer: str = Field(..., min_length=2)
    source_ref: str = "manual_reflow"


class MCPTestRequest(BaseModel):
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class FeedbackRequest(BaseModel):
    session_id: str
    user_query: str
    assistant_reply: str
    rating: str = Field(..., pattern="^(helpful|unhelpful)$")
    comment: str = ""


# ---------- Health & System ----------
@router.get("/health")
def health_check():
    settings = get_settings()
    ensure_seeded()
    rag = get_rag_engine()
    return {
        "status": "ok",
        "app_name": settings.app_name,
        "live_llm_enabled": settings.has_live_llm,
        "model_mode": settings.llm_fast_model if settings.has_live_llm else "local-deterministic-demo",
        "feishu_configured": settings.has_feishu_wiki,
        "skills_count": len(get_skills_registry().list_skills()),
        "mcp_tools_count": len(TOOL_DEFINITIONS),
        "rag_chunks_indexed": len(rag._chunks),
    }


# ---------- Chat & SSE Streaming ----------
@router.post("/chat")
def chat_sync(req: ChatRequest):
    result = run_agent_turn(
        req.message,
        session_id=req.session_id,
        history=req.history,
        customer_name=req.customer_name,
    )
    return result.to_dict()


@router.post("/chat/stream")
async def chat_stream(req: ChatRequest):
    async def event_generator():
        result = run_agent_turn(
            req.message,
            session_id=req.session_id,
            history=req.history,
            customer_name=req.customer_name,
        )
        payload = result.to_dict()

        yield {"event": "meta", "data": json.dumps({"sentiment": payload["sentiment"], "sentiment_label": payload["sentiment_label"]}, ensure_ascii=False)}
        if payload["trace"].get("active_skill"):
            yield {"event": "skill", "data": json.dumps(payload["trace"]["active_skill"], ensure_ascii=False)}
        for tc in payload["trace"].get("tool_calls", []):
            yield {"event": "tool_call", "data": json.dumps(tc, ensure_ascii=False)}
            await asyncio.sleep(0.04)
        for card in payload["ui_cards"]:
            yield {"event": "ui_card", "data": json.dumps(card, ensure_ascii=False)}
            await asyncio.sleep(0.03)

        # Stream reply text in smooth chunks for crisp UX
        text = payload["reply"]
        step = 18
        for i in range(0, len(text), step):
            yield {"event": "token", "data": json.dumps({"delta": text[i : i + step]}, ensure_ascii=False)}
            await asyncio.sleep(0.015)

        yield {"event": "done", "data": json.dumps(payload, ensure_ascii=False)}

    return EventSourceResponse(event_generator())


# ---------- Tickets & HITL Approval ----------
@router.get("/tickets")
def list_tickets():
    ensure_seeded()
    with get_db_session() as db:
        rows = db.query(AfterSalesTicket).order_by(AfterSalesTicket.created_at.desc()).all()
        return {
            "tickets": [
                {
                    "ticket_id": r.ticket_id,
                    "order_id": r.order_id,
                    "ticket_type": r.ticket_type,
                    "priority": r.priority,
                    "status": r.status,
                    "risk_level": r.risk_level,
                    "requires_hitl": r.requires_hitl,
                    "amount_usd": r.amount_usd,
                    "reason": r.reason,
                    "resolution_note": r.resolution_note,
                    "reflowed_to_kb": r.reflowed_to_kb,
                    "created_at": r.created_at.strftime("%Y-%m-%d %H:%M"),
                }
                for r in rows
            ]
        }


@router.post("/tickets/{ticket_id}/decision")
def decide_ticket(ticket_id: str, req: TicketDecisionRequest):
    ensure_seeded()
    now = datetime.now(timezone.utc)
    with get_db_session() as db:
        tk = db.get(AfterSalesTicket, ticket_id)
        if not tk:
            raise HTTPException(status_code=404, detail=f"工单 {ticket_id} 不存在")

        if req.decision == "approve":
            tk.status = "APPROVED"
            tk.resolution_note = req.resolution_note or "售后主管已批准高风险操作，系统已完成业务落库执行。"
            if tk.ticket_type == "refund":
                order = db.get(Order, tk.order_id)
                if order:
                    order.status = "REFUNDED"
        elif req.decision == "reject":
            tk.status = "REJECTED"
            tk.resolution_note = req.resolution_note or "售后主管已驳回该高风险申请，请转人工核实补充凭证。"
        else:
            tk.status = "RESOLVED"
            tk.resolution_note = req.resolution_note or "人工坐席已处理闭环。"
        tk.updated_at = now
        db.flush()
        return {
            "ok": True,
            "ticket_id": tk.ticket_id,
            "status": tk.status,
            "resolution_note": tk.resolution_note,
        }


@router.post("/tickets/{ticket_id}/reflow")
def reflow_ticket_to_kb(ticket_id: str, req: TicketReflowRequest):
    ensure_seeded()
    with get_db_session() as db:
        tk = db.get(AfterSalesTicket, ticket_id)
        if not tk:
            raise HTTPException(status_code=404, detail=f"工单 {ticket_id} 不存在")
        q = req.question.strip() or f"订单售后场景（{tk.ticket_type}）：{tk.reason}"
        a = req.answer.strip() or tk.resolution_note or f"按售后主管审核方案处理：{tk.reason}"
        tk.reflowed_to_kb = True
        tk.updated_at = datetime.now(timezone.utc)

    rag = get_rag_engine()
    res = rag.reflow_faq_entry(question=q, answer=a, source_ref=f"ticket:{ticket_id}")
    return {"ok": True, "ticket_id": ticket_id, "ingested": res}


# ---------- Knowledge Base & Hybrid RAG Studio ----------
@router.get("/knowledge/docs")
def list_knowledge_docs():
    rag = get_rag_engine()
    rag.ensure_initialized()
    with get_db_session() as db:
        docs = db.query(KnowledgeDoc).order_by(KnowledgeDoc.updated_at.desc()).all()
        return {
            "docs": [
                {
                    "doc_id": d.doc_id,
                    "title": d.title,
                    "source_type": d.source_type,
                    "source_ref": d.source_ref,
                    "chunk_count": d.chunk_count,
                    "updated_at": d.updated_at.strftime("%Y-%m-%d %H:%M"),
                }
                for d in docs
            ]
        }


@router.get("/knowledge/docs/{doc_id}/chunks")
def get_doc_chunks(doc_id: str):
    with get_db_session() as db:
        chunks = db.query(KnowledgeChunk).filter(KnowledgeChunk.doc_id == doc_id).all()
        return {
            "doc_id": doc_id,
            "chunks": [
                {
                    "chunk_id": c.chunk_id,
                    "section_path": c.section_path,
                    "content": c.content,
                    "token_estimate": c.token_estimate,
                }
                for c in chunks
            ],
        }


@router.post("/knowledge/upload")
async def upload_knowledge_file(
    file: UploadFile = File(...),
    title: str = Form(default=""),
):
    raw = await file.read()
    filename = file.filename or "uploaded.md"
    if filename.lower().endswith(".pdf"):
        text = extract_pdf_text(raw)
    else:
        text = raw.decode("utf-8", errors="ignore")
    if not text.strip():
        raise HTTPException(status_code=400, detail="上传文档内容为空")
    eff_title = title.strip() or filename.rsplit(".", 1)[0]
    res = get_rag_engine().ingest_document(
        title=eff_title,
        content=text,
        source_type="uploaded",
        source_ref=filename,
    )
    return {"ok": True, **res}


@router.post("/knowledge/reflow")
def reflow_faq(req: ReflowFAQRequest):
    res = get_rag_engine().reflow_faq_entry(req.question, req.answer, req.source_ref)
    return {"ok": True, **res}


@router.delete("/knowledge/docs/{doc_id}")
def delete_doc(doc_id: str):
    ok = get_rag_engine().delete_document(doc_id)
    if not ok:
        raise HTTPException(status_code=404, detail="文档不存在")
    return {"ok": True, "doc_id": doc_id}


@router.post("/knowledge/search")
def debug_hybrid_search(req: SearchDebugRequest):
    return get_rag_engine().search(query=req.query, top_k=req.top_k).to_dict()


@router.get("/knowledge/feishu/status")
def feishu_status():
    return FeishuWikiSyncAdapter().status()


@router.post("/knowledge/feishu/sync")
def feishu_sync(space_id: str = ""):
    return FeishuWikiSyncAdapter().sync_wiki_space(space_id=space_id or None)


# ---------- MCP Registry & Live Tester ----------
@router.get("/mcp/servers")
def list_mcp_servers():
    cfg = load_mcp_servers_config()
    return {
        "servers": cfg.get("mcpServers", {}),
        "tools": TOOL_DEFINITIONS,
        "skills": get_skills_registry().list_skills(),
    }


@router.post("/mcp/test")
def test_mcp_tool(req: MCPTestRequest):
    return execute_mcp_tool(req.tool_name, req.arguments)


# ---------- Feedback & Boss ROI Analytics ----------
@router.post("/feedback")
def submit_feedback(req: FeedbackRequest):
    with get_db_session() as db:
        fb = ChatFeedback(
            session_id=req.session_id,
            user_query=req.user_query,
            assistant_reply=req.assistant_reply,
            rating=req.rating,
            comment=req.comment,
        )
        db.add(fb)
        db.flush()
        return {"ok": True, "id": fb.id}


@router.get("/analytics/overview")
def analytics_overview():
    ensure_seeded()
    with get_db_session() as db:
        metrics = db.query(UsageMetric).all()
        tickets = db.query(AfterSalesTicket).all()
        docs_count = db.query(KnowledgeDoc).count()
        chunks_count = db.query(KnowledgeChunk).count()
        feedbacks = db.query(ChatFeedback).all()

    total_turns = len(metrics)
    avg_latency = int(sum(m.latency_ms for m in metrics) / total_turns) if total_turns else 0
    total_cost = round(sum(m.cost_cny for m in metrics), 4)
    avg_cost = round(total_cost / total_turns, 4) if total_turns else 0.0
    cache_hits = sum(1 for m in metrics if m.cache_hit)

    pending_hitl = sum(1 for t in tickets if t.status == "PENDING_APPROVAL")
    reflowed_count = sum(1 for t in tickets if t.reflowed_to_kb)
    helpful_count = sum(1 for f in feedbacks if f.rating == "helpful")

    return {
        "total_turns": total_turns,
        "avg_latency_ms": avg_latency,
        "total_cost_cny": total_cost,
        "avg_cost_cny": avg_cost,
        "human_cost_benchmark_cny": 8.5,  # 行业平均人工客服单次处理成本参考 ¥8.5
        "cache_hits": cache_hits,
        "docs_count": docs_count,
        "chunks_count": chunks_count,
        "tickets_total": len(tickets),
        "pending_hitl": pending_hitl,
        "reflowed_count": reflowed_count,
        "feedback_total": len(feedbacks),
        "feedback_helpful": helpful_count,
    }


# ---------- Eval Runner ----------
@router.get("/eval/report")
def get_eval_report():
    report_path = get_settings().project_root / "eval" / "last_report.json"
    if not report_path.exists():
        return {"has_report": False, "report": None}
    return {"has_report": True, "report": json.loads(report_path.read_text(encoding="utf-8"))}


@router.post("/eval/run")
def trigger_eval_run():
    from eval.run_eval import run_evaluation

    report = run_evaluation(save_report=True)
    return {"has_report": True, "report": report}


# ---------- Chat History Persistence (SQLite) ----------
@router.get("/chat/sessions")
def list_chat_sessions():
    ensure_seeded()
    with get_db_session() as db:
        rows = (
            db.query(ConversationLog)
            .filter(~ConversationLog.session_id.like("eval-%"))
            .filter(~ConversationLog.session_id.like("test-%"))
            .order_by(ConversationLog.created_at.desc())
            .all()
        )
        seen: dict[str, dict[str, Any]] = {}
        for r in rows:
            if r.session_id not in seen:
                seen[r.session_id] = {
                    "session_id": r.session_id,
                    "title": r.user_message[:22] + ("…" if len(r.user_message) > 22 else ""),
                    "customer_name": r.customer_name,
                    "preview": r.user_message[:40],
                    "updated_at": r.created_at.strftime("%m-%d %H:%M"),
                }
        return {"sessions": list(seen.values())}


@router.get("/chat/history/{session_id}")
def get_chat_history(session_id: str):
    ensure_seeded()
    with get_db_session() as db:
        rows = (
            db.query(ConversationLog)
            .filter(ConversationLog.session_id == session_id)
            .order_by(ConversationLog.id.asc())
            .all()
        )
        messages: list[dict[str, Any]] = []
        for r in rows:
            messages.append(
                {
                    "id": f"u-{r.id}",
                    "role": "user",
                    "content": r.user_message,
                }
            )
            messages.append(
                {
                    "id": f"a-{r.id}",
                    "role": "assistant",
                    "content": r.assistant_reply,
                    "ui_cards": json.loads(r.cards_json or "[]"),
                    "trace": {
                        "model_used": r.model_used,
                        "latency_ms": r.latency_ms,
                        "cost_cny": r.cost_cny,
                        "rag_max_confidence": r.rag_confidence,
                        "check_steps": json.loads(r.check_steps_json or "[]"),
                        "tool_calls": json.loads(r.tool_calls_json or "[]"),
                    },
                }
            )
        return {"session_id": session_id, "messages": messages}


@router.delete("/chat/history/{session_id}")
def delete_chat_history(session_id: str):
    with get_db_session() as db:
        db.query(ConversationLog).filter(ConversationLog.session_id == session_id).delete()
    return {"ok": True, "session_id": session_id}


# ---------- Admin Conversation Flow Logs & Live Integrations ----------
@router.get("/logs/conversations")
def list_conversation_logs(limit: int = 30):
    ensure_seeded()
    with get_db_session() as db:
        rows = (
            db.query(ConversationLog)
            .filter(~ConversationLog.session_id.like("eval-%"))
            .filter(~ConversationLog.session_id.like("test-%"))
            .order_by(ConversationLog.created_at.desc())
            .limit(min(limit, 100))
            .all()
        )
        return {
            "logs": [
                {
                    "id": r.id,
                    "session_id": r.session_id,
                    "customer_name": r.customer_name,
                    "user_message": r.user_message,
                    "assistant_reply": r.assistant_reply,
                    "model_used": r.model_used,
                    "skill_used": r.skill_used,
                    "sentiment_label": r.sentiment_label,
                    "blocked_injection": r.blocked_injection,
                    "refused_low_confidence": r.refused_low_confidence,
                    "rag_confidence": r.rag_confidence,
                    "latency_ms": r.latency_ms,
                    "cost_cny": r.cost_cny,
                    "check_steps": json.loads(r.check_steps_json or "[]"),
                    "tool_calls": json.loads(r.tool_calls_json or "[]"),
                    "cards": json.loads(r.cards_json or "[]"),
                    "created_at": r.created_at.strftime("%H:%M:%S"),
                }
                for r in rows
            ]
        }


@router.get("/settings/integrations")
def get_integrations_status():
    s = get_settings()
    return {
        "llm_live": s.has_live_llm,
        "llm_fast_model": s.llm_fast_model,
        "llm_strong_model": s.llm_strong_model,
        "llm_fallback_model": s.llm_fallback_model,
        "amap_configured": bool(s.amap_api_key.strip()),
        "amap_key_masked": (s.amap_api_key[:6] + "****" + s.amap_api_key[-4:]) if len(s.amap_api_key.strip()) >= 12 else "",
        "feishu_configured": s.has_feishu_wiki,
    }


@router.post("/settings/amap")
def save_and_test_amap_key(req: AmapConfigRequest):
    from backend.app.mcp_server.amap_client import query_amap_delivery_and_weather

    key = req.amap_api_key.strip()
    env_path = get_settings().project_root / ".env"
    lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    replaced = False
    new_lines = []
    for ln in lines:
        if ln.startswith("AMAP_API_KEY="):
            new_lines.append(f'AMAP_API_KEY="{key}"')
            replaced = True
        else:
            new_lines.append(ln)
    if not replaced:
        new_lines.append(f'AMAP_API_KEY="{key}"')
    env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")

    # Reload cached Settings so new key takes effect immediately without restart
    get_settings.cache_clear()
    probe = query_amap_delivery_and_weather("深圳市南山区科技园", "深圳市")
    return {
        "ok": True,
        "amap_live": probe.get("amap_live", False),
        "source": probe.get("source"),
        "probe_preview": {
            "nearest_store": probe["nearest_store"]["name"],
            "distance_km": probe["distance_km"],
            "weather": probe["weather"]["weather"],
            "temp": probe["weather"]["temp"],
        },
    }


# ---------- Production Merchant Admin CRUD (Customers / Orders / Products & Inventory) ----------
@router.get("/admin/customers")
def list_admin_customers():
    ensure_seeded()
    with get_db_session() as db:
        rows = db.query(Customer).order_by(Customer.total_spend_cny.desc()).all()
        return {
            "customers": [
                {
                    "customer_id": c.customer_id,
                    "name": c.name,
                    "phone": c.phone,
                    "tier": c.tier,
                    "total_spend_cny": c.total_spend_cny,
                    "orders_count": c.orders_count,
                    "preferred_size": c.preferred_size,
                    "city": c.city,
                    "default_address": c.default_address,
                    "tags": c.tags,
                    "created_at": c.created_at.strftime("%Y-%m-%d"),
                }
                for c in rows
            ]
        }


@router.get("/admin/orders")
def list_admin_orders():
    ensure_seeded()
    with get_db_session() as db:
        orders = db.query(Order).order_by(Order.created_at.desc()).all()
        prods = {p.sku: p for p in db.query(Product).all()}
        ships = {s.order_id: s for s in db.query(Shipment).all()}
        return {
            "orders": [
                {
                    "order_id": o.order_id,
                    "customer_name": o.customer_name,
                    "customer_phone": o.customer_email,
                    "channel": o.channel,
                    "sku": o.sku,
                    "product_name": o.product_name,
                    "image_url": prods[o.sku].image_url if o.sku in prods else "/images/product-coat.jpg",
                    "quantity": o.quantity,
                    "amount_cny": o.amount_usd,
                    "status": o.status,
                    "warehouse": o.warehouse,
                    "shipping_address": o.shipping_address,
                    "tracking_no": ships[o.order_id].tracking_no if o.order_id in ships else "",
                    "carrier": ships[o.order_id].carrier if o.order_id in ships else "待揽收",
                    "shipment_status": ships[o.order_id].status if o.order_id in ships else "PENDING",
                    "created_at": o.created_at.strftime("%Y-%m-%d %H:%M"),
                }
                for o in orders
            ]
        }


@router.patch("/admin/orders/{order_id}")
def update_admin_order_status(order_id: str, req: OrderStatusUpdateRequest):
    ensure_seeded()
    with get_db_session() as db:
        order = db.get(Order, order_id)
        if not order:
            raise HTTPException(status_code=404, detail="订单不存在")
        order.status = req.status
        db.flush()
        return {"ok": True, "order_id": order.order_id, "status": order.status}


@router.get("/admin/products")
def list_admin_products():
    ensure_seeded()
    with get_db_session() as db:
        products = db.query(Product).order_by(Product.monthly_sales.desc()).all()
        invs = db.query(Inventory).order_by(Inventory.sku, Inventory.warehouse).all()
        inv_map: dict[str, list[dict[str, Any]]] = {}
        for r in invs:
            inv_map.setdefault(r.sku, []).append(
                {
                    "id": r.id,
                    "warehouse": r.warehouse,
                    "available_qty": r.available_qty,
                    "safety_stock": r.safety_stock,
                    "restock_eta": r.restock_eta,
                }
            )
        return {
            "products": [
                {
                    "sku": p.sku,
                    "name": p.name,
                    "category": p.category,
                    "color": p.color,
                    "sizes": p.sizes,
                    "fabric": p.fabric,
                    "tag_price_cny": p.tag_price_cny,
                    "member_price_cny": p.member_price_cny,
                    "image_url": p.image_url,
                    "monthly_sales": p.monthly_sales,
                    "is_active": p.is_active,
                    "total_stock": sum(x["available_qty"] for x in inv_map.get(p.sku, [])),
                    "stores": inv_map.get(p.sku, []),
                }
                for p in products
            ]
        }


@router.patch("/admin/inventory/{inv_id}")
def update_admin_inventory(inv_id: int, req: InventoryUpdateRequest):
    ensure_seeded()
    with get_db_session() as db:
        row = db.get(Inventory, inv_id)
        if not row:
            raise HTTPException(status_code=404, detail="门店库存记录不存在")
        row.available_qty = req.available_qty
        if req.restock_eta is not None:
            row.restock_eta = req.restock_eta
        db.flush()
        return {"ok": True, "id": row.id, "available_qty": row.available_qty}
