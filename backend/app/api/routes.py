from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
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

        # Stream reply text in smooth chunks for crisp UX (skip if AI is silent during human takeover)
        text = payload.get("reply") or ""
        if text:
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
        status_cn_map = {
            "APPROVED": "已批准执行",
            "REJECTED": "已驳回",
            "RESOLVED": "已完结",
        }
        ticket_snapshot = {
            "ticket_id": tk.ticket_id,
            "order_id": tk.order_id,
            "ticket_type": tk.ticket_type,
            "status": tk.status,
            "status_cn": status_cn_map.get(tk.status, tk.status),
            "amount_usd": tk.amount_usd,
            "amount_cny": tk.amount_usd,
            "requires_hitl": tk.requires_hitl,
            "reason": tk.reason,
            "resolution_note": tk.resolution_note,
            "created_at": tk.created_at.strftime("%Y-%m-%d %H:%M"),
        }

        # Proactive Customer Notification: push live approval/rejection update + ticket_card directly into customer's chat thread!
        related_log = (
            db.query(ConversationLog)
            .filter(~ConversationLog.session_id.like("eval-%"))
            .filter(~ConversationLog.session_id.like("test-%"))
            .filter(
                (ConversationLog.cards_json.contains(tk.order_id))
                | (ConversationLog.cards_json.contains(tk.ticket_id))
                | (ConversationLog.user_message.contains(tk.order_id))
            )
            .order_by(ConversationLog.id.desc())
            .first()
        )
        if related_log:
            if tk.status == "APPROVED":
                push_text = f"【工单进度主动通知】您好！您订单 {tk.order_id} 的申请（工单 {tk.ticket_id}）已由运营主管**批准通过**。\n处理意见：{tk.resolution_note}"
            elif tk.status == "REJECTED":
                push_text = f"【工单进度主动通知】您好！您订单 {tk.order_id} 的申请（工单 {tk.ticket_id}）经运营主管核实**暂未通过（已驳回）**。\n驳回原因：{tk.resolution_note}\n如有疑问可随时回复或点击上方「转人工客服」与主管直接沟通～"
            else:
                push_text = f"【工单进度主动通知】您好！您的售后工单 {tk.ticket_id}（订单 {tk.order_id}）已处理完毕。\n处理结论：{tk.resolution_note}"
            db.add(
                ConversationLog(
                    session_id=related_log.session_id,
                    customer_name=related_log.customer_name,
                    user_message="[系统主动推送工单审批结果]",
                    assistant_reply=push_text,
                    model_used="人工客服坐席",
                    skill_used="ticket_decision_push",
                    sentiment_label="审批通知",
                    rag_confidence=1.0,
                    latency_ms=0,
                    cost_cny=0.0,
                    check_steps_json=json.dumps([f"审批结果（{ticket_snapshot['status_cn']}）已主动推送至客户会话"], ensure_ascii=False),
                    tool_calls_json="[]",
                    cards_json=json.dumps([{"type": "ticket_card", "data": ticket_snapshot}], ensure_ascii=False),
                )
            )

    # Sync decision & supervisor opinion back to Feishu Bitable in-place (async so UI responds fast)
    import threading
    from backend.app.mcp_server.feishu_bitable import sync_ticket_to_bitable

    threading.Thread(
        target=sync_ticket_to_bitable,
        args=(ticket_snapshot,),
        kwargs={"notify_bot": True},
        daemon=True,
    ).start()

    return {
        "ok": True,
        "ticket_id": ticket_snapshot["ticket_id"],
        "status": ticket_snapshot["status"],
        "resolution_note": ticket_snapshot["resolution_note"],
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
def list_chat_sessions(ids: str = ""):
    """Customer-side history list. In production mode (ADMIN_PASSWORD set) a visitor only sees the
    session ids their own browser holds, so one customer can never enumerate another's conversations."""
    ensure_seeded()
    prod_mode = bool(get_settings().admin_password)
    own_ids = {x.strip() for x in ids.split(",") if x.strip()}
    if prod_mode and not own_ids:
        return {"sessions": []}
    with get_db_session() as db:
        q = (
            db.query(ConversationLog)
            .filter(~ConversationLog.session_id.like("eval-%"))
            .filter(~ConversationLog.session_id.like("test-%"))
        )
        if prod_mode:
            q = q.filter(ConversationLog.session_id.in_(own_ids))
        rows = q.order_by(ConversationLog.created_at.desc()).all()
        seen: dict[str, dict[str, Any]] = {}
        for r in rows:
            if r.session_id not in seen:
                title_src = r.user_message if not r.user_message.startswith("[") else r.assistant_reply
                seen[r.session_id] = {
                    "session_id": r.session_id,
                    "title": title_src[:22] + ("…" if len(title_src) > 22 else ""),
                    "customer_name": r.customer_name,
                    "preview": title_src[:40],
                    "updated_at": r.created_at.strftime("%m-%d %H:%M"),
                }
        return {"sessions": list(seen.values())}


class LoginRequest(BaseModel):
    password: str = ""


@router.get("/auth/status")
def auth_status():
    return {"auth_enabled": bool(get_settings().admin_password)}


@router.post("/auth/login")
def auth_login(req: LoginRequest):
    from backend.app.core.security import check_password, issue_token

    if not get_settings().admin_password:
        return {"ok": True, "token": "", "auth_enabled": False}
    if not check_password(req.password):
        raise HTTPException(status_code=401, detail="密码错误")
    return {"ok": True, "token": issue_token(), "auth_enabled": True}


@router.get("/health/deep")
def health_deep():
    from backend.app.core.ops import deep_health

    return deep_health()


@router.post("/admin/backup")
def admin_backup():
    from backend.app.core.ops import backup_database, list_backups

    res = backup_database()
    return {**res, "backups": list_backups()}


@router.get("/admin/backups")
def admin_backups():
    from backend.app.core.ops import list_backups

    return {"backups": list_backups()}


@router.get("/catalog")
def public_catalog():
    """Public read-only catalog for the customer-facing equipment drawer (no admin API exposure)."""
    return list_admin_products()


@router.get("/chat/history/{session_id}")
def get_chat_history(session_id: str):
    from backend.app.core.takeover import get_takeover_state

    ensure_seeded()
    takeover = get_takeover_state(session_id, auto_expire=True)
    with get_db_session() as db:
        rows = (
            db.query(ConversationLog)
            .filter(ConversationLog.session_id == session_id)
            .order_by(ConversationLog.id.asc())
            .all()
        )
        messages: list[dict[str, Any]] = []
        for r in rows:
            is_human = r.model_used == "人工客服坐席"
            is_waiting_human = r.model_used == "人工等待回复"
            is_system = r.model_used == "系统提示"
            if is_waiting_human:
                if r.user_message:
                    messages.append(
                        {
                            "id": f"u-{r.id}",
                            "role": "user",
                            "content": r.user_message,
                            "created_at": r.created_at.strftime("%H:%M:%S"),
                        }
                    )
                continue
            if is_system:
                if r.user_message:
                    messages.append(
                        {
                            "id": f"u-{r.id}",
                            "role": "user",
                            "content": r.user_message,
                            "created_at": r.created_at.strftime("%H:%M:%S"),
                        }
                    )
                if r.assistant_reply:
                    messages.append(
                        {
                            "id": f"sys-{r.id}",
                            "log_id": r.id,
                            "role": "system",
                            "is_system": True,
                            "content": r.assistant_reply,
                            "created_at": r.created_at.strftime("%H:%M:%S"),
                        }
                    )
                continue
            if not is_human and r.user_message:
                messages.append(
                    {
                        "id": f"u-{r.id}",
                        "role": "user",
                        "content": r.user_message,
                        "created_at": r.created_at.strftime("%H:%M:%S"),
                    }
                )
            if r.assistant_reply:
                messages.append(
                    {
                        "id": f"a-{r.id}",
                        "log_id": r.id,
                        "role": "assistant",
                        "content": r.assistant_reply,
                        "is_human": is_human,
                        "created_at": r.created_at.strftime("%H:%M:%S"),
                        "ui_cards": json.loads(r.cards_json or "[]"),
                        "trace": {
                            "model_used": r.model_used,
                            "skill_used": r.skill_used,
                            "sentiment_label": r.sentiment_label,
                            "blocked_injection": r.blocked_injection,
                            "refused_low_confidence": r.refused_low_confidence,
                            "latency_ms": r.latency_ms,
                            "cost_cny": r.cost_cny,
                            "rag_max_confidence": r.rag_confidence,
                            "check_steps": json.loads(r.check_steps_json or "[]"),
                            "tool_calls": json.loads(r.tool_calls_json or "[]"),
                        },
                    }
                )
        return {"session_id": session_id, "messages": messages, "takeover": takeover}


class TakeoverActionRequest(BaseModel):
    actor: str = "customer"  # customer | agent
    operator_name: str = "客服主管"
    customer_name: str = "在线顾客"
    reason: str = ""


@router.post("/chat/takeover/{session_id}/start")
def start_human_takeover(session_id: str, req: TakeoverActionRequest, request: Request):
    from backend.app.agent.orchestrator import _notify_feishu_human_request_async
    from backend.app.core.security import extract_token, verify_token
    from backend.app.core.takeover import enter_human_takeover

    if req.actor == "agent" and get_settings().admin_password and not verify_token(extract_token(request)):
        raise HTTPException(status_code=401, detail="坐席接管操作需要运营后台登录凭证")

    ensure_seeded()
    state = enter_human_takeover(
        session_id,
        started_by=req.actor,
        operator_name=req.operator_name,
        customer_name=req.customer_name,
        reason=req.reason,
        write_notice=True,
    )
    if req.actor == "customer":
        _notify_feishu_human_request_async(session_id, req.customer_name, req.reason or "客户在前台点击了转人工客服")
    return {"ok": True, "session_id": session_id, "takeover": state}


@router.post("/chat/takeover/{session_id}/stop")
def stop_human_takeover(session_id: str, req: TakeoverActionRequest, request: Request):
    from backend.app.core.security import extract_token, verify_token
    from backend.app.core.takeover import exit_human_takeover

    if req.actor == "agent" and get_settings().admin_password and not verify_token(extract_token(request)):
        raise HTTPException(status_code=401, detail="坐席结束接管需要运营后台登录凭证")

    ensure_seeded()
    state = exit_human_takeover(
        session_id,
        ended_by=req.actor,
        customer_name=req.customer_name,
    )
    return {"ok": True, "session_id": session_id, "takeover": state}


class RefundConfirmRequest(BaseModel):
    session_id: str
    order_id: str
    reason: str = "临时改期/行程有变"
    note: str = ""
    customer_name: str = "在线顾客"


@router.post("/chat/refund/confirm")
def confirm_customer_refund(req: RefundConfirmRequest):
    """Customer clicks '确认提交退款申请' on the interactive refund_confirm_card -> verifies session owns order, then executes real MCP ticket creation."""
    from backend.app.core.policy import get_runtime_policy
    from backend.app.mcp_server.feishu_bitable import sync_ticket_to_bitable

    ensure_seeded()
    clean_oid = req.order_id.strip().upper()
    with get_db_session() as db:
        # Anti-IDOR check: ensure this session actually verified and viewed this order before allowing refund submission!
        verified_in_session = (
            db.query(ConversationLog)
            .filter(
                ConversationLog.session_id == req.session_id,
                ConversationLog.cards_json.contains(clean_oid),
            )
            .first()
        )
        if not verified_in_session:
            raise HTTPException(status_code=403, detail="请先在当前会话中完成订单核验（提供完整订单号或姓名+手机尾号后4位）后再提交退款申请")

        order = db.get(Order, clean_oid)
        if not order:
            raise HTTPException(status_code=404, detail=f"未找到订单 {req.order_id}")
        if order.status == "REFUNDED":
            return {"ok": True, "already_refunded": True, "message": f"订单 {order.order_id} 已完成退款，无需重复申请。"}

        existing = (
            db.query(AfterSalesTicket)
            .filter(
                AfterSalesTicket.order_id == order.order_id,
                AfterSalesTicket.ticket_type == "refund",
                AfterSalesTicket.status.in_(["OPEN", "PENDING_APPROVAL"]),
            )
            .first()
        )
        if existing:
            return {
                "ok": True,
                "duplicate": True,
                "ticket": {
                    "ticket_id": existing.ticket_id,
                    "order_id": existing.order_id,
                    "status": existing.status,
                    "requires_hitl": existing.requires_hitl,
                    "amount_cny": existing.amount_usd,
                    "reason": existing.reason,
                },
                "message": f"该订单已有进行中的退款工单 {existing.ticket_id}，无需重复提交。",
            }

        order_status = order.status
        order_amount = float(order.amount_usd)
        product_name = order.product_name
        cust_name = order.customer_name or req.customer_name
        oid = order.order_id

    full_reason = f"客户确认申请退租退款（{req.reason}）" + (f"｜补充说明：{req.note.strip()}" if req.note.strip() else "")
    tk_exec = execute_mcp_tool(
        "create_aftersales_ticket",
        {
            "order_id": oid,
            "ticket_type": "refund",
            "reason": full_reason,
            "amount_usd": order_amount,
            "priority": "HIGH" if order_status == "SHIPPED" or order_amount > 500 else "MEDIUM",
        },
    )
    if not tk_exec.get("ok") or not tk_exec.get("result", {}).get("created"):
        raise HTTPException(status_code=500, detail="退款工单创建失败，请稍后重试")

    ticket = tk_exec["result"]["ticket"]
    hitl_threshold = float(get_runtime_policy().get("hitl_amount_threshold_cny", 500.0))

    # Business-state rule:
    # 1) PROCESSING (未发货) & <= threshold -> instant auto-refund!
    # 2) SHIPPED (已出库在途) or > threshold -> PENDING_APPROVAL (needs supervisor/logistics interception)
    auto_refunded = False
    with get_db_session() as db:
        tk_row = db.get(AfterSalesTicket, ticket["ticket_id"])
        ord_row = db.get(Order, oid)
        if order_status == "PROCESSING" and order_amount <= hitl_threshold:
            if tk_row:
                tk_row.status = "APPROVED"
                tk_row.requires_hitl = False
                tk_row.resolution_note = "发货前小额全额秒退，系统已自动审核通过并原路退款。"
            if ord_row:
                ord_row.status = "REFUNDED"
            ticket["status"] = "APPROVED"
            ticket["requires_hitl"] = False
            auto_refunded = True
        elif order_status == "SHIPPED" and tk_row:
            tk_row.status = "PENDING_APPROVAL"
            tk_row.requires_hitl = True
            tk_row.risk_level = "HIGH"
            tk_row.resolution_note = "设备已出库在途，待运营主管核实快递拦截/拒收情况后审批放款。"
            ticket["status"] = "PENDING_APPROVAL"
            ticket["requires_hitl"] = True

    # Sync updated ticket status to Feishu Bitable + Bot Alert (best-effort)
    try:
        sync_ticket_to_bitable(
            {
                **ticket,
                "amount_usd": order_amount,
                "reason": full_reason,
                "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
            },
            notify_bot=True,
        )
    except Exception:
        pass

    summary_reply = (
        f"已为您完成订单 **{oid}**（{product_name}）发货前全额秒退，工单号 `{ticket['ticket_id']}`，退款 **¥{order_amount:.0f}** 将在 1–3 个工作日内原路退回～"
        if auto_refunded
        else f"已为您正式提交订单 **{oid}**（{product_name}）的退租退款审批工单 **`{ticket['ticket_id']}`**（金额 ¥{order_amount:.0f}，原因：{req.reason}），已同步推送运营主管与飞书工单台账，审核/拦截进度会第一时间通知您。"
    )

    with get_db_session() as db:
        db.add(
            ConversationLog(
                session_id=req.session_id,
                customer_name=cust_name,
                user_message=f"[确认提交退款申请] 订单 {oid} · 原因：{req.reason}",
                assistant_reply=summary_reply,
                model_used="MCP工单执行引擎",
                skill_used="aftersales-refund",
                sentiment_label="退款受理",
                rag_confidence=1.0,
                latency_ms=int(tk_exec.get("latency_ms", 10)),
                cost_cny=0.0,
                check_steps_json=json.dumps(
                    [
                        f"客户主动确认提交退款申请（{oid}）",
                        f"MCP 工单已生成：{ticket['ticket_id']}（状态：{ticket['status']}）",
                    ],
                    ensure_ascii=False,
                ),
                tool_calls_json=json.dumps([tk_exec], ensure_ascii=False),
                cards_json=json.dumps([{"type": "ticket_card", "data": ticket}], ensure_ascii=False),
            )
        )

    return {
        "ok": True,
        "auto_refunded": auto_refunded,
        "ticket": ticket,
        "message": summary_reply,
    }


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
                    "image_url": prods[o.sku].image_url if o.sku in prods else "/images/gear-pocket3.jpg",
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


class CreateOrderRequest(BaseModel):
    customer_name: str = Field(..., min_length=1, max_length=64)
    customer_phone: str = Field(default="138****0000", max_length=32)
    sku: str = Field(..., min_length=2, max_length=32)
    days: int = Field(default=3, ge=1, le=90)
    warehouse: str = Field(default="深圳海岸城体验店", max_length=64)
    shipping_address: str = Field(default="深圳市南山区科技园", max_length=256)
    include_insurance: bool = False


@router.post("/admin/orders")
def create_admin_order(req: CreateOrderRequest):
    import uuid

    ensure_seeded()
    with get_db_session() as db:
        prod = db.get(Product, req.sku)
        if not prod:
            raise HTTPException(status_code=404, detail=f"器材 SKU {req.sku} 不存在")
        discount = 0.55 if req.days >= 15 else (0.72 if req.days >= 7 else (0.85 if req.days >= 3 else 1.0))
        base_rent = round(prod.tag_price_cny * req.days * discount, 2)
        ins_fee = 0.0 if req.days >= 15 else (min(199.0, max(19.0, round(base_rent * 0.15, 2))) if req.include_insurance else 0.0)
        total = round(base_rent + ins_fee, 2)
        oid = f"SY-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
        ins_note = " + 安心保" if (req.include_insurance or req.days >= 15) else ""
        order = Order(
            order_id=oid,
            customer_name=req.customer_name.strip(),
            customer_email=req.customer_phone.strip(),
            channel="门店/后台建单",
            sku=prod.sku,
            product_name=f"{prod.name}（租期 {req.days} 天{ins_note}）",
            quantity=1,
            amount_usd=total,
            status="PROCESSING",
            warehouse=req.warehouse,
            shipping_address=req.shipping_address.strip(),
        )
        db.add(order)
        db.flush()
        return {"ok": True, "order_id": oid, "amount_cny": total, "product_name": order.product_name}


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


# ---------- AI Customer Service Operations Console APIs ----------
class HumanReplyRequest(BaseModel):
    reply: str = Field(..., min_length=1, max_length=2000)
    operator_name: str = "人工客服坐席"


class KnowledgeGapResolveRequest(BaseModel):
    source_type: str = Field(..., pattern="^(log|feedback)$")
    source_id: int
    question: str = Field(..., min_length=2)
    answer: str = Field(..., min_length=2)


class PolicyUpdateRequest(BaseModel):
    hitl_refund_threshold_cny: float | None = Field(default=None, ge=0, le=100000)
    rag_confidence_threshold: float | None = Field(default=None, ge=0.05, le=0.95)
    daily_token_budget: int | None = Field(default=None, ge=10000, le=10000000)
    auto_escalate_negative: bool | None = None


@router.get("/admin/dashboard")
def get_admin_dashboard():
    """真实聚合 SQLite 对话日志、工单、知识库与反馈，驱动客服运营驾驶舱。"""
    ensure_seeded()
    from backend.app.core.policy import get_runtime_policy

    policy = get_runtime_policy()
    rag = get_rag_engine()
    rag.ensure_initialized()

    with get_db_session() as db:
        logs = (
            db.query(ConversationLog)
            .filter(~ConversationLog.session_id.like("eval-%"))
            .filter(~ConversationLog.session_id.like("test-%"))
            .order_by(ConversationLog.created_at.desc())
            .all()
        )
        tickets = db.query(AfterSalesTicket).order_by(AfterSalesTicket.created_at.desc()).all()
        feedbacks = db.query(ChatFeedback).all()
        docs_count = db.query(KnowledgeDoc).count()
        chunks_count = db.query(KnowledgeChunk).count()

        total_turns = len(logs)
        ai_turns = [r for r in logs if r.model_used != "人工客服坐席"]
        human_takeover_turns = total_turns - len(ai_turns)
        unique_sessions = len({r.session_id for r in logs})

        tool_turns = 0
        low_conf_turns = 0
        blocked_turns = 0
        skill_counts: dict[str, int] = {}
        sentiment_counts: dict[str, int] = {}
        recent_alerts: list[dict[str, Any]] = []

        for r in ai_turns:
            tcs = json.loads(r.tool_calls_json or "[]")
            if tcs:
                tool_turns += 1
            if r.blocked_injection:
                blocked_turns += 1
            is_low_conf = bool(r.refused_low_confidence) or (
                not tcs and float(r.rag_confidence or 0.0) < float(policy["rag_confidence_threshold"])
            )
            if is_low_conf and not r.blocked_injection:
                low_conf_turns += 1

            sk = r.skill_used or "general-qa"
            skill_counts[sk] = skill_counts.get(sk, 0) + 1
            sent = r.sentiment_label or "常规咨询"
            sentiment_counts[sent] = sentiment_counts.get(sent, 0) + 1

            if (r.blocked_injection or is_low_conf or "不满" in sent or "愤怒" in sent) and len(recent_alerts) < 8:
                alert_type = (
                    "injection"
                    if r.blocked_injection
                    else ("sentiment" if ("不满" in sent or "愤怒" in sent) else "knowledge_gap")
                )
                recent_alerts.append(
                    {
                        "id": r.id,
                        "session_id": r.session_id,
                        "customer_name": r.customer_name,
                        "user_message": r.user_message,
                        "alert_type": alert_type,
                        "rag_confidence": round(float(r.rag_confidence or 0.0) * 100, 1),
                        "created_at": r.created_at.strftime("%m-%d %H:%M"),
                    }
                )

        avg_latency_ms = (
            int(sum(r.latency_ms for r in ai_turns) / len(ai_turns)) if ai_turns else 0
        )
        avg_cost_cny = (
            round(sum(r.cost_cny for r in ai_turns) / len(ai_turns), 4) if ai_turns else 0.0
        )
        pending_hitl = sum(1 for t in tickets if t.status == "PENDING_APPROVAL")
        auto_resolved = max(0, len(ai_turns) - low_conf_turns - blocked_turns)
        auto_resolve_rate = round((auto_resolved / len(ai_turns)) * 100, 1) if ai_turns else 100.0
        tool_rate = round((tool_turns / len(ai_turns)) * 100, 1) if ai_turns else 0.0
        unhelpful_open = sum(1 for f in feedbacks if f.rating == "unhelpful" and not f.reflowed_to_kb)
        helpful_cnt = sum(1 for f in feedbacks if f.rating == "helpful")
        csat_rate = (
            round((helpful_cnt / len(feedbacks)) * 100, 1) if feedbacks else None
        )

        return {
            "kpis": {
                "total_sessions": unique_sessions,
                "total_turns": total_turns,
                "ai_turns": len(ai_turns),
                "human_takeover_turns": human_takeover_turns,
                "auto_resolve_rate": auto_resolve_rate,
                "tool_closure_rate": tool_rate,
                "avg_latency_ms": avg_latency_ms,
                "avg_cost_cny": avg_cost_cny,
                "human_cost_benchmark_cny": 8.5,
                "pending_hitl": pending_hitl,
                "knowledge_gaps_count": low_conf_turns + unhelpful_open,
                "blocked_injections": blocked_turns,
                "docs_count": docs_count,
                "chunks_count": chunks_count,
                "csat_rate": csat_rate,
                "feedback_total": len(feedbacks),
            },
            "skill_distribution": [
                {"skill": k, "count": v}
                for k, v in sorted(skill_counts.items(), key=lambda x: x[1], reverse=True)
            ],
            "sentiment_distribution": [
                {"label": k, "count": v}
                for k, v in sorted(sentiment_counts.items(), key=lambda x: x[1], reverse=True)
            ],
            "recent_alerts": recent_alerts,
            "policy": policy,
        }


@router.get("/admin/sessions")
def list_admin_sessions(limit: int = 40):
    """按 session_id 聚合真实多轮会话列表，用于会话质检与人工接管。"""
    ensure_seeded()
    with get_db_session() as db:
        rows = (
            db.query(ConversationLog)
            .filter(~ConversationLog.session_id.like("eval-%"))
            .filter(~ConversationLog.session_id.like("test-%"))
            .order_by(ConversationLog.created_at.desc())
            .limit(400)
            .all()
        )
        grouped: dict[str, dict[str, Any]] = {}
        for r in rows:
            tcs = json.loads(r.tool_calls_json or "[]")
            is_human = r.model_used == "人工客服坐席"
            if r.session_id not in grouped:
                grouped[r.session_id] = {
                    "session_id": r.session_id,
                    "customer_name": r.customer_name,
                    "last_message": r.user_message if not is_human else f"[人工回复] {r.assistant_reply}",
                    "last_time": r.created_at.strftime("%m-%d %H:%M"),
                    "turns": 0,
                    "tool_calls_count": 0,
                    "has_human_reply": False,
                    "has_alert": False,
                    "sentiment_label": r.sentiment_label,
                    "avg_latency_ms": 0,
                    "_latency_sum": 0,
                    "_ai_count": 0,
                }
            g = grouped[r.session_id]
            g["turns"] += 1
            g["tool_calls_count"] += len(tcs)
            if is_human:
                g["has_human_reply"] = True
            else:
                g["_latency_sum"] += int(r.latency_ms or 0)
                g["_ai_count"] += 1
            if r.blocked_injection or r.refused_low_confidence or "不满" in (r.sentiment_label or ""):
                g["has_alert"] = True

        sessions = []
        from backend.app.core.takeover import get_takeover_state

        for g in list(grouped.values())[:limit]:
            tk = get_takeover_state(g["session_id"], auto_expire=True)
            g["takeover_active"] = bool(tk.get("active"))
            g["takeover_remaining_seconds"] = int(tk.get("remaining_seconds") or 0)
            g["avg_latency_ms"] = int(g["_latency_sum"] / g["_ai_count"]) if g["_ai_count"] else 0
            g.pop("_latency_sum", None)
            g.pop("_ai_count", None)
            sessions.append(g)
        return {"sessions": sessions}


@router.post("/admin/sessions/{session_id}/reply")
def admin_human_takeover_reply(session_id: str, req: HumanReplyRequest):
    """人工客服坐席介入会话并直接回复客户，自动激活人工接管模式（AI 静音 3 分钟），客户前台立即可见。"""
    from backend.app.core.takeover import enter_human_takeover, touch_takeover_activity

    ensure_seeded()
    with get_db_session() as db:
        last = (
            db.query(ConversationLog)
            .filter(ConversationLog.session_id == session_id)
            .order_by(ConversationLog.created_at.desc())
            .first()
        )
        cust_name = last.customer_name if last else "在线访客"

    # Activate human takeover mode (pauses AI auto-replies) & reset 3-min countdown
    enter_human_takeover(
        session_id,
        started_by="agent",
        operator_name=req.operator_name,
        customer_name=cust_name,
        write_notice=True,
    )
    tk = touch_takeover_activity(session_id)

    with get_db_session() as db:
        log = ConversationLog(
            session_id=session_id,
            customer_name=cust_name,
            user_message="[人工坐席主动跟进]",
            assistant_reply=req.reply.strip(),
            model_used="人工客服坐席",
            skill_used="human_takeover",
            sentiment_label="人工接管",
            rag_confidence=1.0,
            latency_ms=0,
            cost_cny=0.0,
            check_steps_json=json.dumps([f"{req.operator_name} 已接管会话并发送人工回复（AI 自动回复已暂停）"], ensure_ascii=False),
            tool_calls_json="[]",
            cards_json="[]",
        )
        db.add(log)
        db.flush()
        return {"ok": True, "id": log.id, "session_id": session_id, "takeover": tk}


@router.get("/admin/knowledge-gaps")
def list_knowledge_gaps():
    """自动汇总客户点踩回复与低置信度未命中提问，支持一键补录 FAQ 形成知识自学习闭环。"""
    ensure_seeded()
    from backend.app.core.policy import get_runtime_policy

    threshold = float(get_runtime_policy()["rag_confidence_threshold"])
    gaps: list[dict[str, Any]] = []
    seen_queries: set[str] = set()

    with get_db_session() as db:
        # 1. Unhelpful feedback first
        fbs = (
            db.query(ChatFeedback)
            .filter(ChatFeedback.rating == "unhelpful", ChatFeedback.reflowed_to_kb == False)  # noqa: E712
            .order_by(ChatFeedback.created_at.desc())
            .limit(30)
            .all()
        )
        for f in fbs:
            q_key = f.user_query.strip()
            seen_queries.add(q_key)
            gaps.append(
                {
                    "source_type": "feedback",
                    "source_id": f.id,
                    "session_id": f.session_id,
                    "customer_name": "客户点踩反馈",
                    "question": q_key,
                    "current_reply": f.assistant_reply,
                    "reason": f.comment or "客户对自动回复点踩（不满意）",
                    "rag_confidence": 0.0,
                    "created_at": f.created_at.strftime("%m-%d %H:%M"),
                }
            )

        # 2. Low-confidence or refused turns without MCP tool closure
        logs = (
            db.query(ConversationLog)
            .filter(~ConversationLog.session_id.like("eval-%"))
            .filter(~ConversationLog.session_id.like("test-%"))
            .filter(ConversationLog.blocked_injection == False)  # noqa: E712
            .filter(ConversationLog.model_used != "人工客服坐席")
            .order_by(ConversationLog.created_at.desc())
            .limit(120)
            .all()
        )
        for r in logs:
            q_key = r.user_message.strip()
            if not q_key or q_key in seen_queries or q_key.startswith("[人工"):
                continue
            tcs = json.loads(r.tool_calls_json or "[]")
            is_gap = bool(r.refused_low_confidence) or (not tcs and float(r.rag_confidence or 0.0) < threshold)
            if not is_gap:
                continue
            seen_queries.add(q_key)
            gaps.append(
                {
                    "source_type": "log",
                    "source_id": r.id,
                    "session_id": r.session_id,
                    "customer_name": r.customer_name,
                    "question": q_key,
                    "current_reply": r.assistant_reply,
                    "reason": "触发知识库低置信度拒答" if r.refused_low_confidence else f"知识召回置信度偏低（{round(float(r.rag_confidence or 0)*100, 1)}%）",
                    "rag_confidence": round(float(r.rag_confidence or 0.0) * 100, 1),
                    "created_at": r.created_at.strftime("%m-%d %H:%M"),
                }
            )
            if len(gaps) >= 30:
                break

    return {"gaps": gaps, "threshold_pct": round(threshold * 100, 1)}


@router.post("/admin/knowledge-gaps/resolve")
def resolve_knowledge_gap(req: KnowledgeGapResolveRequest):
    """将未知问题或点踩问题补录为标准 FAQ，即时写入知识库并标记已闭环。"""
    ensure_seeded()
    rag = get_rag_engine()
    ingested = rag.reflow_faq_entry(
        question=req.question.strip(),
        answer=req.answer.strip(),
        source_ref=f"gap:{req.source_type}:{req.source_id}",
    )
    with get_db_session() as db:
        if req.source_type == "feedback":
            fb = db.get(ChatFeedback, req.source_id)
            if fb:
                fb.reflowed_to_kb = True
        else:
            log = db.get(ConversationLog, req.source_id)
            if log:
                log.refused_low_confidence = False
                log.rag_confidence = 1.0
    return {"ok": True, "ingested": ingested}


@router.get("/admin/policy")
def get_admin_policy():
    from backend.app.core.policy import get_runtime_policy

    ensure_seeded()
    return {"policy": get_runtime_policy()}


@router.put("/admin/policy")
def put_admin_policy(req: PolicyUpdateRequest):
    from backend.app.core.policy import update_runtime_policy

    ensure_seeded()
    updated = update_runtime_policy(req.model_dump(exclude_none=True))
    return {"ok": True, "policy": updated}


class ReindexRequest(BaseModel):
    max_chunk_chars: int = Field(default=420, ge=180, le=1200)


class EmbeddingConfigRequest(BaseModel):
    embedding_api_key: str = ""
    embedding_base_url: str = "https://api.siliconflow.cn/v1"
    embedding_model: str = "BAAI/bge-m3"


@router.get("/knowledge/stats")
def get_knowledge_stats():
    from backend.app.rag.embeddings import get_active_embedding_info

    rag = get_rag_engine()
    rag.ensure_initialized()
    emb = get_active_embedding_info()
    with get_db_session() as db:
        docs_count = db.query(KnowledgeDoc).count()
        chunks_count = db.query(KnowledgeChunk).count()
        feishu_docs = db.query(KnowledgeDoc).filter(KnowledgeDoc.source_type == "feishu_wiki").count()
    return {
        "docs_count": docs_count,
        "chunks_count": chunks_count,
        "feishu_docs_count": feishu_docs,
        "embedding": emb,
        "chunk_strategy": "Markdown 标题 + 表格完整保留父子切片 (BM25 + 向量 RRF 融合)",
    }


@router.post("/knowledge/reindex")
def reindex_knowledge_base(req: ReindexRequest):
    rag = get_rag_engine()
    rag.ensure_initialized()
    res = rag.reindex_all(max_chunk_chars=req.max_chunk_chars)
    return {"ok": True, **res}


@router.post("/settings/embedding")
def save_embedding_config(req: EmbeddingConfigRequest):
    from backend.app.rag.embeddings import embed_texts, get_active_embedding_info

    env_path = get_settings().project_root / ".env"
    lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    updates = {
        "EMBEDDING_API_KEY": req.embedding_api_key.strip(),
        "EMBEDDING_BASE_URL": req.embedding_base_url.strip(),
        "EMBEDDING_MODEL": req.embedding_model.strip(),
    }
    seen: set[str] = set()
    new_lines: list[str] = []
    for ln in lines:
        matched = False
        for k, v in updates.items():
            if ln.startswith(f"{k}="):
                new_lines.append(f'{k}="{v}"')
                seen.add(k)
                matched = True
                break
        if not matched:
            new_lines.append(ln)
    for k, v in updates.items():
        if k not in seen:
            new_lines.append(f'{k}="{v}"')
    env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    get_settings.cache_clear()

    # Probe embedding immediately and reindex all docs with the new embedding model
    _, active_provider = embed_texts(["深域租机相机租赁免押测试"])
    rag = get_rag_engine()
    reindex_res = rag.reindex_all()
    return {
        "ok": True,
        "active_provider": active_provider,
        "embedding": get_active_embedding_info(),
        "reindex": reindex_res,
    }


# ---------- Feishu Bitable Sync & Dynamic Remote MCP Registry ----------
class RemoteMcpRegisterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)
    url: str = Field(..., min_length=8, max_length=512)
    description: str = ""
    api_token: str = ""


class RemoteMcpProbeRequest(BaseModel):
    url: str = Field(..., min_length=8, max_length=512)
    api_token: str = ""


class RemoteMcpCallRequest(BaseModel):
    server_name: str
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class FeishuWebhookConfigRequest(BaseModel):
    webhook_url: str = ""
    send_test: bool = False


@router.post("/integrations/feishu-webhook")
def configure_feishu_webhook(req: FeishuWebhookConfigRequest):
    from backend.app.mcp_server.feishu_bitable import save_feishu_webhook_url, send_feishu_bot_alert

    status = save_feishu_webhook_url(req.webhook_url)
    test_res = None
    if req.send_test and req.webhook_url.strip():
        test_res = send_feishu_bot_alert(
            title="深域租机智能客服 · 飞书机器人提醒联调成功",
            lines=[
                "**触发场景**：新工单写入飞书多维表格 / 客户发起转人工服务",
                "**自动超时**：人工接管超过 3 分钟无消息自动切回 AI 顾问",
                "后续高风险审批单、企业团租线索及客户转人工请求将实时推送到本群。",
            ],
            color="green",
            button_text="打开飞书工单多维表格" if status.get("url") else "",
            button_url=status.get("url", ""),
        )
    return {"ok": True, "status": status, "test": test_res}


@router.get("/integrations/bitable/status")
def feishu_bitable_status():
    from backend.app.mcp_server.feishu_bitable import get_bitable_status

    return get_bitable_status()


@router.post("/integrations/bitable/sync")
def feishu_bitable_sync():
    from backend.app.mcp_server.feishu_bitable import sync_all_tickets_to_bitable

    ensure_seeded()
    return sync_all_tickets_to_bitable()


@router.get("/mcp/remote/servers")
def get_remote_mcp_servers():
    from backend.app.mcp_server.remote_client import list_remote_mcp_servers

    servers = [
        {k: v for k, v in s.items() if k != "api_token"}
        for s in list_remote_mcp_servers()
    ]
    return {"servers": servers}


@router.post("/mcp/remote/probe")
def probe_remote_mcp_endpoint(req: RemoteMcpProbeRequest):
    from backend.app.mcp_server.remote_client import probe_remote_mcp

    return probe_remote_mcp(req.url, api_token=req.api_token)


@router.post("/mcp/remote/servers")
def add_remote_mcp_server(req: RemoteMcpRegisterRequest):
    from backend.app.mcp_server.remote_client import register_remote_mcp_server

    return register_remote_mcp_server(
        name=req.name,
        url=req.url,
        description=req.description,
        api_token=req.api_token,
    )


@router.delete("/mcp/remote/servers/{server_name}")
def remove_remote_mcp_server(server_name: str):
    from backend.app.mcp_server.remote_client import delete_remote_mcp_server

    ok = delete_remote_mcp_server(server_name)
    if not ok:
        raise HTTPException(status_code=404, detail="未找到该外部 MCP 服务")
    return {"ok": True, "deleted": server_name}


@router.post("/mcp/remote/call")
def invoke_remote_mcp_tool(req: RemoteMcpCallRequest):
    from backend.app.mcp_server.remote_client import call_remote_mcp_tool

    return call_remote_mcp_tool(req.server_name, req.tool_name, req.arguments)
