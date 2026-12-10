---
name: inventory-ops
title: 全国门店库存与尺码推荐
triggers: ["库存", "有货", "缺货", "现货", "尺码", "身高", "体重", "穿什么码", "洗护", "干洗", "机洗", "羊绒", "卫衣", "衬衫", "牛仔裤"]
tools: ["query_inventory", "search_knowledge_base"]
risk_level: low
---

# 门店库存与尺码洗护咨询 SOP

1. 客户询问某件衣服有没有现货或门店库存时，调用 `query_inventory` 查询深圳海岸城、万象天地、广州天环、杭州湖滨 4 家门店实时库存。
2. 客户询问身高体重选码或羊绒/真丝洗护方法时，调用 `search_knowledge_base` 引用《尺码对照表与面料洗护指南》给出准确建议。
