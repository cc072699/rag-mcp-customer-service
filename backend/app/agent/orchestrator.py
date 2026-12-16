from __future__ import annotations

import json
import re
import threading
import time
from dataclasses import dataclass, field
from typing import Any

from backend.app.agent.guardrails import run_input_guardrails
from backend.app.agent.skills_loader import get_skills_registry
from backend.app.core.llm_router import get_model_router
from backend.app.core.takeover import (
    enter_human_takeover,
    get_takeover_state,
    touch_takeover_activity,
)
from backend.app.db.models import ConversationLog
from backend.app.db.session import get_db_session, init_db
from backend.app.mcp_server.feishu_bitable import get_bitable_status, send_feishu_bot_alert
from backend.app.mcp_server.registry import execute_mcp_tool
from backend.app.rag.feishu_sync import send_feishu_hitl_webhook


_ORDER_ID_RE = re.compile(r"(SY-\d{8}-[A-Z0-9]{4})", re.IGNORECASE)
_TICKET_ID_RE = re.compile(r"(TK-\d{8}-[A-Z0-9]{3,6})", re.IGNORECASE)
_SHORT_ORDER_RE = re.compile(r"(?:订单|单号|order)[^\d]{0,4}(\d{4})\b", re.IGNORECASE)
_PHONE_LAST4_RE = re.compile(r"1[3-9]\d[\d\*]{4}(\d{4})|(?:尾号|后四位|后4位|手机)[^\d]{0,4}(\d{4})")
_SKU_RE = re.compile(r"(SY-[A-Z0-9]{3,12})", re.IGNORECASE)
_BULK_QTY_RE = re.compile(r"(\d{1,4})\s*(?:台|套|部|个)", re.IGNORECASE)
_RENT_DAYS_RE = re.compile(r"(\d{1,2})\s*天")
_GPS_RE = re.compile(r"\[GPS:(-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)\]", re.IGNORECASE)

_KNOWN_CUSTOMER_NAMES = [
    "陈思琪", "林雨晴", "周明轩", "苏婉宁", "张志远", "赵梦瑶",
    "王悦然", "李嘉豪", "许知夏", "沈清欢", "顾明诚", "唐小渔",
]

_SKU_UNIT_PRICE = {
    "SY-POCKET3": ("大疆 Osmo Pocket 3 全能套装", 55.0),
    "SY-A7M4": ("索尼 Alpha 7 IV 全画幅微单", 158.0),
    "SY-X100VI": ("富士 X100VI 复古旁轴相机", 119.0),
    "SY-S24U": ("三星 Galaxy S24 Ultra 演唱会神器", 79.0),
    "SY-AIR3S": ("大疆 Air 3S 畅飞三电航拍套装", 138.0),
    "SY-MBP14": ("MacBook Pro 14 (M4 Pro 24G+1TB)", 109.0),
    "SY-SIGMA2470": ("适马 24-70mm F2.8 (索尼E口)", 68.0),
    "SY-RS4PRO": ("大疆 RS4 Pro 三轴稳定器", 65.0),
    "SY-IPAD13": ("iPad Pro 13 + Apple Pencil Pro", 75.0),
    "SY-PS5PRO": ("索尼 PS5 Pro 双手柄套装", 69.0),
    "SY-XGIMI": ("极米 RS10 4K 激光投影仪", 59.0),
    "SY-QUEST3": ("Meta Quest 3 (512GB) MR头显", 72.0),
}

_SKU_KEYWORD_MAP = {
    "pocket": "SY-POCKET3",
    "口袋": "SY-POCKET3",
    "osmo": "SY-POCKET3",
    "a7m4": "SY-A7M4",
    "索尼": "SY-A7M4",
    "微单": "SY-A7M4",
    "x100": "SY-X100VI",
    "富士": "SY-X100VI",
    "三星": "SY-S24U",
    "s24": "SY-S24U",
    "演唱会": "SY-S24U",
    "air3": "SY-AIR3S",
    "air 3": "SY-AIR3S",
    "无人机": "SY-AIR3S",
    "航拍": "SY-AIR3S",
    "macbook": "SY-MBP14",
    "笔记本": "SY-MBP14",
    "电脑": "SY-MBP14",
    "适马": "SY-SIGMA2470",
    "24-70": "SY-SIGMA2470",
    "镜头": "SY-SIGMA2470",
    "rs4": "SY-RS4PRO",
    "稳定器": "SY-RS4PRO",
    "ipad": "SY-IPAD13",
    "平板": "SY-IPAD13",
    "ps5": "SY-PS5PRO",
    "游戏机": "SY-PS5PRO",
    "极米": "SY-XGIMI",
    "投影": "SY-XGIMI",
    "quest": "SY-QUEST3",
    "vr": "SY-QUEST3",
}

_STORE_MAP = {
    "海岸城": "深圳海岸城体验店",
    "万象天地": "深圳万象天地取还点",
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
    human_takeover: bool = False
    takeover_state: dict[str, Any] = field(default_factory=dict)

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
            "human_takeover": self.human_takeover,
            "takeover_state": self.takeover_state,
        }


_BARE_4DIGIT_RE = re.compile(r"(?<!\d)(\d{4})(?!\d)")


def _extract_order_id(text: str) -> str | None:
    """Strictly extract ONLY full high-entropy order IDs (SY-YYYYMMDD-XXXX). Never match bare names or 4-digit numbers!"""
    m = _ORDER_ID_RE.search(text or "")
    if m:
        return m.group(1).upper()
    return None


def _extract_customer_name(text: str) -> str | None:
    t = text or ""
    for cname in _KNOWN_CUSTOMER_NAMES:
        if cname in t:
            return cname
    # Also match dynamic names from newly created orders or "查<姓名>的订单"
    m = re.search(r"(?:我叫|我是|姓名[是为：:\s]*|查(?:一下|下)?|帮我查(?:一下|下)?)([\u4e00-\u9fa5]{2,4})(?:的订单|订单|手机|尾号|\s+\d{4}|$)", t)
    if m:
        cand = m.group(1)
        if cand not in ("一下", "我的", "这个", "那个", "订单", "租机", "顺丰", "同城", "门店", "退款", "退租", "工单", "客服", "人工"):
            return cand
    return None


def _extract_phone_last4(text: str, *, allow_bare: bool = False) -> str | None:
    t = text or ""
    m = _PHONE_LAST4_RE.search(t)
    if m:
        return m.group(1) or m.group(2)
    if allow_bare:
        # Avoid matching years (2025/2026) or order suffixes inside SY-...
        cleaned = _ORDER_ID_RE.sub("", t)
        for cand in _BARE_4DIGIT_RE.findall(cleaned):
            if cand not in ("2024", "2025", "2026", "2027", "1000", "2000", "5000"):
                return cand
    return None


def _extract_last_session_order_id(session_id: str) -> str | None:
    """Recover the most recent order_id shown in this session's persisted ConversationLog cards."""
    if not session_id:
        return None
    try:
        with get_db_session() as db:
            rows = (
                db.query(ConversationLog)
                .filter(ConversationLog.session_id == session_id)
                .order_by(ConversationLog.id.desc())
                .limit(8)
                .all()
            )
            for r in rows:
                try:
                    cards = json.loads(r.cards_json or "[]")
                except Exception:
                    cards = []
                for c in cards:
                    data = c.get("data") or {}
                    oid = (data.get("order") or {}).get("order_id") or data.get("order_id")
                    if oid and str(oid).upper().startswith("SY-"):
                        return str(oid).upper()
                found = _extract_order_id(r.user_message or "") or _extract_order_id(r.assistant_reply or "")
                if found:
                    return found
    except Exception:
        return None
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


def _notify_feishu_human_request_async(session_id: str, customer_name: str, reason: str) -> None:
    def _worker() -> None:
        st = get_bitable_status()
        send_feishu_bot_alert(
            title=f"客户发起转人工服务 | {customer_name}",
            lines=[
                f"**会话编号**：`{session_id}`",
                f"**客户留言**：{reason[:180] or '客户点击了转人工客服按钮'}",
                "**自动超时**：若 3 分钟内无新消息将自动切回 AI 顾问",
                "请登录运营后台【会话质检与人工接管】及时回复。",
            ],
            color="orange",
            button_text="查看飞书工单台账" if st.get("url") else "",
            button_url=st.get("url", ""),
        )

    threading.Thread(target=_worker, daemon=True).start()


def run_agent_turn(
    user_query: str,
    session_id: str = "default-session",
    history: list[dict[str, str]] | None = None,
    customer_name: str = "在线客户",
) -> AgentTurnResult:
    t0 = time.perf_counter()
    router = get_model_router()
    skills_reg = get_skills_registry()

    # 0. Human Takeover Gate: if session is in active human takeover, keep AI completely silent!
    tk = get_takeover_state(session_id, auto_expire=True)
    if tk.get("active"):
        tk = touch_takeover_activity(session_id)
        res = AgentTurnResult(
            session_id=session_id,
            reply="",
            sentiment="CALM",
            sentiment_label="人工服务中",
            human_takeover=True,
            takeover_state=tk,
            trace={
                "model_used": "人工等待回复",
                "tier": "human_takeover",
                "active_skill": None,
                "saved_prompt_tokens": 0,
                "check_steps": ["会话处于人工接管状态，AI 自动回复已静音，等待坐席回复"],
                "tool_calls": [],
                "rag_confident": False,
                "rag_max_confidence": 0.0,
                "latency_ms": int((time.perf_counter() - t0) * 1000),
                "cost_cny": 0.0,
            },
        )
        _save_conversation_log(session_id, customer_name, user_query, res)
        return res

    # 0.5 Explicit customer handoff trigger ("转人工" / "找人工" / "人工客服")
    stripped_q = user_query.strip()
    if len(stripped_q) <= 28 and any(
        k in stripped_q for k in ("转人工", "找人工", "要人工", "人工客服", "人工介入", "人工服务", "真人客服")
    ):
        tk = enter_human_takeover(
            session_id,
            started_by="customer",
            customer_name=customer_name,
            reason=stripped_q,
            write_notice=False,
        )
        _notify_feishu_human_request_async(session_id, customer_name, stripped_q)
        reply = (
            "已为您转接人工客服，当前 AI 自动回复已暂停，请直接补充您的问题等待人工坐席回复～\n\n"
            "（温馨提示：超过 3 分钟无新消息将自动切回 AI 智能顾问，您也可以随时点击上方「结束人工」自主关闭。）"
        )
        res = AgentTurnResult(
            session_id=session_id,
            reply=reply,
            sentiment="CALM",
            sentiment_label="人工接入中",
            human_takeover=True,
            takeover_state=tk,
            trace={
                "model_used": "系统提示",
                "tier": "human_takeover",
                "active_skill": None,
                "saved_prompt_tokens": 0,
                "check_steps": ["客户主动发起转人工，AI 已静音并推送坐席提醒"],
                "tool_calls": [],
                "rag_confident": True,
                "rag_max_confidence": 1.0,
                "latency_ms": int((time.perf_counter() - t0) * 1000),
                "cost_cny": 0.0,
            },
        )
        _save_conversation_log(session_id, customer_name, user_query, res)
        return res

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
            "您可以直接让我帮您查租赁订单、测算高德同城 2 小时闪送、查询门店可用档期或办理续租/退租。"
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

    # 3. Entity Extraction & MCP Tool Planning (Strict Privacy: Full Order ID OR Name + Phone Last-4 BOTH required!)
    explicit_order_in_query = _extract_order_id(user_query)
    tk_match = _TICKET_ID_RE.search(user_query)
    explicit_ticket_id = tk_match.group(1).upper() if tk_match else None
    order_id = explicit_order_in_query
    if not order_id and history:
        for msg in reversed(history[-6:]):
            found = _extract_order_id(msg.get("content", ""))
            if found:
                order_id = found
                break
    if not order_id:
        order_id = _extract_last_session_order_id(session_id)

    # Extract Name + Phone Last-4 (supports single-turn "周明轩 2093" and multi-turn verification!)
    q_name = _extract_customer_name(user_query)
    q_phone4 = _extract_phone_last4(user_query, allow_bare=bool(q_name) or len(user_query.strip()) <= 16)
    hist_name: str | None = None
    hist_phone4: str | None = None
    if history and not explicit_order_in_query:
        for msg in reversed(history[-4:]):
            if msg.get("role") == "user":
                if not hist_name:
                    hist_name = _extract_customer_name(msg.get("content", ""))
                if not hist_phone4:
                    hist_phone4 = _extract_phone_last4(msg.get("content", ""), allow_bare=True)

    verified_name = q_name or (hist_name if q_phone4 else None)
    verified_phone4 = q_phone4 or (hist_phone4 if q_name else None)
    identity_verify_note = ""
    if not explicit_order_in_query:
        if q_name and not verified_phone4:
            # Bare name without phone last 4 -> block order lookup and ask for phone last 4!
            order_id = None
            identity_verify_note = f"客户仅提供了姓名「{q_name}」，未提供手机尾号后 4 位。为防止隐私数据暴露，系统已拦截查单。请礼貌告知客户：为保护账户与收货地址安全，请补充下单手机号后 4 位（或提供完整订单号 SY-...）完成核验后再为您查询。"
        elif q_phone4 and not verified_name and not order_id:
            # Bare phone last 4 without name -> block order lookup and ask for customer name!
            identity_verify_note = f"客户仅提供了手机尾号「{q_phone4}」，未提供下单人姓名。为防止隐私数据暴露，系统已拦截查单。请礼貌告知客户：为保护隐私安全，请同时提供下单人姓名（或完整订单号 SY-...）完成双重核验。"

    sku = _extract_sku(user_query)
    if not sku and history and (
        any(k in q_low for k in ["多少钱", "租金", "价格", "几折", "安心保", "库存", "现货", "有货", "下单", "租"])
        or bool(_RENT_DAYS_RE.search(user_query))
    ):
        for msg in reversed(history[-4:]):
            found_sku = _extract_sku(msg.get("content", ""))
            if found_sku:
                sku = found_sku
                break
    store_filter = _extract_store_filter(user_query)

    wants_refund = any(k in q_low for k in ["退款", "退租", "退押金", "退货", "退钱", "取消订单", "refund"])
    wants_address_change = any(k in q_low for k in ["改地址", "修改地址", "修改收货地址", "改收货地址", "换地址", "改址", "改送"])
    wants_replacement = any(k in q_low for k in ["补发", "漏发", "换机", "续租"])
    wants_logistics = any(k in q_low for k in ["物流", "快递", "还没到", "到哪", "骑手", "超时", "派送", "顺丰"])
    wants_inventory = any(k in q_low for k in ["库存", "有货", "缺货", "现货", "档期", "有没有货", "还有几台", "可租"])
    wants_group_buy = any(k in q_low for k in ["团租", "团购", "展会", "剧组", "批量", "企业采购", "报价", "专票", "对公", "月结"])
    wants_booking = (
        any(k in q_low for k in ["重新下单", "帮我下单", "直接下单", "我要下单", "下个单", "怎么下单", "去哪下单", "租三天", "租两天", "租五天", "租七天", "今天租", "今天 租"])
        and not wants_refund
        and not wants_group_buy
        and not wants_address_change
    )
    qty_match = _BULK_QTY_RE.search(user_query)
    bulk_qty = int(qty_match.group(1)) if qty_match else (10 if wants_group_buy else 0)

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
    asks_my_distance = any(
        k in user_query
        for k in [
            "离我", "当前位置", "当前地址", "当前具体地址", "具体地址", "我这", "多远",
            "最近的门店", "附近有门店", "附近门店", "现在的位置", "实时位置",
        ]
    )
    asks_location_card = any(
        k in user_query
        for k in [
            "授权卡片", "定位卡片", "重新定位", "怎么测距", "怎么定位", "授权位置", "定位在哪", "重新授权",
            "我的位置", "我在哪", "位置在哪", "获取位置", "定位一下", "查一下位置",
        ]
    ) or (
        prev_asked_location
        and any(k in user_query for k in ["在哪", "没看到", "看不到", "没有卡片", "找不到", "弹不出来"])
    )

    wants_location_permission = (
        (asks_my_distance or asks_location_card)
        and not has_specific_place
        and not gps_match
        and not wants_address_change
    )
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
                    "desc": "授权后我将通过高德地图为您实时测算最近深域租机取还门店的距离、骑行时长与 2 小时闪送资格。",
                },
            }
        )

    # 3a. Amap Official MCP: Location (GPS or address) + Nearest Store Distance + Flash Delivery ETA + Live Weather
    explicit_order_in_query = bool(_ORDER_ID_RE.search(user_query))
    if wants_amap and (bool(gps_match) or has_specific_place or not explicit_order_in_query):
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

    # 3b. Order & Shipment MCP (Full Order ID OR verified Name + Phone Last-4 dual-factor match!)
    if not identity_verify_note and (order_id or (verified_name and verified_phone4)):
        if explicit_order_in_query or (order_id and not (verified_name and verified_phone4)):
            ord_args: dict[str, Any] = {"order_id": order_id}
        else:
            ord_args = {"customer_name": verified_name, "phone_last4": verified_phone4}
        ord_exec = execute_mcp_tool("query_order", ord_args)
        tool_calls_log.append(ord_exec)
        if ord_exec["ok"] and ord_exec["result"].get("found"):
            order_data = ord_exec["result"]["order"]
            order_id = order_data["order_id"]
            check_steps.append(
                f"订单身份核验通过（{order_data['order_id']}）"
                if verified_name and verified_phone4
                else f"订单与支付记录核验完成（{order_data['order_id']}）"
            )
            ui_cards.append({"type": "order_card", "data": ord_exec["result"]})
            if not sku:
                sku = order_data.get("sku")
        elif ord_exec["ok"] and ord_exec["result"].get("verification_failed"):
            check_steps.append("姓名与手机尾号双重核验未匹配，已拒绝泄露订单信息")
            identity_verify_note = ord_exec["result"].get("error", "姓名与手机尾号不匹配，请核对后重试。")

        if order_data:
            if wants_logistics or order_data.get("status") == "SHIPPED" or wants_address_change:
                ship_exec = execute_mcp_tool("query_shipment", {"order_id_or_tracking": order_data["order_id"]})
                tool_calls_log.append(ship_exec)
                if ship_exec["ok"] and ship_exec["result"].get("found"):
                    shipment_data = ship_exec["result"]["shipment"]
                    check_steps.append(f"配送轨迹拉取完成（{shipment_data['carrier']}）")
                    ui_cards.append({"type": "shipment_card", "data": shipment_data})

    # 3b-0. Deterministic Privacy Guardrail: if identity verification is incomplete or failed, stop & ask politely (zero PII leak!)
    if identity_verify_note and not order_data:
        latency_ms = int((time.perf_counter() - t0) * 1000)
        if q_name and not verified_phone4:
            reply = (
                f"您好！为保护您的账户与收货地址隐私，仅凭姓名（{q_name}）暂无法直接调取订单信息。\n\n"
                "请补充提供 **下单手机号后 4 位**（例如直接回复 `2093`），或发送您的 **完整订单号**（如 `SY-20261211-2190`），核验通过后我立刻为您查询～"
            )
        elif q_phone4 and not verified_name:
            reply = (
                f"您好！为保护您的隐私安全，仅凭手机尾号（{q_phone4}）暂无法直接调取订单。\n\n"
                "请补充提供 **下单人姓名** 完成双重核验，或直接发送您的 **完整订单号**（如 `SY-20261211-2190`），我马上帮您查～"
            )
        else:
            reply = (
                "抱歉，姓名与手机尾号核验未匹配到对应订单，为保护客户隐私暂无法展示信息。\n\n"
                "请核对 **下单人姓名 + 手机号后 4 位** 是否输入正确，或直接发我 **完整订单号**（如 `SY-20261211-2190`）再试一次～"
            )
        res = AgentTurnResult(
            session_id=session_id,
            reply=reply,
            sentiment=guard.sentiment,
            sentiment_label="隐私核验",
            trace={
                "model_used": "privacy-verify-guard",
                "tier": "guardrail",
                "active_skill": active_skill.summary_dict() if active_skill else None,
                "saved_prompt_tokens": saved_tokens,
                "check_steps": ["隐私防泄露护栏生效：需「姓名 + 手机尾号后 4 位」双重核验或完整订单号"],
                "tool_calls": tool_calls_log,
                "rag_confident": False,
                "rag_max_confidence": 0.0,
                "latency_ms": latency_ms,
                "cost_cny": 0.0,
            },
        )
        _save_conversation_log(session_id, customer_name, user_query, res)
        return res

    # 3b-2. Direct Ticket Status MCP Lookup (supports querying by TK-... or follow-up like "现在呢 / 审批结果 / 驳回了吗")
    queried_ticket: dict[str, Any] | None = None
    wants_ticket_status = bool(explicit_ticket_id) or any(
        k in q_low for k in ["工单", "审批", "审核", "驳回", "通过了吗", "结果", "进度", "现在呢", "退了吗", "退款状态"]
    )
    if explicit_ticket_id or (wants_ticket_status and order_id):
        tk_q_exec = execute_mcp_tool("query_ticket", {"ticket_or_order_id": explicit_ticket_id or order_id})
        tool_calls_log.append(tk_q_exec)
        if tk_q_exec["ok"] and tk_q_exec["result"].get("found"):
            queried_ticket = tk_q_exec["result"]["ticket"]
            check_steps.append(f"售后工单实时状态核验完成（{queried_ticket['ticket_id']}：{queried_ticket['status_cn']}）")
            ui_cards.append({"type": "ticket_card", "data": queried_ticket})
            if not order_id and queried_ticket.get("order_id", "").startswith("SY-"):
                order_id = queried_ticket["order_id"]

    # 3c. Multi-Store Inventory MCP (ONLY when a specific product/SKU or store stock is requested — never dump all 20 rows!)
    if (wants_inventory and (sku or store_filter)) or wants_group_buy or (wants_amap and sku):
        inv_exec = execute_mcp_tool("query_inventory", {"sku_or_keyword": sku or "", "warehouse": store_filter})
        tool_calls_log.append(inv_exec)
        if inv_exec["ok"] and inv_exec["result"].get("found"):
            inventory_data = inv_exec["result"]
            check_steps.append(f"直营门店实时库存核验完成（{inventory_data['count']} 家门店）")
            ui_cards.append({"type": "inventory_card", "data": inventory_data})

    # 3c-2. Plan A: Compliant Mini-Program Booking Guide Card (no direct AI payment/order placement!)
    booking_guide_data: dict[str, Any] | None = None
    if wants_booking:
        book_sku = sku or (order_data.get("sku") if order_data else None)
        if not book_sku and history:
            for m in reversed(history[-6:]):
                found_s = _extract_sku(m.get("content", ""))
                if found_s:
                    book_sku = found_s
                    break
        if book_sku and book_sku in _SKU_UNIT_PRICE:
            prod_name, base_daily = _SKU_UNIT_PRICE[book_sku]
            cn_days_map = {"一天": 1, "两天": 2, "二天": 2, "三天": 3, "四天": 4, "五天": 5, "六天": 6, "七天": 7, "一周": 7, "十天": 10, "十五天": 15, "一个月": 30}
            days = 3
            dm = _RENT_DAYS_RE.search(user_query)
            if dm:
                days = max(1, min(30, int(dm.group(1))))
            else:
                for k_cn, v_cn in cn_days_map.items():
                    if k_cn in user_query:
                        days = v_cn
                        break
            if days >= 15:
                disc, tier_label = 0.55, "月租档 55 折（送安心保）"
            elif days >= 7:
                disc, tier_label = 0.72, "周租档 72 折（双程顺丰包邮）"
            elif days >= 3:
                disc, tier_label = 0.85, "旅拍档 85 折（寄出顺丰包邮）"
            else:
                disc, tier_label = 1.0, "短租标准价"
            rent_total = round(base_daily * days * disc)
            ins_fee = 0 if days >= 15 else max(19, min(199, round(rent_total * 0.15)))
            store_name = store_filter or (order_data.get("warehouse") if order_data else "深圳万象天地取还点")
            booking_guide_data = {
                "sku": book_sku,
                "product_name": prod_name,
                "days": days,
                "tier_label": tier_label,
                "base_daily": base_daily,
                "rent_total": rent_total,
                "insurance_fee": ins_fee,
                "total_with_insurance": rent_total + ins_fee,
                "warehouse": store_name,
                "channel_tip": "微信 / 支付宝搜索「深域租机」官方小程序完成实名认证与芝麻信用免押下单",
            }
            check_steps.append(f"已生成合规小程序下单引导卡（{prod_name} · {days} 天 · ¥{rent_total}）")
            ui_cards.append({"type": "booking_guide_card", "data": booking_guide_data})

    # 3d. Enterprise / Crew Bulk Rental High-Intent Handoff Card
    if wants_group_buy and not order_data:
        lead_sku = sku or "SY-MBP14"
        prod_name, unit_price = _SKU_UNIT_PRICE.get(lead_sku, ("MacBook Pro 14 (M4 Pro 24G+1TB)", 109.0))
        eff_qty = max(5, bulk_qty)
        discount = 0.65 if eff_qty >= 30 else (0.75 if eff_qty >= 10 else 0.85)
        discount_label = "65 折起（30台+驻场调试档）" if eff_qty >= 30 else ("75 折（10台+送备用机档）" if eff_qty >= 10 else "85 折（5台+团租档）")
        est_amount = round(eff_qty * unit_price * 5 * discount, 2)

        tk_exec = execute_mcp_tool(
            "create_aftersales_ticket",
            {
                "order_id": f"LEAD-{lead_sku}",
                "ticket_type": "sales_lead",
                "reason": f"企业/剧组团租高意向询盘：{prod_name} × {eff_qty} 台，5天预估租金 ¥{est_amount:,.0f}（{discount_label}）",
                "amount_usd": est_amount,
                "priority": "HIGH",
            },
        )
        tool_calls_log.append(tk_exec)
        if tk_exec["ok"] and tk_exec["result"].get("created"):
            ticket_data = tk_exec["result"]["ticket"]
            check_steps.append("企业/剧组团租阶梯价与备机保障政策匹配完成")
            check_steps.append("4/4 高意向团租交付单已生成，自动推送大客户经理")
            handoff_data = {
                "ticket_id": ticket_data["ticket_id"],
                "status": ticket_data["status"],
                "mode": "sales_lead",
                "title": "企业团租交付卡片",
                "badge": "4/4 项已确认",
                "stamp": "交付企业大单",
                "channel": "企业团租询盘 · 自动转人工",
                "owner": "企业客户经理 · 陈经理",
                "amount_cny": est_amount,
                "fields": [
                    {"label": "意向机型", "value": prod_name},
                    {"label": "租借台数", "value": f"{eff_qty} 台（{discount_label}）"},
                    {"label": "增值权益", "value": "赠送10%备用机 + 企业授信免押 + 6%租赁专票"},
                    {"label": "5天预估租金", "value": f"¥{est_amount:,.0f}（同城专车送达）"},
                ],
                "summary": f"企业客户咨询 {eff_qty} 台 {prod_name} 批量租借及对公专票，已达到高意向大单转人工标准。",
                "recommendation": f"30 分钟内发送正式 PDF 报价单（按 {discount_label} 核算 5 天约 ¥{est_amount:,.0f}，含 10% 免费备用机与 6% 专票），同步确认企业免押授信与锁档。",
                "cta_label": "接管并发送报价",
            }
            ui_cards.append({"type": "handoff_card", "data": handoff_data})
            send_feishu_hitl_webhook(ticket_data)

    # 3e. After-Sales Ticket, Interactive Refund Confirm Card & HITL Guardrail
    refund_confirm_data: dict[str, Any] | None = None
    existing_order_tickets: list[dict[str, Any]] = []
    if order_data:
        for tc in tool_calls_log:
            if tc.get("tool") == "query_order" and tc.get("ok"):
                existing_order_tickets = tc.get("result", {}).get("existing_tickets") or []

    if order_data and (wants_refund or wants_address_change or wants_replacement or guard.sentiment == "ANGRY_ESCALATION"):
        # Special production UX for Refund: prevent duplicate tickets & show interactive confirmation card first!
        if wants_refund and not wants_address_change and guard.sentiment != "ANGRY_ESCALATION":
            from backend.app.core.policy import get_runtime_policy

            hitl_threshold = float(get_runtime_policy().get("hitl_amount_threshold_cny", 500.0))
            active_refund_tk = next(
                (t for t in existing_order_tickets if t.get("ticket_type") == "refund" and t.get("status") in ("OPEN", "PENDING_APPROVAL")),
                None,
            )
            if order_data.get("status") == "REFUNDED":
                check_steps.append(f"订单 {order_data['order_id']} 已完成退款，无需重复建单")
                refund_confirm_data = {"already_refunded": True, "order": order_data}
            elif active_refund_tk:
                check_steps.append(f"该订单已有进行中的退款工单（{active_refund_tk['ticket_id']}），已防止重复建单")
                ticket_data = {
                    **active_refund_tk,
                    "order_id": order_data["order_id"],
                    "requires_hitl": active_refund_tk.get("status") == "PENDING_APPROVAL",
                }
                if not ticket_data["requires_hitl"]:
                    ui_cards.append({"type": "ticket_card", "data": ticket_data})
            elif not explicit_order_in_query or len(user_query.strip()) <= 18:
                # Conversational "我要退款" -> show interactive confirmation card instead of silently creating a ticket!
                status = str(order_data.get("status") or "PROCESSING")
                amount = float(order_data.get("amount_cny") or 0.0)
                needs_approval = amount > hitl_threshold or status in ("SHIPPED", "DELIVERED")
                if status == "PROCESSING":
                    rule_text = (
                        f"当前未发货，确认后将提交大额退租审批（金额 ¥{amount:.0f} > ¥{hitl_threshold:.0f}）"
                        if amount > hitl_threshold
                        else "当前未发货，确认后将立即受理全额秒退、免收手续费"
                    )
                elif status == "SHIPPED":
                    rule_text = "当前设备已出库在途，确认后将自动创建「物流拦截与退租审批工单」（能拦截则原路退回，未拦下可签收后原样寄回验机退款）"
                else:
                    rule_text = "当前设备已签收，确认后将创建「提前退租验机工单」，按实际租用天数阶梯价折算退还余款"

                refund_confirm_data = {
                    "session_id": session_id,
                    "order_id": order_data["order_id"],
                    "sku": order_data.get("sku", ""),
                    "product_name": order_data.get("product_name", ""),
                    "customer_name": order_data.get("customer_name", customer_name),
                    "warehouse": order_data.get("warehouse", ""),
                    "status": status,
                    "amount_cny": amount,
                    "requires_hitl": needs_approval,
                    "rule_text": rule_text,
                    "reasons": ["临时改期/行程有变", "想换租其他机型", "物流配送较慢", "下单拍错/不需要了"],
                }
                check_steps.append(f"已匹配上下文订单 {order_data['order_id']}，弹出交互式退款申请确认卡片")
                ui_cards.append({"type": "refund_confirm_card", "data": refund_confirm_data})
            else:
                # Explicit order_id + full detailed reason in one message -> direct ticket creation
                t_type = "refund"
                reason = f"申请订单退款（金额 ¥{order_data['amount_cny']:.0f}）：{user_query[:100]}"
                tk_exec = execute_mcp_tool(
                    "create_aftersales_ticket",
                    {
                        "order_id": order_data["order_id"],
                        "ticket_type": t_type,
                        "reason": reason,
                        "amount_usd": order_data["amount_cny"],
                        "priority": "MEDIUM",
                    },
                )
                tool_calls_log.append(tk_exec)
                if tk_exec["ok"] and tk_exec["result"].get("created"):
                    ticket_data = tk_exec["result"]["ticket"]
        else:
            if wants_address_change:
                t_type = "address_change"
                reason = f"发货后申请修改收货地址：{user_query[:100]}"
            elif guard.sentiment == "ANGRY_ESCALATION":
                t_type = "escalation"
                reason = f"高危客诉升级店长跟进：{user_query[:100]}"
            else:
                t_type = "replacement"
                reason = f"配件补发/设备换机：{user_query[:100]}"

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

        if ticket_data and not any(c.get("type") in ("hitl_approval_card", "ticket_card") for c in ui_cards):
            t_type = ticket_data.get("ticket_type", "refund")
            if ticket_data.get("requires_hitl"):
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
                        {"label": "涉及金额", "value": f"¥{order_data['amount_cny']:.0f}（超审批红线）" if t_type == "refund" else f"¥{order_data['amount_cny']:.0f}"},
                        {"label": "处理类型", "value": {"refund": "大额退租/退款审批", "address_change": "发货后拦截改址", "escalation": "高危客诉升级"}.get(t_type, t_type)},
                    ],
                    "summary": f"已核验租赁订单 {order_data['order_id']} 真实状态，因触发风控红线已自动挂起等待主管确认。",
                    "recommendation": "核实设备物流或验机状态无误后点击「同意并执行」，系统将自动完成订单状态回写并通知租客。",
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
        check_steps.append(f"深域租机主知识库匹配完成（命中 {len(rag_hits)} 条依据）")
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

    has_business_hit = any([order_data, shipment_data, inventory_data, amap_data, ticket_data, queried_ticket, handoff_data, booking_guide_data, wants_location_permission])
    is_explicit_oos = any(k in q_low for k in _EXPLICIT_OOS_HINTS)
    should_refuse = (not has_business_hit) and (is_explicit_oos or (not rag_confident and not _gs().has_live_llm))

    if should_refuse:
        latency_ms = int((time.perf_counter() - t0) * 1000)
        reply = (
            "抱歉，这个问题超出了深域租机的数码影像租赁与售后服务范围，为避免给您不准确的答复，我暂无法直接回答。\n\n"
            "您可以问我器材怎么选（演唱会/旅拍/航拍/办公）、芝麻信用免押与安心保规则、您所在位置能否同城 2 小时闪送，或者发我订单号帮您查物流和办理续租/退租。"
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
        "你是国内数码影像同城租赁品牌「深域租机」的真人专属器材顾问「林小夏」。",
        "说话风格：专业、热情、简洁（2-4 句话说清重点），像真实的资深影像器材店顾问一样陪租客沟通。",
        "我们门店在租主力机型：大疆 Pocket 3(¥55/天)、索尼 A7M4(¥158/天)、富士 X100VI(¥119/天)、三星 S24 Ultra 演唱会神器(¥79/天)、大疆 Air 3S 无人机(¥138/天)、MacBook Pro 14 M4 Pro(¥109/天)、适马 24-70 F2.8 索尼E口(¥68/天)、大疆 RS4 Pro 稳定器(¥65/天)、iPad Pro 13(¥75/天)、PS5 Pro(¥69/天)、极米 4K 投影仪(¥59/天)、Meta Quest 3(¥72/天)。直营取还门店：深圳海岸城体验店、深圳万象天地取还点、广州天环广场店、杭州湖滨银泰店。",
        "重要前台规范：1) 严禁把内部 SOP 原文、Markdown 表格源码、『根据品牌规范』『[来源: xxx]』或『客服应...』这类内部后台话术直接照搬给客户！请全部转化成对租客说的自然人话；2) 订单、距离、天气、库存必须严格以工具返回为准，绝不编造；3) 若客户未提供订单号/机型/位置，自然引导补充或点击定位授权卡片；4) 若知识库未直接命中，按资深器材顾问身份灵活解答推荐，不生硬拒绝；5) 客服窗口仅负责咨询、算价、查单与售后，绝不承诺替客户直接扣款下单或私自建单，涉及下单须引导客户前往「深域租机」微信/支付宝官方小程序完成实名与芝麻免押下单。",
    ]
    if active_skill:
        system_parts.append(f"\n【当前激活服务规则：{active_skill.title}】\n{active_skill.body}")

    context_blocks: list[str] = []
    if wants_location_permission:
        context_blocks.append(
            "【已弹出浏览器位置授权卡片】当前聊天回复正下方已渲染「授权获取您的当前位置」交互卡片。"
            "请直接告知客户：卡片就在本条回复正下方，可点「授权获取当前定位」按钮，或直接在卡片右侧输入框填写附近地铁站/商圈名称（如“高新中地铁站”“科技园”）点击「测距」（若当前为 HTTP 公网访问，浏览器会限制 GPS，直接输入地铁站/商圈测距最稳）。"
            "严禁编造“在小程序底部/微信授权弹窗”等不存在的位置。"
        )
    if amap_data:
        context_blocks.append(f"【高德地图 MCP 测距与实时天气结果】\n{amap_data}")
    if booking_guide_data:
        context_blocks.append(
            f"【已弹出官方小程序下单引导卡片（客服窗口不直接扣款下单）】已为客户预填好配置：{booking_guide_data['product_name']}，租期 {booking_guide_data['days']} 天（{booking_guide_data['tier_label']}），纯租金 ¥{booking_guide_data['rent_total']}（可选 15% 安心保 ¥{booking_guide_data['insurance_fee']}），推荐取还门店：{booking_guide_data['warehouse']}。"
            "请温和说明：为保障资金与隐私安全，实名认证、支付宝芝麻免押授权与支付需在官方小程序完成，请直接点击下方卡片复制配置前往「深域租机」官方小程序下单。"
        )
    if refund_confirm_data:
        if refund_confirm_data.get("already_refunded"):
            context_blocks.append(
                f"【退款核验结论】订单 {refund_confirm_data['order']['order_id']} 已经是「已退款」状态，无需重复提交申请，请温和告知客户并说明退款一般 1-3 个工作日原路到账。"
            )
        else:
            context_blocks.append(
                f"【已弹出交互式退款申请确认卡片（尚未建单）】系统已自动锁定上下文订单 {refund_confirm_data['order_id']}（{refund_confirm_data['product_name']}，实付 ¥{refund_confirm_data['amount_cny']:.0f}，当前状态：{refund_confirm_data['status']}）。"
                f"处理规则：{refund_confirm_data['rule_text']}。"
                "请用 2-3 句自然的话告知客户：已帮您调出该订单的退款申请确认卡片，请直接在下方选择退款原因并点击「确认提交退款申请」，点击后系统会自动为您生成退款工单并推进处理；**绝对不要再反问客户订单号！**"
            )
    if order_data:
        context_blocks.append(f"【订单查询结果】\n{order_data}")
    if queried_ticket or existing_order_tickets:
        live_tks = [queried_ticket] if queried_ticket else existing_order_tickets[:3]
        context_blocks.append(
            "【售后工单实时最新数据库状态（最高优先级：若与前文历史对话不一致，必须完全以以下最新状态 status_cn 与主管处理意见 resolution_note 为准，如已驳回请如实告知驳回原因！）】\n"
            + json.dumps(live_tks, ensure_ascii=False)
        )
    if shipment_data:
        context_blocks.append(f"【配送轨迹结果】\n{shipment_data}")
    if inventory_data:
        context_blocks.append(f"【门店实时库存结果】\n{inventory_data}")
    if ticket_data:
        context_blocks.append(f"【售后/团购工单结果】\n{ticket_data}")
    if handoff_data:
        context_blocks.append(f"【团购交付方案】\n{handoff_data}")
    days_m = _RENT_DAYS_RE.search(user_query)
    if sku and days_m and any(k in q_low for k in ["多少钱", "租金", "价格", "算一下", "费用", "报价", "安心保"]):
        days_n = max(1, min(60, int(days_m.group(1))))
        p_name, daily_p = _SKU_UNIT_PRICE.get(sku, (sku, 69.0))
        disc = 0.55 if days_n >= 15 else (0.72 if days_n >= 7 else (0.85 if days_n >= 3 else 1.0))
        disc_txt = "55折（月租档，免费送安心保+双程包邮）" if days_n >= 15 else ("72折（周租档，双程包邮）" if days_n >= 7 else ("85折（旅拍档，寄出包邮）" if days_n >= 3 else "标准日租价"))
        rent_total = round(daily_p * days_n * disc, 1)
        ins_fee = 0.0 if days_n >= 15 else min(199.0, max(19.0, round(rent_total * 0.15, 1)))
        context_blocks.append(
            f"【系统精确租金核算】机型：{p_name}（标准日租 ¥{daily_p:.0f}/天），租期 {days_n} 天，适用 {disc_txt}："
            f"纯租金 = ¥{rent_total:.0f}；若加购安心保(15%) = ¥{ins_fee:.0f}，合计 ¥{rent_total + ins_fee:.0f}（芝麻≥650全额免押，快递在途不计费）。"
        )
    if rag_confident and rag_hits:
        kb_text = "\n\n".join(f"{h['citation']}\n{h['parent_content'][:600]}" for h in rag_hits[:2])
        context_blocks.append(f"【深域租机知识库依据】\n{kb_text}")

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
        if ticket_data.get("requires_hitl"):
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
