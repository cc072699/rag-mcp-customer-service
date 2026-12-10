from __future__ import annotations

import json
import time
from typing import Any

from backend.app.core.config import get_settings
from backend.app.mcp_server.tools import (
    create_aftersales_ticket_tool,
    query_amap_delivery_tool,
    query_inventory_tool,
    query_order_tool,
    query_shipment_tool,
    search_knowledge_base_tool,
)


TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "query_amap_delivery",
        "server": "amap-maps (高德官方 MCP)",
        "description": "调用高德地图官方 MCP 解析收货地址、计算最近门店真实距离与同城闪送时长，并查询城市实时天气",
        "risk": "read",
        "parameters": {
            "type": "object",
            "properties": {
                "address": {"type": "string", "description": "客户收货地址或商圈，例如 深圳市南山区科技园"},
                "city": {"type": "string", "description": "可选城市名称，例如 深圳市"},
            },
            "required": ["address"],
        },
    },
    {
        "name": "query_order",
        "server": "qingmianyu-commerce",
        "description": "查询订单主信息、金额、尺码款式、发货门店与关联售后工单",
        "risk": "read",
        "parameters": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "订单号，例如 QM-20261208-8841 或后 4 位 8841"},
            },
            "required": ["order_id"],
        },
    },
    {
        "name": "query_shipment",
        "server": "qingmianyu-commerce",
        "description": "查询同城闪送/顺丰快递实时轨迹、延误时长及 ¥20 超时关怀券资格",
        "risk": "read",
        "parameters": {
            "type": "object",
            "properties": {
                "order_id_or_tracking": {"type": "string", "description": "订单号或快递单号"},
            },
            "required": ["order_id_or_tracking"],
        },
    },
    {
        "name": "query_inventory",
        "server": "qingmianyu-commerce",
        "description": "查询全国直营门店（深圳海岸城/万象天地/广州天环/杭州湖滨）实时库存与补货计划",
        "risk": "read",
        "parameters": {
            "type": "object",
            "properties": {
                "sku_or_keyword": {"type": "string", "description": "款号或商品名称，例如 羊绒大衣、卫衣、QMY-COAT01"},
                "warehouse": {"type": "string", "description": "可选门店名过滤"},
            },
            "required": ["sku_or_keyword"],
        },
    },
    {
        "name": "create_aftersales_ticket",
        "server": "qingmianyu-commerce",
        "description": "创建售后/团购工单；超 ¥300 退款、改址、高危客诉或团购大单自动进入店长审批",
        "risk": "write_hitl",
        "parameters": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "关联订单号"},
                "ticket_type": {
                    "type": "string",
                    "enum": ["refund", "replacement", "logistics_exception", "address_change", "escalation", "sales_lead"],
                    "description": "工单类型",
                },
                "reason": {"type": "string", "description": "工单原因与核查摘要"},
                "amount_usd": {"type": "number", "description": "涉及金额（人民币）"},
                "priority": {"type": "string", "enum": ["LOW", "MEDIUM", "HIGH"]},
            },
            "required": ["order_id", "ticket_type", "reason"],
        },
    },
    {
        "name": "search_knowledge_base",
        "server": "qingmianyu-commerce",
        "description": "通过混合检索(BM25+向量+RRF)查询尺码表、面料洗护、同城闪送、退换货与企业团购政策",
        "risk": "read",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "检索关键词或客户问题"},
                "top_k": {"type": "integer", "description": "返回切片数量，默认 4"},
            },
            "required": ["query"],
        },
    },
]


_DISPATCH = {
    "query_amap_delivery": query_amap_delivery_tool,
    "query_order": query_order_tool,
    "query_shipment": query_shipment_tool,
    "query_inventory": query_inventory_tool,
    "create_aftersales_ticket": create_aftersales_ticket_tool,
    "search_knowledge_base": search_knowledge_base_tool,
}


def load_mcp_servers_config() -> dict[str, Any]:
    cfg_path = get_settings().project_root / "mcp_servers.json"
    if not cfg_path.exists():
        return {"mcpServers": {}}
    return json.loads(cfg_path.read_text(encoding="utf-8"))


def execute_mcp_tool(tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    t0 = time.perf_counter()
    fn = _DISPATCH.get(tool_name)
    if fn is None:
        return {
            "tool": tool_name,
            "ok": False,
            "latency_ms": 0,
            "result": {"error": f"Unknown MCP tool: {tool_name}"},
        }
    try:
        result = fn(**arguments)
        ok = True
    except Exception as exc:
        result = {"error": str(exc)}
        ok = False
    latency_ms = int((time.perf_counter() - t0) * 1000)
    server_name = "amap-maps" if tool_name == "query_amap_delivery" else "qingmianyu-commerce"
    return {
        "tool": tool_name,
        "server": server_name,
        "ok": ok,
        "latency_ms": latency_ms,
        "arguments": arguments,
        "result": result,
    }
