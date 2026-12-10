---
name: presales-inquiry
title: 企业团购大单接待与高意向交付
triggers: ["团购", "批发", "定制", "年会", "工服", "采购", "报价", "专票", "刺绣", "logo", "件"]
tools: ["query_inventory", "search_knowledge_base", "create_aftersales_ticket"]
risk_level: high
---

# 企业团购大单接待与高意向转人工 SOP

1. 收到企业年会、团队工服或 20 件以上批量采购询盘时，第一时间热情响应。
2. 调用 `query_inventory` 核实门店与中心仓现货数量，并结合《企业团购与大单定制政策》核算阶梯折扣（20件 88折 / 50件 82折 / 100件 75折）。
3. 自动提炼 4 项核心商机要素，调用 `create_aftersales_ticket`（类型 `sales_lead`）生成「4/4 高意向团购交付卡片」，一键转交大客户经理发送正式报价与免费样衣。
