# 系统架构与工程设计说明（深域租机）

本文档说明「深域租机 · 数码影像同城租赁智能客服平台」的单进程拓扑、数据模型、飞书 Wiki 单一主信源 Hybrid RAG、标准 MCP 工具编排、人机协同接管及运行时风控策略设计。

---

## 1. 轻量化单进程部署拓扑（2C2G 友好）

舍弃 Elasticsearch、Milvus、Redis 与独立 Node SSR 等重型中间件，FastAPI 单进程托管编译后的静态前端（并强制 `index.html` 禁用缓存避免旧包滞留），常驻内存 < 150MB。

```text
React 18 + Vite + Tailwind + Leaflet (/, /admin)
        │ REST + SSE (meta / ui_card / token / done) + 4s 人工接管同步
        ▼
FastAPI 单进程应用服务端
  ├── 安全与情绪护栏 (guardrails.py)
  ├── 渐进式场景规则 (skills/*.md) + 确定性租金核算器 (orchestrator.py)
  ├── 多模型分级容灾路由 (llm_router.py: Fast / Strong / Fallback / TTL缓存 / 预算熔断)
  ├── 标准 MCP Server (shenyu-rental) + 高德官方 Streamable HTTP MCP (amap_client.py)
  └── Hybrid RAG 引擎 (父子表格切片 / BM25 + 512维语义向量或外接Embedding / RRF / 飞书Wiki单一信源同步)
        │
        ▼
SQLite (WAL 模式，可平滑切换 PostgreSQL) — 11 张核心表
```

---

## 2. 数据库模型（SQLAlchemy 2.0）

位于 `backend/app/db/models.py`：

| 表名 | 职责 |
| :--- | :--- |
| `customers` | 租客与企业客户档案（会员等级、芝麻分免押资质、累计消费、常用地址） |
| `products` | 12 款在租 3C 器材目录（SKU、日租价、周租日均价、标配清单、实拍图） |
| `orders` | 租赁订单主表（支持后台新建测试单与状态同步） |
| `shipments` | 同城闪送与顺丰特快物流轨迹、延误时长与超时赔付状态 |
| `inventory` | 深圳海岸城、深圳万象天地、广州天环、杭州湖滨 4 城实时可租档期 |
| `tickets` | 退租审批、改址拦截、漏发补发、定损复核与企业团租交付工单 |
| `knowledge_docs` / `knowledge_chunks` | 飞书 Wiki 主知识文档、父子切片与向量索引 |
| `conversation_logs` | 前台全链路多轮对话记录（含人工坐席接管消息、卡片与 Trace） |
| `usage_metrics` / `chat_feedback` | 模型耗时、Token 成本与客户点赞/点踩反馈（驱动知识缺口发现） |
| `system_settings` | 运行时热配置表（退款审批红线、RAG 拒答置信度、每日预算、情绪升级开关） |

---

## 3. 飞书 Wiki 单一主信源与 Hybrid RAG

1. **单一主信源治理（`feishu_sync.py`）**：支持本机 `lark-cli`（`--as user`）与飞书 OpenAPI 双通道同步云端 Wiki 空间，自动将 DocxXML 转为保留标题与表格的 Markdown；同步成功后自动清除本地种子副本，杜绝双源重复污染 Top-K 召回。
2. **表格完整保留父子切片（`chunker.py`）**：严格保持 Markdown 表格（器材参数表、阶梯租金表、定损价目表）完整不截断，支持在后台在线调节切片长度并一键重建索引。
3. **双轨向量化（`embeddings.py`）**：默认内置零依赖 512 维 3C 租赁领域同义词增强语义向量（`local:domain-synonym-512`），并在后台提供 OpenAI 兼容外部 Embedding API（如硅基流动 `BAAI/bge-m3`）热配置与全库重算。
4. **知识缺口自学习（`routes.py`）**：自动汇总客户点踩记录与低置信度拒答提问，运营补录标准答案后立即写入索引并消除缺口。

---

## 4. MCP 工具闭环、高德天气联动与运行时风控

- **高德官方 MCP（`amap_client.py`）**：结合浏览器 GPS 授权与逆地理编码输出真实中文街道地址、最近门店距离、2 小时闪送资格，并联动实时天气输出防震防水袋、低温电池续航与无人机风速建议（内置 30 分钟缓存）。
- **HITL 人工审批状态机（`tools.py` & `policy.py`）**：退款/退押金金额超过运行时策略阈值（默认 ¥500）、发货后改址、高危客诉或企业 5 台+ 团租自动挂起为 `PENDING_APPROVAL`，主管在 `/admin` 批准后原子回写订单状态。
- **实时人工接管（`FlowMonitorView.tsx` & `ChatWorkbench.tsx`）**：主管在后台会话质检页直接回复客户，消息落库为 `model_used="人工客服坐席"`，客户前台 4 秒内自动同步渲染人工坐席气泡。
