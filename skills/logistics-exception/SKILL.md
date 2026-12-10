---
name: logistics-exception
title: 同城闪送地图规划与配送异常处置
triggers: ["同城", "闪送", "自提", "门店", "附近", "物流", "快递", "还没到", "超时", "天气", "冷不冷", "下雨", "多久送到", "深圳", "广州", "杭州", "南山", "科技园", "福田", "天河", "西湖"]
tools: ["query_amap_delivery", "query_order", "query_shipment", "query_inventory", "search_knowledge_base"]
risk_level: low
---

# 同城闪送地图测距与配送异常 SOP

1. 当客户询问同城闪送、附近门店自提、送达时间或当地天气穿搭建议时，优先调用 `query_amap_delivery`（高德地图官方 MCP）获取真实距离、骑行时长、最近门店与实时天气。
2. 当客户提供订单号查询物流进度时，调用 `query_order` 和 `query_shipment`；若同城闪送超时 ≥ 30 分钟，主动致歉并告知可领取 ¥20 无门槛关怀券。
3. 回复中自然给出最近门店距离、预计送达分钟数、天气穿搭贴士及政策出处。
