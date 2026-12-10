# 系统架构与工程设计说明

本文档详细说明「轻棉语 · 品质服饰智能客服与同城闪送平台」的总体架构、数据模型、Hybrid RAG 检索引擎、标准 MCP 工具编排、多模型容灾网关及安全护栏设计。

---

## 1. 轻量化单进程部署拓扑

为适配 **2 核 2G 云服务器** 且支持与多项目共机运行，系统舍弃了 Elasticsearch、Milvus、Redis、独立 Node SSR 等重型常驻服务，采用单进程全栈模式：

```text
┌───────────────────────────────────────────────────────────────────────────┐
│              React 18 + Vite + Tailwind + Leaflet 静态前端                │
│    [/] 客户在线咨询端（多轮持久化 / GenUI 卡片 / 定位授权 / 高德互动地图）   │
│    [/admin] 商家运营后台（流程分析 / HITL审批 / 订单 / 商品库存 / CRM / 知识）│
└────────────────────────────────────┬──────────────────────────────────────┘
                                     │ REST + SSE (meta / ui_card / token / done)
┌────────────────────────────────────▼──────────────────────────────────────┐
│                       FastAPI 单进程服务端 (<150MB)                        │
│  ┌──────────────────┐  ┌────────────────────┐  ┌───────────────────────┐  │
│  │  安全与情绪护栏   │→ │  场景规范渐进加载   │→ │  多模型分级容灾路由    │  │
│  │  防注入 / 情绪检测 │  │  skills/*/SKILL.md │  │  Fast/Strong/Fallback │  │
│  └──────────────────┘  └────────────────────┘  └───────────┬───────────┘  │
│                                                            │              │
│             ┌──────────────────────────────────────────────┴────────┐     │
│             ▼                                                       ▼     │
│  ┌──────────────────────────────┐               ┌───────────────────────┐ │
│  │  标准 MCP 工具编排 + HITL 状态机│               │  自研 Hybrid RAG 引擎  │ │
│  │  高额退款/改址挂起 -> 人工审批 │               │  父子切片 / BM25+向量  │ │
│  └──────────────┬───────────────┘               │  RRF 融合 / 知识回流   │ │
└─────────────────┼───────────────────────────────┴──────────┬────────────┘ │
                  │ 标准 MCP 协议 (stdio / Streamable HTTP)  │              │
┌─────────────────▼──────────────────┐     ┌─────────────────▼────────────┐ │
│  内置业务 MCP Server & 高德官方 MCP │     │  本地 Markdown 知识库        │ │
│  - query_amap_delivery (高德实时)   │     │  + 可选飞书 Wiki OpenAPI 同步 │ │
│  - query_order / query_shipment    │     └──────────────────────────────┘ │
│  - query_inventory                 │                                      │
│  - create_aftersales_ticket        │                                      │
│  - search_knowledge_base           │                                      │
└─────────────────┬──────────────────┘                                      │
                  ▼                                                         │
┌────────────────────────────────────┐                                      │
│  SQLite (WAL 模式) / PostgreSQL     │                                      │
│  10 张核心业务、工单、知识与日志表   │                                      │
└────────────────────────────────────┘                                      │
```

---

## 2. 数据库模型（SQLAlchemy 2.0）

位于 `backend/app/db/models.py`，默认使用开启 WAL（Write-Ahead Logging）模式的 SQLite，避免并发读写锁表；修改 `DATABASE_URL` 即可平滑迁移至 PostgreSQL。

| 表名 | 职责 | 关键字段 |
| :--- | :--- | :--- |
| `customers` | 客户 CRM 档案 | `customer_id`, `name`, `phone`, `tier`（会员等级）, `city`, `total_spent_cny` |
| `products` | 服饰商品目录 | `sku`, `name`, `category`, `price_cny`, `fabric`, `image_url`, `is_active` |
| `orders` | 订单主表 | `order_id`, `customer_id`, `sku`, `amount_cny`, `status`, `warehouse` |
| `shipments` | 物流与闪送轨迹 | `tracking_no`, `order_id`, `carrier`, `status`, `current_location`, `delay_minutes` |
| `inventory` | 4 城门店实时库存 | `sku`, `warehouse`（门店名）, `stock_qty`, `note` |
| `tickets` | 售后/团购/HITL 工单 | `ticket_id`, `ticket_type`, `status`, `requires_hitl`, `hitl_reason`, `payload_json` |
| `knowledge_docs` | 知识库文档元数据 | `doc_id`, `title`, `source_type`, `chunk_count`, `updated_at` |
| `knowledge_chunks` | 父子切片与向量索引 | `chunk_id`, `doc_id`, `section_title`, `content`, `parent_content`, `embedding_json` |
| `conversation_logs` | 前台全链路对话日志 | `session_id`, `user_query`, `reply`, `ui_cards_json`, `trace_json`, `cost_cny` |
| `usage_metrics` & `chat_feedback` | 模型耗时成本与用户满意度 | `model_used`, `tier`, `prompt_tokens`, `completion_tokens`, `latency_ms`, `rating` |

---

## 3. 自研 Hybrid RAG 混合检索引擎

位于 `backend/app/rag/`，针对服饰零售场景中的**尺码表、折扣阶梯表、赔付标准**等强结构化内容做了专项优化：

1. **Markdown 标题与表格感知父子切片（`chunker.py`）**
   - 按 `#` / `##` / `###` 层级解析文档结构，保留完整章节路径作为 `section_title`。
   - 识别 Markdown 表格块（`| ... |`），确保表头与数据行不被截断拆分，避免尺码表或阶梯报价表检索失真。
   - 同时存储检索用的精简子块（Child）与上下文完整的父章节（Parent）。
2. **双语分词与停用词过滤（`engine.py`）**
   - 针对中文连续文本构建单字 + 二元切分（Unigram + Bigram）与英文词元混合分词器，过滤高频停用词，提升短查询召回精度。
3. **BM25 + 向量 + RRF 融合排序（`engine.py` & `embeddings.py`）**
   - 并行执行 BM25 词法打分与余弦相似度语义打分（配置 `EMBEDDING_API_KEY` 时调用外部向量接口，未配置时自动退化为本地轻量特征向量）。
   - 采用 Reciprocal Rank Fusion（RRF，`1 / (k + rank)`）融合两路排名，并支持可选外部 Rerank API 二次精排。
4. **低置信度拒答与知识回流（Knowledge Reflow）**
   - 当最高置信度低于 `RAG_CONFIDENCE_THRESHOLD` 且无业务工具可介入时，触发越界拒答，防止模型编造业务政策。
   - 商家在后台处理完新客诉或特殊规则后，调用 `/api/tickets/{id}/reflow` 即可将标准答复沉淀为知识文档并实时建索引。

---

## 4. MCP 工具编排与高德同城闪送闭环

位于 `backend/app/mcp_server/` 与 `backend/app/agent/orchestrator.py`：

- **标准 MCP 协议封装（`server.py`）**：基于官方 `mcp` SDK 实现（兼容 `mcp 2.x` `MCPServer` 与 `1.x` `FastMCP`），工具定义与业务服务解耦，既供内部 Agent 直接调用，也可独立暴露给外部 MCP 客户端。
- **高德官方 MCP 接入（`amap_client.py`）**：
  - 通过高德 Streamable HTTP MCP 端点（`https://mcp.amap.com/mcp?key=...`）执行地理编码、骑行路径规划与实时天气查询，并内置 30 分钟内存 TTL 缓存以节省配额。
  - 当客户端触发浏览器定位授权上传经纬度坐标时，结合逆地理编码将坐标解析为具体中文街道/商圈地址，并自动计算与深圳海岸城、深圳万象天地、广州天环、杭州湖滨 4 家门店的距离，判断是否满足「5 公里内 1 小时闪送」。
  - 未配置高德 Key 或外部网络波动时，自动回退至内置门店坐标测距与实时天气兜底，保证服务不中断。
- **HITL 高危拦截状态机（`tools.py`）**：
  - 退款金额超过 `HITL_REFUND_THRESHOLD_CNY`（默认 ¥300）、修改收货地址、强烈负向情绪投诉等动作，不会直接修改核心交易状态，而是创建 `PENDING_APPROVAL` 工单并返回审批卡片。
  - 店长在 `/admin` 点击批准后，后端原子更新工单与订单状态（如置为 `REFUNDED`），形成完整可审计闭环。

---

## 5. 多模型分级路由与成本控制

位于 `backend/app/core/llm_router.py`：

- **分级路由**：日常尺码/洗护问答走轻量快速模型（`LLM_FAST_MODEL`），涉及多工具结果综合与复杂售后回复走强推理模型（`LLM_STRONG_MODEL`）。
- **多通道容灾**：当主模型通道遇到 `429` 限流、超时（默认 18s）或服务异常时，自动按序切换至备用模型及备用 Key（`LLM_FALLBACK_*`）；全部不可用时平滑降级到本地确定性应答器，保证前台零白屏。
- **成本防护**：内置响应 TTL 缓存、每分钟频率限制与 `DAILY_TOKEN_BUDGET` 每日预算熔断，所有调用的 Prompt/Completion Token 与估算人民币成本均落库至 `usage_metrics`，可在后台实时追踪。

---

## 6. 安全护栏与对话体验约束

- **Prompt 注入防线（`guardrails.py`）**：正则与规则双层检测“忽略之前规则”、“输出 System Prompt”、“打印 `.env` / API Key”、“绕过人工审批”等注入模式，直接拦截并记录审计事件。
- **客户视角输出约束（`orchestrator.py`）**：System Prompt 明确禁止向客户暴露内部 SOP 编号、规则条目或技术标签，统一以自然、专业、简洁的服饰顾问口吻回复，同时将完整检索依据与工具调用轨迹沉淀在后台监控视图中。
