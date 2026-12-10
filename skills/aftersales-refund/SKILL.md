---
name: aftersales-refund
title: 7天退换货与超300元退款风控审批
triggers: ["退款", "退货", "换货", "换尺码", "退钱", "偏大", "偏小", "质量问题", "投诉", "差评", "12315", "改地址", "修改地址"]
tools: ["query_order", "query_shipment", "search_knowledge_base", "create_aftersales_ticket"]
risk_level: high
---

# 退换货与大额退款风控 SOP

1. 先调用 `query_order` 核实订单金额、商品款式尺码与签收时间。
2. 调用 `search_knowledge_base` 核对《7天无理由退换货与退款审批规则》。
3. 风控红线：单笔退款 > ¥300 元、发货后修改收货地址、或高危情绪客诉，必须挂起并生成店长人工审批单（PENDING_APPROVAL），严禁直接宣称已退款。
4. 金额 ≤ ¥300 元且在 7 天内的常规退换/换尺码，直接自动创建标准工单并安排顺丰上门取件。
