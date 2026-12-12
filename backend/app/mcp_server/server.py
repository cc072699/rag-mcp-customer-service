"""Standard Model Context Protocol (MCP) Server for 深域租机业务.

Run via stdio (mountable in any standard MCP Client):
    python -m backend.app.mcp_server.server
"""

from __future__ import annotations

import json

try:
    from mcp.server.mcpserver import MCPServer as _MCPServerClass
except ImportError:
    from mcp.server.fastmcp import FastMCP as _MCPServerClass

from backend.app.mcp_server.tools import (
    create_aftersales_ticket_tool,
    query_amap_delivery_tool,
    query_inventory_tool,
    query_order_tool,
    query_shipment_tool,
    search_knowledge_base_tool,
)

mcp = _MCPServerClass("shenyu-rental")


@mcp.tool()
def query_amap_delivery(address: str, city: str = "") -> str:
    """调用高德官方 MCP 定位租客地址、测算最近门店真实距离与同城 2 小时闪送时长，并查询实时天气与拍摄建议。"""
    return json.dumps(query_amap_delivery_tool(address, city), ensure_ascii=False)


@mcp.tool()
def query_order(order_id: str) -> str:
    """查询深域租机订单详情（支持完整单号如 SY-20261210-8841 或后 4 位查询）。"""
    return json.dumps(query_order_tool(order_id), ensure_ascii=False)


@mcp.tool()
def query_shipment(order_id_or_tracking: str) -> str:
    """查询同城闪送或顺丰特快实时轨迹、延误时长及 ¥30 超时租机券赔付资格。"""
    return json.dumps(query_shipment_tool(order_id_or_tracking), ensure_ascii=False)


@mcp.tool()
def query_inventory(sku_or_keyword: str, warehouse: str = "") -> str:
    """查询全国直营取还门店（深圳海岸城/万象天地/广州天环/杭州湖滨）实时可租台数与档期。"""
    return json.dumps(query_inventory_tool(sku_or_keyword, warehouse), ensure_ascii=False)


@mcp.tool()
def create_aftersales_ticket(
    order_id: str,
    ticket_type: str,
    reason: str,
    amount_usd: float | None = None,
    priority: str = "MEDIUM",
) -> str:
    """创建售后、续租、定损或企业团租工单；超 ¥500 退租退款、改址、客诉升级或团租大单自动进入主管审批。"""
    return json.dumps(
        create_aftersales_ticket_tool(
            order_id=order_id,
            ticket_type=ticket_type,
            reason=reason,
            amount_usd=amount_usd,
            priority=priority,
        ),
        ensure_ascii=False,
    )


@mcp.tool()
def search_knowledge_base(query: str, top_k: int = 4) -> str:
    """使用混合检索(BM25 + 向量 + RRF)查询深域租机器材选型、租金免押、闪送验机、定损安心保与故障排查手册。"""
    return json.dumps(search_knowledge_base_tool(query=query, top_k=top_k), ensure_ascii=False)


if __name__ == "__main__":
    mcp.run(transport="stdio")
