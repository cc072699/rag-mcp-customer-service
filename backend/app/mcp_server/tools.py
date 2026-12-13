from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import or_

from backend.app.core.config import get_settings
from backend.app.db.models import AfterSalesTicket, Inventory, Order, Shipment
from backend.app.db.seed import ensure_seeded
from backend.app.db.session import get_db_session
from backend.app.mcp_server.amap_client import query_amap_delivery_and_weather


_TICKET_STATUS_CN = {
    "PENDING_APPROVAL": "待主管审批",
    "OPEN": "处理中",
    "APPROVED": "已批准执行",
    "RESOLVED": "已完结",
    "REJECTED": "已驳回",
}


def _mask_address(addr: str) -> str:
    """Keep city/district/road prefix while masking exact building/room numbers for customer PII protection."""
    s = (addr or "").strip()
    if len(s) <= 8:
        return s
    return s[:9] + "****"


def query_order_tool(
    order_id: str = "",
    customer_name: str = "",
    phone_last4: str = "",
) -> dict[str, Any]:
    """查询订单详情：支持完整订单号（SY-...）直接查，或「下单人姓名 + 手机尾号后 4 位」双重核验查询。"""
    ensure_seeded()
    clean_id = (order_id or "").strip()
    clean_name = (customer_name or "").strip()
    clean_last4 = (phone_last4 or "").strip()

    # Strict dual-verification guard: never allow bare name or bare phone-last-4 lookup!
    if not clean_id:
        if clean_name and not (len(clean_last4) == 4 and clean_last4.isdigit()):
            return {
                "found": False,
                "verification_required": True,
                "missing_field": "phone_last4",
                "error": "为保护您的隐私，仅凭姓名无法查询订单，请补充下单手机号后 4 位（或提供完整订单号 SY-...）。",
            }
        if clean_last4 and not clean_name:
            return {
                "found": False,
                "verification_required": True,
                "missing_field": "customer_name",
                "error": "为保护您的隐私，仅凭手机尾号无法查询订单，请补充下单人姓名（或提供完整订单号 SY-...）。",
            }
        if not clean_name and not clean_last4:
            return {
                "found": False,
                "verification_required": True,
                "error": "请提供完整订单号（如 SY-20261211-2190），或提供「下单人姓名 + 手机尾号后 4 位」核验查询。",
            }

    with get_db_session() as db:
        order = None
        if clean_id:
            order = db.get(Order, clean_id.upper())
            if order is None and clean_id.isdigit() and len(clean_id) == 4:
                # Internal/MCP exact 4-digit order suffix fallback
                order = (
                    db.query(Order)
                    .filter(Order.order_id.ilike(f"%-{clean_id}"))
                    .order_by(Order.created_at.desc())
                    .first()
                )
        elif clean_name and len(clean_last4) == 4 and clean_last4.isdigit():
            # Dual-factor match: BOTH customer_name AND phone ending with phone_last4 must match the same order!
            order = (
                db.query(Order)
                .filter(
                    Order.customer_name == clean_name,
                    Order.customer_email.ilike(f"%{clean_last4}"),
                )
                .order_by(Order.created_at.desc())
                .first()
            )
            if order is None:
                return {
                    "found": False,
                    "verification_failed": True,
                    "error": "未找到姓名与手机尾号同时匹配的订单，请核对姓名和手机号后 4 位是否正确，或直接提供完整订单号（SY-...）。",
                }

        if order is None:
            return {"found": False, "order_id": clean_id, "error": f"未找到与「{clean_id}」匹配的订单，请核对完整订单号。"}

        shipment = db.query(Shipment).filter(Shipment.order_id == order.order_id).first()
        tickets = (
            db.query(AfterSalesTicket)
            .filter(AfterSalesTicket.order_id == order.order_id)
            .order_by(AfterSalesTicket.created_at.desc())
            .all()
        )
        return {
            "found": True,
            "order": {
                "order_id": order.order_id,
                "customer_name": order.customer_name,
                "customer_email": order.customer_email,
                "channel": order.channel,
                "sku": order.sku,
                "product_name": order.product_name,
                "quantity": order.quantity,
                "amount_cny": order.amount_usd,
                "amount_usd": order.amount_usd,
                "status": order.status,
                "warehouse": order.warehouse,
                "shipping_address": _mask_address(order.shipping_address),
                "created_at": order.created_at.strftime("%Y-%m-%d %H:%M"),
                "delivered_at": order.delivered_at.strftime("%Y-%m-%d %H:%M") if order.delivered_at else None,
            },
            "tracking_no": shipment.tracking_no if shipment else None,
            "shipment_status": shipment.status if shipment else None,
            "existing_tickets": [
                {
                    "ticket_id": t.ticket_id,
                    "order_id": t.order_id,
                    "ticket_type": t.ticket_type,
                    "status": t.status,
                    "status_cn": _TICKET_STATUS_CN.get(t.status, t.status),
                    "requires_hitl": t.requires_hitl,
                    "amount_cny": t.amount_usd,
                    "reason": t.reason,
                    "resolution_note": t.resolution_note,
                    "updated_at": t.updated_at.strftime("%Y-%m-%d %H:%M") if t.updated_at else "",
                }
                for t in tickets
            ],
        }


def query_ticket_tool(ticket_or_order_id: str) -> dict[str, Any]:
    """查询售后/退租/团租工单的实时审批状态与主管处理意见（支持工单号 TK-... 或订单号 SY-...）。"""
    ensure_seeded()
    key = ticket_or_order_id.strip().upper()
    if not key:
        return {"found": False, "error": "请提供工单号（如 TK-...）或订单号（如 SY-...）。"}

    with get_db_session() as db:
        tk = db.get(AfterSalesTicket, key)
        if tk is None:
            tk = (
                db.query(AfterSalesTicket)
                .filter(
                    or_(
                        AfterSalesTicket.ticket_id.ilike(f"%{key}%"),
                        AfterSalesTicket.order_id.ilike(f"%{key}%"),
                    )
                )
                .order_by(AfterSalesTicket.updated_at.desc(), AfterSalesTicket.created_at.desc())
                .first()
            )
        if tk is None:
            return {"found": False, "query": key, "error": f"未查到与「{key}」关联的售后工单。"}

        return {
            "found": True,
            "ticket": {
                "ticket_id": tk.ticket_id,
                "order_id": tk.order_id,
                "ticket_type": tk.ticket_type,
                "status": tk.status,
                "status_cn": _TICKET_STATUS_CN.get(tk.status, tk.status),
                "requires_hitl": tk.requires_hitl,
                "amount_cny": tk.amount_usd,
                "amount_usd": tk.amount_usd,
                "reason": tk.reason,
                "resolution_note": tk.resolution_note,
                "created_at": tk.created_at.strftime("%Y-%m-%d %H:%M"),
                "updated_at": tk.updated_at.strftime("%Y-%m-%d %H:%M") if tk.updated_at else "",
            },
        }


def query_shipment_tool(order_id_or_tracking: str) -> dict[str, Any]:
    """查询同城闪送/顺丰快递实时轨迹、延误时长及补偿资格。"""
    ensure_seeded()
    key = order_id_or_tracking.strip()
    if not key:
        return {"found": False, "error": "请提供订单号或快递单号。"}

    with get_db_session() as db:
        shipment = (
            db.query(Shipment)
            .filter(
                or_(
                    Shipment.order_id.ilike(f"%{key}%"),
                    Shipment.tracking_no.ilike(f"%{key}%"),
                )
            )
            .first()
        )
        if shipment is None:
            return {"found": False, "query": key, "error": f"未查到 {key} 对应的配送轨迹记录。"}

        events = json.loads(shipment.events_json or "[]")
        compensation_eligible = shipment.status == "CUSTOMS_DELAY" and shipment.delay_hours >= 30
        return {
            "found": True,
            "shipment": {
                "tracking_no": shipment.tracking_no,
                "order_id": shipment.order_id,
                "carrier": shipment.carrier,
                "status": shipment.status,
                "current_location": shipment.current_location,
                "delay_minutes": shipment.delay_hours,
                "delay_hours": shipment.delay_hours,
                "estimated_delivery": shipment.estimated_delivery,
                "compensation_eligible": compensation_eligible,
                "recommended_compensation": "¥20 无门槛关怀券 + 专人加急催派" if compensation_eligible else None,
                "events": events,
            },
        }


def query_inventory_tool(sku_or_keyword: str, warehouse: str = "") -> dict[str, Any]:
    """查询全国直营门店（深圳海岸城/万象天地/广州天环/杭州湖滨）实时库存与补货计划。"""
    ensure_seeded()
    kw = sku_or_keyword.strip()
    wh = warehouse.strip()

    with get_db_session() as db:
        q = db.query(Inventory)
        if kw:
            q = q.filter(
                or_(
                    Inventory.sku.ilike(f"%{kw}%"),
                    Inventory.product_name.ilike(f"%{kw}%"),
                )
            )
        if wh:
            q = q.filter(Inventory.warehouse.ilike(f"%{wh}%"))

        rows = q.order_by(Inventory.sku, Inventory.warehouse).all()
        if not rows:
            return {"found": False, "query": kw, "items": [], "error": f"未找到与 '{kw}' 匹配的门店库存记录。"}

        items = []
        for r in rows:
            if r.available_qty == 0:
                stock_status = "OUT_OF_STOCK"
            elif r.available_qty < r.safety_stock:
                stock_status = "LOW_STOCK"
            else:
                stock_status = "IN_STOCK"
            items.append(
                {
                    "sku": r.sku,
                    "product_name": r.product_name,
                    "warehouse": r.warehouse,
                    "available_qty": r.available_qty,
                    "safety_stock": r.safety_stock,
                    "stock_status": stock_status,
                    "restock_eta": r.restock_eta,
                    "unit_price_cny": r.unit_price_usd,
                }
            )
        return {"found": True, "query": kw or "ALL", "count": len(items), "items": items}


def query_amap_delivery_tool(
    address: str,
    city: str = "",
    lat: float | None = None,
    lng: float | None = None,
) -> dict[str, Any]:
    """调用高德地图官方 MCP 定位客户地址（或浏览器 GPS 坐标）、计算最近门店距离与闪送时长，并查询实时天气。"""
    return query_amap_delivery_and_weather(address=address, city=city, lat=lat, lng=lng)


def create_aftersales_ticket_tool(
    order_id: str,
    ticket_type: str,
    reason: str,
    amount_usd: float | None = None,
    priority: str = "MEDIUM",
) -> dict[str, Any]:
    """创建售后/团购工单；超 ¥300 退款、改址、客诉升级或企业团购大单自动标记为 PENDING_APPROVAL（店长/主管人工确认）。"""
    ensure_seeded()
    from backend.app.core.policy import get_runtime_policy

    policy = get_runtime_policy()
    refund_threshold = float(policy["hitl_refund_threshold_cny"])
    clean_order_id = order_id.strip().upper()
    valid_types = {"refund", "replacement", "logistics_exception", "address_change", "escalation", "sales_lead"}
    ttype = ticket_type.strip().lower()
    if ttype not in valid_types:
        ttype = "escalation"

    with get_db_session() as db:
        order = None
        if ttype not in ("sales_lead", "escalation"):
            order = db.get(Order, clean_order_id)
            if order is None:
                order = db.query(Order).filter(Order.order_id.ilike(f"%{clean_order_id}%")).first()
            if order is None:
                return {"created": False, "error": f"订单 {clean_order_id} 不存在，无法创建售后工单。"}

        effective_amount = (
            float(amount_usd)
            if amount_usd is not None
            else (float(order.amount_usd) if order else 0.0)
        )

        requires_hitl = False
        hitl_reason = ""
        if ttype == "sales_lead":
            requires_hitl = True
            hitl_reason = f"高意向企业团购大单（预估 ¥{effective_amount:,.0f}），自动转交大客户经理发送正式报价与样衣"
        elif ttype == "refund" and effective_amount > refund_threshold:
            requires_hitl = True
            hitl_reason = f"退款金额 ¥{effective_amount:.0f} 超过自动审批红线（¥{refund_threshold:.0f}），需店长人工确认"
        elif ttype == "address_change":
            requires_hitl = True
            hitl_reason = "快递/骑手已揽收发货后修改收货地址，需主管人工确认拦截"
        elif ttype == "escalation":
            requires_hitl = True
            hitl_reason = "检测到高危负面情绪客诉，自动升级店长优先介入处理"

        ticket_id = f"TK-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
        status = "PENDING_APPROVAL" if requires_hitl else "OPEN"
        risk_level = "HIGH" if requires_hitl else "LOW"
        eff_priority = "HIGH" if requires_hitl else priority.upper()
        ref_order_id = order.order_id if order else (clean_order_id or "LEAD-GROUP")

        ticket = AfterSalesTicket(
            ticket_id=ticket_id,
            order_id=ref_order_id,
            ticket_type=ttype,
            priority=eff_priority,
            status=status,
            risk_level=risk_level,
            requires_hitl=requires_hitl,
            amount_usd=effective_amount,
            reason=reason.strip(),
        )
        db.add(ticket)
        db.flush()

        return {
            "created": True,
            "ticket": {
                "ticket_id": ticket.ticket_id,
                "order_id": ticket.order_id,
                "ticket_type": ticket.ticket_type,
                "priority": ticket.priority,
                "status": ticket.status,
                "risk_level": ticket.risk_level,
                "requires_hitl": ticket.requires_hitl,
                "hitl_reason": hitl_reason,
                "amount_usd": ticket.amount_usd,
                "amount_cny": ticket.amount_usd,
                "reason": ticket.reason,
            },
        }


def search_knowledge_base_tool(query: str, top_k: int = 4) -> dict[str, Any]:
    """通过自研 Hybrid RAG（BM25 + 向量 + RRF）检索轻棉语尺码洗护、闪送规则、退换与团购政策。"""
    from backend.app.rag.engine import get_rag_engine

    engine = get_rag_engine()
    res = engine.search(query=query, top_k=top_k)
    return res.to_dict()
