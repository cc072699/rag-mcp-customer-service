from __future__ import annotations

from backend.app.db.seed import ensure_seeded
from backend.app.mcp_server.registry import execute_mcp_tool
from backend.app.mcp_server.tools import (
    create_aftersales_ticket_tool,
    query_amap_delivery_tool,
    query_inventory_tool,
    query_order_tool,
    query_shipment_tool,
)


def test_seed_and_query_order():
    ensure_seeded()
    res = query_order_tool("SY-20261210-8841")
    assert res["found"] is True
    assert res["order"]["sku"] == "SY-POCKET3"
    assert res["shipment_status"] == "CUSTOMS_DELAY"

    fuzzy = query_order_tool("8841")
    assert fuzzy["found"] is True
    assert fuzzy["order"]["order_id"] == "SY-20261210-8841"

    missing = query_order_tool("NON-EXISTENT-9999")
    assert missing["found"] is False


def test_query_amap_delivery_nearest_store():
    res = query_amap_delivery_tool("深圳市南山区科技园", "深圳市")
    assert res["distance_km"] > 0
    assert "深圳" in res["nearest_store"]["name"]
    assert res["weather"]["weather"]


def test_query_shipment_delay_compensation():
    res = query_shipment_tool("SY-20261210-8841")
    assert res["found"] is True
    ship = res["shipment"]
    assert ship["compensation_eligible"] is True
    assert len(ship["events"]) >= 3


def test_query_inventory_multi_store():
    res = query_inventory_tool("SY-POCKET3")
    assert res["found"] is True
    stores = {item["warehouse"]: item for item in res["items"]}
    assert stores["广州天环广场店"]["stock_status"] == "OUT_OF_STOCK"
    assert stores["深圳海岸城体验店"]["stock_status"] == "IN_STOCK"


def test_create_ticket_hitl_guardrail():
    # High amount refund (> ¥500) must require HITL approval
    high = create_aftersales_ticket_tool(
        order_id="SY-20261208-7720",
        ticket_type="refund",
        reason="索尼A7M4大额退租退款测试",
        amount_usd=780.0,
    )
    assert high["created"] is True
    assert high["ticket"]["requires_hitl"] is True
    assert high["ticket"]["status"] == "PENDING_APPROVAL"

    # Low amount standard refund (<= ¥500) auto-opens without HITL
    low = create_aftersales_ticket_tool(
        order_id="SY-20261209-6519",
        ticket_type="refund",
        reason="小额退租测试",
        amount_usd=201.0,
    )
    assert low["created"] is True
    assert low["ticket"]["requires_hitl"] is False
    assert low["ticket"]["status"] == "OPEN"

    # Address change always requires HITL
    addr = execute_mcp_tool(
        "create_aftersales_ticket",
        {"order_id": "SY-20261210-5902", "ticket_type": "address_change", "reason": "修改杭州收货地址到酒店前台"},
    )
    assert addr["ok"] is True
    assert addr["result"]["ticket"]["requires_hitl"] is True
