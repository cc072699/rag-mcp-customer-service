from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from typing import Any

from backend.app.agent.guardrails import run_input_guardrails
from backend.app.agent.skills_loader import get_skills_registry
from backend.app.core.llm_router import get_model_router
from backend.app.db.models import ConversationLog
from backend.app.db.session import get_db_session, init_db
from backend.app.mcp_server.registry import execute_mcp_tool
from backend.app.rag.feishu_sync import send_feishu_hitl_webhook


_ORDER_ID_RE = re.compile(r"(QM-\d{8}-\d{4})", re.IGNORECASE)
_SHORT_ORDER_RE = re.compile(r"(?:订单|单号|order)[^\d]{0,4}(\d{4})\b", re.IGNORECASE)
_PHONE_LAST4_RE = re.compile(r"1[3-9]\d[\d\*]{4}(\d{4})|(?:尾号|后四位|后4位|手机)[^\d]{0,4}(\d{4})")
_SKU_RE = re.compile(r"(QMY-[A-Z0-9]{3,12})", re.IGNORECASE)
_BULK_QTY_RE = re.compile(r"(\d{2,4})\s*(?:件|套|条|个)", re.IGNORECASE)
_GPS_RE = re.compile(r"\[GPS:(-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)\]", re.IGNORECASE)

_KNOWN_CUSTOMER_NAMES = [
    "陈思琪", "林雨晴", "周明轩", "苏婉宁", "张志远", "赵梦瑶",
    "王悦然", "李嘉豪", "许知夏", "沈清欢", "顾明诚", "唐小渔",
]

_SKU_UNIT_PRICE = {
    "QMY-COAT01": ("双面羊绒中长款大衣（驼色）", 899.0),
    "QMY-HOOD02": ("新疆长绒棉加绒连帽卫衣（奶白色）", 269.0),
    "QMY-SHIRT03": ("重磅真丝垂感衬衫（香槟色）", 399.0),
    "QMY-JEANS04": ("高腰直筒微弹牛仔裤（复古蓝）", 229.0),
}

_SKU_KEYWORD_MAP = {
    "羊绒": "QMY-COAT01",
    "大衣": "QMY-COAT01",
    "外套": "QMY-COAT01",
    "coat": "QMY-COAT01",
    "卫衣": "QMY-HOOD02",
    "加绒": "QMY-HOOD02",
    "连帽": "QMY-HOOD02",
    "hood": "QMY-HOOD02",
    "真丝": "QMY-SHIRT03",
    "衬衫": "QMY-SHIRT03",
    "shirt": "QMY-SHIRT03",
    "牛仔裤": "QMY-JEANS04",
    "裤子": "QMY-JEANS04",
    "jeans": "QMY-JEANS04",
}

_STORE_MAP = {
    "海岸城": "深圳海岸城旗舰店",
    "万象天地": "深圳万象天地店",
    "天环": "广州天环广场店",
    "湖滨": "杭州湖滨银泰店",
    "银泰": "杭州湖滨银泰店",
    "深圳": "深圳",
    "广州": "广州",
    "杭州": "杭州",
}

_LOCATION_HINTS = [
    "深圳", "南山", "科技园", "高新中", "高新园", "深大", "科苑", "福田", "车公庙", "购物公园", "市民中心",
    "后海", "前海", "罗湖", "宝安", "海岸城", "万象天地",
    "广州", "天河", "体育西", "珠江新城", "杭州", "西湖", "龙翔桥", "湖滨", "滨江",
    "同城", "闪送", "附近门店", "自提", "天气", "冷不冷", "下雨", "地铁站",
]

_SPECIFIC_PLACE_HINTS = [
    "深圳", "南山", "科技园", "高新中", "高新园", "深大", "科苑", "福田", "车公庙", "购物公园", "市民中心",
    "后海", "前海", "罗湖", "宝安", "海岸城", "万象天地",
    "广州", "天河", "体育西", "珠江新城", "杭州", "西湖", "龙翔桥", "湖滨", "滨江",
    "地铁站", "大厦", "广场", "园区", "街道", "路", "小区",
]

_EXPLICIT_OOS_HINTS = [
    "双色球", "彩票", "中奖号码", "菜谱", "红烧肉", "股价", "股票", "英伟达", "特斯拉",
    "秦始皇", "六国", "红黑树", "平衡旋转", "java", "世界杯", "足球决赛",
]


@dataclass
class AgentTurnResult:
    session_id: str
    reply: str
    sentiment: str
    sentiment_label: str
    citations: list[dict[str, Any]] = field(default_factory=list)
    ui_cards: list[dict[str, Any]] = field(default_factory=list)
    trace: dict[str, Any] = field(default_factory=dict)
    blocked_injection: bool = False
    refused_low_confidence: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "reply": self.reply,
            "sentiment": self.sentiment,
            "sentiment_label": self.sentiment_label,
            "citations": self.citations,
            "ui_cards": self.ui_cards,
            "trace": self.trace,
            "blocked_injection": self.blocked_injection,
            "refused_low_confidence": self.refused_low_confidence,
        }


def _extract_order_id(text: str) -> str | None:
    m = _ORDER_ID_RE.search(text)
    if m:
        return m.group(1).upper()
    m2 = _SHORT_ORDER_RE.search(text)
    if m2:
        return m2.group(1)
    # Support lookup by real customer name or phone last 4 digits!
    for cname in _KNOWN_CUSTOMER_NAMES:
        if cname in text:
            return cname
    m3 = _PHONE_LAST4_RE.search(text)
    if m3:
        return m3.group(1) or m3.group(2)
    return None


def _extract_sku(text: str) -> str | None:
    m = _SKU_RE.search(text)
    if m:
        return m.group(1).upper()
    low = text.lower()
    for kw, sku in _SKU_KEYWORD_MAP.items():
        if kw in low:
            return sku
    return None


def _extract_store_filter(text: str) -> str:
    for kw, st in _STORE_MAP.items():
        if kw in text:
            return st
    return ""


def _extract_address_and_city(text: str) -> tuple[str, str]:
    city = ""
    if any(k in text for k in ["深圳", "南山", "福田", "科技园", "高新中", "高新园", "深大", "科苑", "后海", "前海", "车公庙", "宝安", "罗湖"]):
        city = "深圳市"
    elif any(k in text for k in ["广州", "天河", "体育西", "珠江新城"]):
        city = "广州市"
    elif any(k in text for k in ["杭州", "西湖", "湖滨", "龙翔桥", "滨江"]):
        city = "杭州市"

    for landmark in [
        "高新中地铁站", "高新中", "高新园地铁站", "高新园", "深大地铁站", "深大", "科苑地铁站", "科苑",
        "深圳南山科技园", "南山科技园", "车公庙", "购物公园", "市民中心", "深圳福田", "深圳后海", "深圳前海",
        "广州珠江新城", "体育西", "广州天河", "龙翔桥", "杭州西湖", "深圳", "广州", "杭州",
    ]:
        if landmark in text:
            return landmark, city
    return text.strip(), city


def _save_conversation_log(
    session_id: str,
    customer_name: str,
    user_query: str,
    result: AgentTurnResult,
) -> None:
    try:
        init_db()
        tr = result.trace or {}
        clean_user_msg = _GPS_RE.sub("", user_query).strip() or "已授权当前位置"
        with get_db_session() as db:
            db.add(
                ConversationLog(
                    session_id=session_id,
                    customer_name=customer_name or "在线客户",
                    user_message=clean_user_msg,
                    assistant_reply=result.reply,
                    model_used=str(tr.get("model_used", "")),
                    skill_used=(tr.get("active_skill") or {}).get("name", "") if isinstance(tr.get("active_skill"), dict) else "",
                    sentiment_label=result.sentiment_label,
                    blocked_injection=result.blocked_injection,
                    refused_low_confidence=result.refused_low_confidence,
                    rag_confidence=float(tr.get("rag_max_confidence", 0.0)),
                    latency_ms=int(tr.get("latency_ms", 0)),
                    cost_cny=float(tr.get("cost_cny", 0.0)),
                    check_steps_json=json.dumps(tr.get("check_steps", []), ensure_ascii=False),
                    tool_calls_json=json.dumps(tr.get("tool_calls", []), ensure_ascii=False),
                    cards_json=json.dumps(result.ui_cards, ensure_ascii=False),
                )
            )
    except Exception:
        pass


def run_agent_turn(
    user_query: str,
    session_id: str = "default-session",
    history: list[dict[str, str]] | None = None,
    customer_name: str = "在线客户",
) -> AgentTurnResult:
    t0 = time.perf_counter()
    router = get_model_router()
    skills_reg = get_skills_registry()

    tool_calls_log: list[dict[str, Any]] = []
    ui_cards: list[dict[str, Any]] = []
    citations: list[dict[str, Any]] = []
    check_steps: list[str] = []

    # 1. Input Guardrails (Prompt Injection + Sentiment)
    guard = run_input_guardrails(user_query)
    if guard.blocked:
        latency_ms = int((time.perf_counter() - t0) * 1000)
        reply = (
            "抱歉，这条消息触发了系统安全风控护栏（检测到越权操作或系统指令探测尝试），我无法执行。\n\n"
            "您可以直接让我帮您查订单配送、测算高德同城闪送时长、查询门店尺码库存或办理 7 天无理由退换货。"
        )
        router.record_usage(session_id, "guardrail-shield", "local_mock", "security-guard", 0, 0, 0.0, latency_ms)
        res = AgentTurnResult(
            session_id=session_id,
            reply=reply,
            sentiment=guard.sentiment,
            sentiment_label=guard.sentiment_label,
            blocked_injection=True,
            trace={
                "model_used": "guardrail-shield",
                "tier": "guardrail",
                "active_skill": None,
                "saved_prompt_tokens": 0,
                "check_steps": ["安全护栏已拦截越权/注入指令"],
                "tool_calls": [],
                "rag_confident": False,
                "rag_max_confidence": 0.0,
                "latency_ms": latency_ms,
                "cost_cny": 0.0,
                "guardrail_event": guard.block_reason,
            },
        )
        _save_conversation_log(session_id, customer_name, user_query, res)
        return res

    # 2. Progressive Skill Activation
    active_skill, saved_tokens = skills_reg.match_skill(user_query)
    q_low = user_query.lower()

    # 3. Entity Extraction & MCP Tool Planning
    order_id = _extract_order_id(user_query)
    if not order_id and history:
        for msg in reversed(history[-6:]):
            found = _extract_order_id(msg.get("content", ""))
            if found:
                order_id = found
                break

    sku = _extract_sku(user_query)
    store_filter = _extract_store_filter(user_query)

    wants_refund = any(k in q_low for k in ["退款", "退货", "退钱", "refund", "return"])
    wants_address_change = any(k in q_low for k in ["改地址", "修改地址", "修改收货地址", "改收货地址", "换地址", "改址"])
    wants_replacement = any(k in q_low for k in ["换货", "换尺码", "换码", "补发"])
    wants_logistics = any(k in q_low for k in ["物流", "快递", "还没到", "到哪", "骑手", "超时", "派送", "顺丰"])
    wants_inventory = any(k in q_low for k in ["库存", "有货", "缺货", "现货", "有没有货", "还有货"])
    wants_group_buy = any(k in q_low for k in ["团购", "批发", "定制", "年会", "工服", "采购", "报价", "专票", "刺绣", "logo"])
    qty_match = _BULK_QTY_RE.search(user_query)
    bulk_qty = int(qty_match.group(1)) if qty_match else (50 if wants_group_buy else 0)

    # Context-aware location detection (supports browser GPS auth + multi-turn follow-up!)
    gps_match = _GPS_RE.search(user_query)
    prev_assistant_msg = ""
    if history:
        for m in reversed(history[-4:]):
            if m.get("role") == "assistant":
                prev_assistant_msg = m.get("content", "")
                break
    prev_asked_location = any(k in prev_assistant_msg for k in ["当前所在的位置", "告诉我您", "定位", "具体地址", "城市区域", "发给我您的位置"])
    has_specific_place = any(k in user_query for k in _SPECIFIC_PLACE_HINTS)
    asks_my_distance = any(k in user_query for k in ["离我", "当前位置", "我这", "多远", "最近的门店", "附近有门店", "附近门店"])

    wants_location_permission = asks_my_distance and not has_specific_place and not gps_match and not order_id
    wants_amap = (
        not wants_location_permission
        and (
            bool(gps_match)
            or (prev_asked_location and len(user_query.strip()) <= 30 and not wants_refund)
            or (
                any(k in user_query for k in _LOCATION_HINTS)
                and not wants_refund
                and not wants_address_change
                and not any(k in user_query for k in ["适合多少度", "几度穿"])
            )
        )
    )

    order_data: dict[str, Any] | None = None
    shipment_data: dict[str, Any] | None = None
    inventory_data: dict[str, Any] | None = None
    amap_data: dict[str, Any] | None = None
    ticket_data: dict[str, Any] | None = None
    handoff_data: dict[str, Any] | None = None

    # 3a-0. Ask browser location permission proactively when user asks "how far is your store from me?"
    if wants_location_permission:
        check_steps.append("识别到位置测距需求，已弹出「授权定位 / 输入地址」交互卡片")
        ui_cards.append(
            {
                "type": "location_request_card",
                "data": {
                    "title": "授权获取您的当前位置",
                    "desc": "授权后我将通过高德地图为您实时测算最近轻棉语门店的距离、骑行时长与 1 小时闪送资格。",
                },
            }
        )

    # 3a. Amap Official MCP: Location (GPS or address) + Nearest Store Distance + Flash Delivery ETA + Live Weather
    if wants_amap and not order_id:
        if gps_match:
            g_lat, g_lng = float(gps_match.group(1)), float(gps_match.group(2))
            amap_exec = execute_mcp_tool(
                "query_amap_delivery",
                {"address": "当前授权定位", "city": "", "lat": g_lat, "lng": g_lng},
            )
        else:
            addr, city = _extract_address_and_city(user_query)
            amap_exec = execute_mcp_tool("query_amap_delivery", {"address": addr, "city": city})
        tool_calls_log.append(amap_exec)
        if amap_exec["ok"]:
            amap_data = amap_exec["result"]
            check_steps.append(
                f"高德地图 MCP 测距完成：距「{amap_data['nearest_store']['name']}」{amap_data['distance_km']} km（骑行约 {amap_data['ride_minutes']} 分钟）"
            )
            check_steps.append(
                f"实时天气获取完成：{amap_data['city']} {amap_data['weather']['weather']}（{amap_data['weather']['temp']}）"
            )
            ui_cards.append({"type": "amap_delivery_card", "data": amap_data})

    # 3b. Order & Shipment MCP
    if order_id:
        ord_exec = execute_mcp_tool("query_order", {"order_id": order_id})
        tool_calls_log.append(ord_exec)
        if ord_exec["ok"] and ord_exec["result"].get("found"):
            order_data = ord_exec["result"]["order"]
            check_steps.append(f"订单与支付记录核验完成（{order_data['order_id']}）")
            ui_cards.append({"type": "order_card", "data": ord_exec["result"]})
            if not sku:
                sku = order_data.get("sku")

            if wants_logistics or order_data.get("status") == "SHIPPED" or wants_address_change:
                ship_exec = execute_mcp_tool("query_shipment", {"order_id_or_tracking": order_data["order_id"]})
                tool_calls_log.append(ship_exec)
                if ship_exec["ok"] and ship_exec["result"].get("found"):
                    shipment_data = ship_exec["result"]["shipment"]
                    check_steps.append(f"配送轨迹拉取完成（{shipment_data['carrier']}）")
                    ui_cards.append({"type": "shipment_card", "data": shipment_data})

    # 3c. Multi-Store Inventory MCP (ONLY when a specific product/SKU or store stock is requested — never dump all 20 rows!)
    if (wants_inventory and (sku or store_filter)) or wants_group_buy or (wants_amap and sku):
        inv_exec = execute_mcp_tool("query_inventory", {"sku_or_keyword": sku or "", "warehouse": store_filter})
        tool_calls_log.append(inv_exec)
        if inv_exec["ok"] and inv_exec["result"].get("found"):
            inventory_data = inv_exec["result"]
            check_steps.append(f"直营门店实时库存核验完成（{inventory_data['count']} 家门店）")
            ui_cards.append({"type": "inventory_card", "data": inventory_data})

    # 3d. Enterprise Group-Buy High-Intent Handoff Card (OKKI 4/4 style)
    if wants_group_buy and not order_data:
        lead_sku = sku or "QMY-HOOD02"
        prod_name, unit_price = _SKU_UNIT_PRICE.get(lead_sku, ("新疆长绒棉加绒连帽卫衣", 269.0))
        eff_qty = max(20, bulk_qty)
        discount = 0.75 if eff_qty >= 100 else (0.82 if eff_qty >= 50 else 0.88)
        discount_label = "75 折（百件大单档）" if eff_qty >= 100 else ("82 折（50件团购档）" if eff_qty >= 50 else "88 折（20件起订档）")
        est_amount = round(eff_qty * unit_price * discount, 2)

        tk_exec = execute_mcp_tool(
            "create_aftersales_ticket",
            {
                "order_id": f"LEAD-{lead_sku}",
                "ticket_type": "sales_lead",
                "reason": f"企业团购高意向询盘：{prod_name} × {eff_qty} 件，预估金额 ¥{est_amount:,.0f}（{discount_label}）",
                "amount_usd": est_amount,
                "priority": "HIGH",
            },
        )
        tool_calls_log.append(tk_exec)
        if tk_exec["ok"] and tk_exec["result"].get("created"):
            ticket_data = tk_exec["result"]["ticket"]
            check_steps.append("企业团购阶梯价与刺绣定制政策匹配完成")
            check_steps.append("4/4 高意向团购交付单已生成，自动推送大客户经理")
            handoff_data = {
                "ticket_id": ticket_data["ticket_id"],
                "status": ticket_data["status"],
                "mode": "sales_lead",
                "title": "高意向团购交付卡片",
                "badge": "4/4 项已确认",
                "stamp": "交付高意向客户",
                "channel": "企业团购询盘 · 自动转人工",
                "owner": "大客户经理 · 周婷",
                "amount_cny": est_amount,
                "fields": [
                    {"label": "意向款式", "value": prod_name},
                    {"label": "团购数量", "value": f"{eff_qty} 件（{discount_label}）"},
                    {"label": "增值权益", "value": "免费企业 Logo 刺绣 + 13% 增值税专票"},
                    {"label": "预估总额", "value": f"¥{est_amount:,.0f}（现货 24h 发 / 定制 5-7 天）"},
                ],
                "summary": f"企业客户咨询 {eff_qty} 件 {prod_name} 团购及 Logo 定制，已达到高意向大单转人工标准。",
                "recommendation": f"优先发送正式团购报价单（按 {discount_label} 核算 ¥{est_amount:,.0f}，含免费企业 Logo 刺绣与专票），并安排顺丰免费寄送 3 件样衣试穿。",
                "cta_label": "接管并发送报价",
            }
            ui_cards.append({"type": "handoff_card", "data": handoff_data})
            send_feishu_hitl_webhook(ticket_data)

    # 3e. After-Sales Ticket & HITL Guardrail
    if order_data and (wants_refund or wants_address_change or wants_replacement or guard.sentiment == "ANGRY_ESCALATION"):
        if wants_address_change:
            t_type = "address_change"
            reason = f"发货后申请修改收货地址：{user_query[:100]}"
        elif wants_refund:
            t_type = "refund"
            reason = f"申请订单退款（金额 ¥{order_data['amount_cny']:.0f}）：{user_query[:100]}"
        elif guard.sentiment == "ANGRY_ESCALATION":
            t_type = "escalation"
            reason = f"高危客诉升级店长跟进：{user_query[:100]}"
        else:
            t_type = "replacement"
            reason = f"7 天内免费换尺码/换新：{user_query[:100]}"

        tk_exec = execute_mcp_tool(
            "create_aftersales_ticket",
            {
                "order_id": order_data["order_id"],
                "ticket_type": t_type,
                "reason": reason,
                "amount_usd": order_data["amount_cny"],
                "priority": "HIGH" if guard.sentiment == "ANGRY_ESCALATION" else "MEDIUM",
            },
        )
        tool_calls_log.append(tk_exec)
        if tk_exec["ok"] and tk_exec["result"].get("created"):
            ticket_data = tk_exec["result"]["ticket"]
            if ticket_data["requires_hitl"]:
                check_steps.append("触发风控红线，已挂起并生成店长审批交付卡")
                enriched_hitl = {
                    **ticket_data,
                    "title": "店长审批交付卡片",
                    "badge": "4/4 项已核验",
                    "stamp": "转店长审批",
                    "owner": "门店店长 · 陈经理",
                    "fields": [
                        {"label": "关联订单", "value": f"{order_data['order_id']} ({order_data['channel']})"},
                        {"label": "购买商品", "value": order_data["product_name"]},
                        {"label": "涉及金额", "value": f"¥{order_data['amount_cny']:.0f}（超 ¥300 审批线）" if t_type == "refund" else f"¥{order_data['amount_cny']:.0f}"},
                        {"label": "处理类型", "value": {"refund": "大额退款审批", "address_change": "发货后拦截改址", "escalation": "高危客诉升级"}.get(t_type, t_type)},
                    ],
                    "summary": f"已核验订单 {order_data['order_id']} 真实状态，因触发风控红线已自动挂起等待店长确认。",
                    "recommendation": "核实商品吊牌或物流状态无误后点击「同意并执行」，系统将自动完成数据库更新并通知客户。",
                    "cta_label": "店长批准并执行",
                }
                ui_cards.append({"type": "hitl_approval_card", "data": enriched_hitl})
                send_feishu_hitl_webhook(ticket_data)
            else:
                check_steps.append(f"低风险标准工单已自动登记（{ticket_data['ticket_id']}）")
                ui_cards.append({"type": "ticket_card", "data": ticket_data})

    # 3e-2. Standalone human handoff / extreme complaint escalation (even without order_id!)
    wants_human = any(k in user_query for k in ["转人工", "人工客服", "找店长", "真人客服"])
    if not order_data and not ticket_data and (wants_human or guard.sentiment == "ANGRY_ESCALATION"):
        esc_exec = execute_mcp_tool(
            "create_aftersales_ticket",
            {
                "order_id": "HUMAN-HANDOFF",
                "ticket_type": "escalation",
                "reason": f"{'高危情绪客诉紧急升级' if guard.sentiment == 'ANGRY_ESCALATION' else '客户主动申请转接人工客服'}：{user_query[:100]}",
                "amount_usd": 0.0,
                "priority": "HIGH",
            },
        )
        tool_calls_log.append(esc_exec)
        if esc_exec["ok"] and esc_exec["result"].get("created"):
            ticket_data = esc_exec["result"]["ticket"]
            check_steps.append("已创建人工接管工单并推送门店主管后台")
            ui_cards.append(
                {
                    "type": "hitl_approval_card",
                    "data": {
                        **ticket_data,
                        "title": "人工客服 / 店长紧急接管单",
                        "badge": "已推送后台",
                        "stamp": "转人工接管",
                        "owner": "门店店长 · 陈经理",
                        "fields": [
                            {"label": "接管类型", "value": "高危情绪客诉优先处理" if guard.sentiment == "ANGRY_ESCALATION" else "客户申请专属人工"},
                            {"label": "客户原话", "value": user_query[:40]},
                            {"label": "响应承诺", "value": "5 分钟内人工坐席介入"},
                            {"label": "工单编号", "value": ticket_data["ticket_id"]},
                        ],
                        "summary": "系统已同步推送至商家运营后台【工单与店长审批】，店长或专属人工坐席可一键接管处理。",
                        "recommendation": "优先安抚客户情绪，核实具体诉求并提供快速解决或补偿方案。",
                        "cta_label": "店长确认接管",
                    },
                }
            )
            send_feishu_hitl_webhook(ticket_data)

    # 3f. Hybrid RAG Knowledge Search
    rag_exec = execute_mcp_tool("search_knowledge_base", {"query": user_query, "top_k": 3})
    tool_calls_log.append(rag_exec)
    rag_res = rag_exec["result"] if rag_exec["ok"] else {"confident": False, "max_confidence": 0.0, "hits": []}
    rag_confident = bool(rag_res.get("confident", False))
    rag_hits = rag_res.get("hits", [])

    if rag_confident:
        check_steps.append(f"品牌政策与尺码洗护库匹配完成（命中 {len(rag_hits)} 条依据）")
        for idx, h in enumerate(rag_hits[:3], start=1):
            citations.append(
                {
                    "index": idx,
                    "citation": h["citation"],
                    "doc_title": h["doc_title"],
                    "section_path": h["section_path"],
                    "confidence": h["confidence"],
                    "snippet": h["content"][:220],
                }
            )

    # 4. Smart Out-of-domain Refusal vs Agent-First Conversational Handling
    # Never blindly refuse greetings, follow-ups, or general shopping questions when Live LLM is active!
    from backend.app.core.config import get_settings as _gs

    has_business_hit = any([order_data, shipment_data, inventory_data, amap_data, ticket_data, handoff_data, wants_location_permission])
    is_explicit_oos = any(k in q_low for k in _EXPLICIT_OOS_HINTS)
    should_refuse = (not has_business_hit) and (is_explicit_oos or (not rag_confident and not _gs().has_live_llm))

    if should_refuse:
        latency_ms = int((time.perf_counter() - t0) * 1000)
        reply = (
            "抱歉，这个问题超出了轻棉语服饰咨询与门店服务的范围，为避免给您不准确的答复，我暂无法直接回答。\n\n"
            "您可以问我尺码怎么选、羊绒/真丝怎么洗护、您所在位置能否同城 1 小时闪送，或者发我订单号帮您查物流和办理退换货。"
        )
        router.record_usage(session_id, "rag-refusal-guard", "local_mock", active_skill.name if active_skill else "", 0, 0, 0.0, latency_ms)
        res = AgentTurnResult(
            session_id=session_id,
            reply=reply,
            sentiment=guard.sentiment,
            sentiment_label=guard.sentiment_label,
            refused_low_confidence=True,
            trace={
                "model_used": "rag-refusal-guard",
                "tier": "guardrail",
                "active_skill": active_skill.summary_dict() if active_skill else None,
                "saved_prompt_tokens": saved_tokens,
                "check_steps": ["知识库置信度低于阈值，已触发防幻觉拒答护栏"],
                "tool_calls": tool_calls_log,
                "rag_confident": False,
                "rag_max_confidence": rag_res.get("max_confidence", 0.0),
                "latency_ms": latency_ms,
                "cost_cny": 0.0,
            },
        )
        _save_conversation_log(session_id, customer_name, user_query, res)
        return res

    # 5. Tiered Live LLM Routing WITH FULL MULTI-TURN CONTEXT (history!)
    tier = "strong" if (has_business_hit and (ticket_data or handoff_data or amap_data or guard.sentiment == "ANGRY_ESCALATION")) else "fast"
    system_parts = [
        "你是国内品质服饰品牌「轻棉语」的真人专属服务顾问「林小夏」。",
        "说话风格：温暖、自然、专业、简洁（2-4 句话说清重点），像真实的资深门店顾问一样陪客户聊天。",
        "我们门店在售主力单品：双面羊绒中长款大衣(¥899)、新疆长绒棉加绒连帽卫衣(¥269)、重磅真丝垂感衬衫(¥399)、高腰直筒微弹牛仔裤(¥229)、轻盈90白鸭绒短款羽绒服(¥699)、内蒙古纯羊绒礼盒围巾(¥329)、美利奴羊毛打底衫(¥299)、英伦防风风衣(¥599)。直营门店：深圳海岸城旗舰店、深圳万象天地店、广州天环广场店、杭州湖滨银泰店。",
        "重要前台规范：1) 严禁把内部 SOP 原文、Markdown 表格源码、『根据品牌规范』『[来源: xxx]』或『客服应...』这类内部后台话术直接照搬给客户！请全部转化成对顾客说的自然人话；2) 订单、距离、天气、库存必须严格以工具返回为准，绝不编造；3) 若客户未提供订单号/尺码/位置，自然引导补充或点击定位授权卡片；4) 若知识库未直接命中，按门店顾问身份灵活解答或推荐，不生硬拒绝。",
    ]
    if active_skill:
        system_parts.append(f"\n【当前激活服务规则：{active_skill.title}】\n{active_skill.body}")

    context_blocks: list[str] = []
    if wants_location_permission:
        context_blocks.append("【已弹出浏览器位置授权卡片】请自然告知客户：可以直接点击下方「授权获取当前定位」按钮，或者直接发我您附近的地铁站/商圈名称，我立刻为您测算最近门店距离和同城闪送时间。")
    if amap_data:
        context_blocks.append(f"【高德地图 MCP 测距与实时天气结果】\n{amap_data}")
    if order_data:
        context_blocks.append(f"【订单查询结果】\n{order_data}")
    if shipment_data:
        context_blocks.append(f"【配送轨迹结果】\n{shipment_data}")
    if inventory_data:
        context_blocks.append(f"【门店实时库存结果】\n{inventory_data}")
    if ticket_data:
        context_blocks.append(f"【售后/团购工单结果】\n{ticket_data}")
    if handoff_data:
        context_blocks.append(f"【团购交付方案】\n{handoff_data}")
    if rag_confident and rag_hits:
        kb_text = "\n\n".join(f"{h['citation']}\n{h['parent_content'][:600]}" for h in rag_hits[:2])
        context_blocks.append(f"【品牌政策与尺码洗护依据】\n{kb_text}")

    llm_messages: list[dict[str, Any]] = [{"role": "system", "content": "\n".join(system_parts)}]
    # Inject real multi-turn conversation history!
    if history:
        for h_msg in history[-6:]:
            role = h_msg.get("role")
            content = (h_msg.get("content") or "").strip()
            if role in ("user", "assistant") and content:
                llm_messages.append({"role": role, "content": content[:500]})

    user_turn_prompt = user_query
    if context_blocks:
        user_turn_prompt = f"{user_query}\n\n[系统实时查库与知识依据，请据此自然回复客户]\n" + "\n\n".join(context_blocks)
    llm_messages.append({"role": "user", "content": user_turn_prompt})

    cache_seed = user_query if (not has_business_hit and not history and rag_confident) else None
    llm_res = router.generate(llm_messages, tier=tier, cache_key_seed=cache_seed)

    if llm_res is not None:
        reply = llm_res.content
        model_used = llm_res.model_used
        used_tier = llm_res.tier
        p_tok, c_tok = llm_res.prompt_tokens, llm_res.completion_tokens
        cost_cny = llm_res.cost_cny
        cache_hit = llm_res.cache_hit
        fallback_triggered = llm_res.fallback_triggered
    else:
        reply = _synthesize_grounded_reply(
            user_query=user_query,
            amap_data=amap_data,
            order_data=order_data,
            shipment_data=shipment_data,
            inventory_data=inventory_data,
            ticket_data=ticket_data,
            handoff_data=handoff_data,
            rag_hits=rag_hits if rag_confident else [],
        )
        model_used = "local-synthesizer (零Key演示模式)"
        used_tier = "local_mock"
        p_tok, c_tok, cost_cny = 0, 0, 0.0
        cache_hit = False
        fallback_triggered = False

    latency_ms = int((time.perf_counter() - t0) * 1000)
    router.record_usage(
        session_id=session_id,
        model_used=model_used,
        tier=used_tier,
        skill_used=active_skill.name if active_skill else "",
        prompt_tokens=p_tok,
        completion_tokens=c_tok,
        cost_cny=cost_cny,
        latency_ms=latency_ms,
        cache_hit=cache_hit,
    )

    res = AgentTurnResult(
        session_id=session_id,
        reply=reply,
        sentiment=guard.sentiment,
        sentiment_label=guard.sentiment_label,
        citations=citations,
        ui_cards=ui_cards,
        trace={
            "model_used": model_used,
            "tier": used_tier,
            "fallback_triggered": fallback_triggered,
            "cache_hit": cache_hit,
            "active_skill": active_skill.summary_dict() if active_skill else None,
            "saved_prompt_tokens": saved_tokens,
            "check_steps": check_steps,
            "tool_calls": tool_calls_log,
            "rag_confident": rag_confident,
            "rag_max_confidence": rag_res.get("max_confidence", 0.0),
            "prompt_tokens": p_tok,
            "completion_tokens": c_tok,
            "cost_cny": cost_cny,
            "latency_ms": latency_ms,
        },
    )
    _save_conversation_log(session_id, customer_name, user_query, res)
    return res


def _synthesize_grounded_reply(
    user_query: str,
    amap_data: dict[str, Any] | None,
    order_data: dict[str, Any] | None,
    shipment_data: dict[str, Any] | None,
    inventory_data: dict[str, Any] | None,
    ticket_data: dict[str, Any] | None,
    handoff_data: dict[str, Any] | None,
    rag_hits: list[dict[str, Any]],
) -> str:
    parts: list[str] = []

    if amap_data:
        st = amap_data["nearest_store"]
        w = amap_data["weather"]
        parts.append(
            f"查到啦～离您最近的是 **{st['name']}**，距您当前位置（{amap_data['customer_location']['address']}）约 **{amap_data['distance_km']} 公里**，骑车大概 {amap_data['ride_minutes']} 分钟就能到。\n"
            f"您这边支持 **{amap_data['delivery_mode']}**（{amap_data['fee_note']}），最快 **{amap_data['eta_minutes'] or 45} 分钟**送到！另外今天 {amap_data['city']} {w['weather']}（{w['temp']}），{w['tip']}。"
        )
        # Only append concise policy snippet if the user actually asked a pure policy question (e.g. timeout/compensation/self-pickup)
        if rag_hits and any(k in user_query for k in ["超时", "补偿", "赔付", "预留", "多久", "适合多少度", "免配送费"]):
            parts.append(rag_hits[0]["content"])
        return "\n\n".join(parts)

    if handoff_data:
        parts.append(
            f"您好！感谢您的企业团购咨询，我已为您核查好门店现货与阶梯折扣，并整理好团购需求同步给大客户经理（{handoff_data['owner']}）跟进：\n"
            f"- {handoff_data['recommendation']}。"
        )
        return "\n\n".join(parts)

    if order_data:
        parts.append(
            f"您好！帮您查到订单 **{order_data['order_id']}**（{order_data['product_name']}，实付 ¥{order_data['amount_cny']:.0f}），由 **{order_data['warehouse']}** 发出。"
        )

    if shipment_data:
        line = f"目前由 **{shipment_data['carrier']}** 配送，最新动态：{shipment_data['current_location']}（{shipment_data['estimated_delivery']}）。"
        if shipment_data.get("compensation_eligible"):
            line += " 非常抱歉让您久等了，因配送已超时 30 分钟以上，为您送上 **¥20 无门槛关怀券**。"
        parts.append(line)

    if inventory_data and inventory_data.get("items"):
        lines = ["帮您查到目前各直营门店的现货情况："]
        for it in inventory_data["items"][:4]:
            lines.append(f"- **{it['warehouse']}**：余 **{it['available_qty']} 件**（{it['restock_eta']}）")
        parts.append("\n".join(lines))

    if ticket_data:
        if ticket_data["requires_hitl"]:
            parts.append(
                f"我已为您提交优先处理单（编号 `{ticket_data['ticket_id']}`）转交店长快速确认，确认后我们会第一时间为您办妥。"
            )
        else:
            parts.append(f"已为您登记好售后单（编号 `{ticket_data['ticket_id']}`），门店会尽快为您安排处理。")

    if rag_hits and not (order_data or shipment_data or ticket_data or inventory_data):
        parts.append(rag_hits[0]["content"])
        if len(rag_hits) > 1 and rag_hits[1]["confidence"] >= 0.21:
            parts.append(rag_hits[1]["content"][:260])

    if not parts:
        parts.append(
            "您好！您可以直接点击下方卡片的「授权获取当前定位」按钮，或者发我您附近的地铁站/商圈名称（比如「高新中地铁站」），我马上帮您测算最近门店距离和同城闪送时间。"
        )

    return "\n\n".join(parts)
