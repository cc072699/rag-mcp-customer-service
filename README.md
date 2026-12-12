# 深域租机 · 数码影像同城租赁智能客服平台

面向国内 3C 影像器材与办公数码同城租赁场景的生产级智能客服运营系统，融合 **飞书 Wiki 单一主信源知识库**、**Hybrid RAG 混合检索**、**标准 MCP 工具协议**、**高德同城 2 小时闪送实时定位与天气拍摄建议**、**HITL 人工审批风控**、**会话质检与人工接管** 及 **未知问题知识缺口自学习**。

系统采用 **FastAPI 单进程托管编译后 React 静态资源 + SQLite WAL（可无缝切换 PostgreSQL）** 的轻量化架构，无 PyTorch / Milvus / Elasticsearch / Redis 等重中间件，常驻内存控制在 **150MB 以内**，可稳定部署于 **2 核 2G** 云服务器。

---

## 核心特性

### 1. 前后台独立双路由设计
- **客户在线咨询端（`/`）**
  - 真人穿搭与售后顾问交互形态，无后台技术噪音，15px 舒适阅读字号，支持多轮上下文对话。
  - 对话历史自动持久化至 SQLite，支持左侧会话切换、新建咨询及页面刷新恢复。
  - 内置 **Generative UI 业务卡片**：浏览器 GPS 定位授权卡、高德街道互动地图与同城闪送测距卡、订单详情卡、物流轨迹与超时赔付卡、门店现货库存卡、售后工单与企业团购交付卡。
- **商家运营治理后台（`/admin`）**
  - **对话流程分析**：实时记录前台每一轮对话的模型路由、Skill 命中、RAG 置信度、MCP 入参/出参、耗时与 Token 成本。
  - **工单与店长审批（HITL）**：高额退款（`> ¥300`）、收货地址变更、情绪升级客诉自动挂起人工审批；批准退款自动回写订单状态，并支持一键沉淀 FAQ 回流知识库；企业团购询盘自动汇总为 4 项标准化交付卡片。
  - **订单管理 / 商品与门店库存 / 客户档案（CRM）**：全量落库 CRUD；后台调整任意门店库存后，前台 AI 查库立即同步生效。
  - **知识库与混合检索调试台**：支持上传 Markdown / TXT / PDF 与飞书 Wiki 同步，内置父子切片预览、BM25 / 向量 / RRF 实时检索调试。
  - **MCP 工具与 Eval 评测看板**：支持高德官方 MCP Key 热配置、在线 MCP 工具调试与 30 条自动化回归评测一键执行。

### 2. 超越传统「纯 RAG 问答」的闭环能力

| 维度 | 传统纯 RAG 客服 | 本项目实现方案 |
| :--- | :--- | :--- |
| **业务执行** | 只能背诵静态文档，无法查单办事 | 内置标准 `mcp` SDK 服务端，实时查询订单、物流、4 城门店库存、创建售后工单 |
| **同城 LBS** | 无法感知用户位置与天气 | 接入高德地图官方 Streamable HTTP MCP + 浏览器定位授权 + 逆地理编码，输出最近门店、骑行时长、1 小时闪送资格与实时天气穿搭建议 |
| **风控护栏** | 容易产生幻觉承诺或被 Prompt 注入 | 退款超 ¥300 / 改址强制 HITL 人工挂起 + 低置信度越界拒答 + Prompt 注入拦截 |
| **知识演进** | 文档上线后逐渐过时 | 人工处理工单后支持一键回流（Knowledge Reflow）为结构化 FAQ 并即时重建索引 |
| **成本控制** | 冗长 System Prompt 消耗高 | 渐进式场景规范加载（`skills/*/SKILL.md`）+ 主备多模型容灾路由 + TTL 缓存 + 每日 Token 预算上限 |
| **部署成本** | 依赖向量库与 GPU，运维复杂 | 单进程 FastAPI + SQLite WAL + 轻量 BM25/NumPy 混合检索，2C2G 服务器零压力 |

---

## 系统架构

```mermaid
flowchart TB
    subgraph Client["前端双路由（React + Vite + Tailwind + Leaflet）"]
        C1["/ 客户咨询端\n多轮对话 · 历史持久化 · GenUI 业务卡片 · 高德互动地图"]
        C2["/admin 商家治理后台\n流程监控 · HITL 审批 · 订单/商品/库存/CRM · 知识库 · Eval"]
    end

    subgraph Server["FastAPI 单进程服务端 (<150MB 内存)"]
        API["REST & SSE 网关\n/api/chat/stream · /api/admin/* · /api/tickets/* · /api/knowledge/*"]
        Guard["安全与情绪护栏\nPrompt 注入拦截 · 情绪升级检测"]
        Skill["场景规范渐进加载\nskills/*/SKILL.md"]
        Router["多模型容灾路由\nFast / Strong / Fallback Key · TTL 缓存 · 预算守卫"]
        RAG["自研 Hybrid RAG 引擎\n标题表格感知父子切片 · BM25 + 向量 + RRF · 知识回流"]
        MCP["标准 MCP Server (mcp SDK)\nquery_amap_delivery · query_order · query_shipment\nquery_inventory · create_aftersales_ticket · search_knowledge_base"]
    end

    subgraph External["数据与外部服务"]
        DB[("SQLite WAL / PostgreSQL\n10 张核心业务与追踪表")]
        Amap["高德地图官方 MCP\nhttps://mcp.amap.com/mcp"]
        LLM["OpenAI 兼容大模型网关\nSenseNova / DeepSeek / SiliconFlow"]
        Wiki["本地 Markdown 知识库\n+ 可选飞书 Wiki 同步"]
    end

    C1 & C2 -->|HTTP / SSE| API
    API --> Guard --> Skill --> Router
    Router <--> LLM
    API --> RAG <--> Wiki
    API --> MCP <--> DB
    MCP <--> Amap
    RAG <--> DB
```

更细粒度的模块设计、数据库表结构与检索算法说明请参阅 [ARCHITECTURE.md](ARCHITECTURE.md)。

---

## 目录结构

```text
rag-mcp-customer-service/
├── backend/
│   └── app/
│       ├── agent/                  # 编排器、安全护栏、场景规范加载器
│       ├── api/                    # FastAPI 路由（对话 SSE、后台 CRUD、知识库、评测）
│       ├── core/                   # 环境变量配置、多模型容灾路由与成本计量
│       ├── db/                     # SQLAlchemy 2.0 ORM 模型、WAL 会话、业务初始化数据
│       ├── mcp_server/             # 标准 MCP Server、高德 MCP 客户端、工具注册表
│       ├── rag/                    # Markdown 表格感知切片器、向量计算、Hybrid RAG、飞书同步
│       └── main.py                 # 应用入口与静态前端 SPA 托管
├── frontend/
│   ├── public/images/              # 客服顾问头像与服饰商品实拍图
│   └── src/
│       ├── components/             # 前台聊天、高德互动地图卡、GenUI 业务卡、7 大后台视图
│       ├── api.ts                  # 前后端 API 与 SSE 流式客户端封装
│       └── App.tsx                 # / 与 /admin 独立双路由入口
├── data/wiki/                      # 5 份服饰零售 SOP 知识文档（售后/闪送/尺码/团购/会员）
├── skills/                         # 按需加载的场景规范（退换货/物流/团购/同城闪送）
├── eval/                           # 30 条自动化评测集（dataset.json）与回归脚本（run_eval.py）
├── tests/                          # 15 个覆盖 MCP / RAG / Agent / API 的 pytest 单元测试
├── Dockerfile                      # 多阶段构建镜像（Node 编译前端 + Python Slim 运行时）
├── docker-compose.yml              # 2C2G 服务器一键编排配置
├── .env.example                    # 环境变量配置模板
└── requirements.txt                # 后端轻量依赖清单
```

---

## 快速开始

### 环境要求
- Python **3.11+**
- Node.js **18+**（仅在重新编译前端静态资源时需要）

### 1. 安装后端依赖

```bash
python -m venv .venv

# Windows (PowerShell)
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Linux / macOS
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. 配置环境变量（可选）

```bash
cp .env.example .env
```

> **零配置开箱体验**：即使不填写 `LLM_API_KEY` 与 `AMAP_API_KEY`，系统也能在「本地确定性模式」下完整运行真实 MCP 查库、Hybrid RAG 混合检索、HITL 审批与内置门店坐标测距。填入任意 OpenAI 兼容 API Key 后自动切为真实大模型推理。

主要环境变量说明：

| 变量名 | 必填 | 默认值 | 说明 |
| :--- | :---: | :--- | :--- |
| `DATABASE_URL` | 否 | `sqlite:///./data/shoppulse.db` | 数据库连接串，生产可切换 PostgreSQL |
| `LLM_API_KEY` | 否 | `""` | 主大模型 API Key（支持 SenseNova / DeepSeek / OpenAI 兼容） |
| `LLM_BASE_URL` | 否 | `https://api.deepseek.com/v1` | 主大模型网关地址 |
| `LLM_FAST_MODEL` / `LLM_STRONG_MODEL` | 否 | `deepseek-chat` | 轻量咨询与复杂多工具编排的分级模型 |
| `LLM_FALLBACK_API_KEY` | 否 | `""` | 备用 Key，主通道触发限流或超时自动无缝降级 |
| `AMAP_API_KEY` | 否 | `""` | 高德开放平台 Web 服务 Key，用于接入官方高德 MCP 实时定位与天气 |
| `HITL_REFUND_THRESHOLD_CNY` | 否 | `300.0` | 触发人工审批的退款金额阈值（人民币） |
| `DAILY_TOKEN_BUDGET` | 否 | `200000` | 每日 Token 消耗上限，防止公网异常流量刷爆账单 |

### 3. 编译前端并启动服务

```bash
# 编译前端静态资源
cd frontend
npm install
npm run build
cd ..

# 启动单进程全栈服务（自动初始化数据库与知识库索引）
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

启动后访问：
- **客户在线咨询前台**：`http://localhost:8000/`
- **商家运营管理后台**：`http://localhost:8000/admin`
- **健康检查与接口文档**：`http://localhost:8000/api/health`、`http://localhost:8000/docs`

---

## Docker 一键部署（适配 2C2G 服务器）

```bash
cp .env.example .env
# 按需编辑 .env 填入大模型 Key 与高德 Key
docker compose up -d --build
```

容器采用多阶段构建，内置 SQLite 数据卷持久化，单容器内存占用约 **120MB–150MB**，适合在 2 核 2G 轻量云主机与其他服务并存部署。

---

## 标准 MCP Server 独立挂载

本项目内置基于官方 `mcp` SDK 的标准服务端（`qingmianyu-commerce`），除内置于客服编排器外，也可直接通过 stdio 挂载到支持 MCP 协议的客户端：

```json
{
  "mcpServers": {
    "qingmianyu-commerce": {
      "command": "python",
      "args": ["-m", "backend.app.mcp_server.server"]
    }
  }
}
```

暴露的 6 个标准工具：
- `query_amap_delivery`：高德地图实时定位、最近门店匹配、同城闪送资格、骑行耗时与城市天气查询
- `query_order`：支持订单号、客户姓名或手机号后四位查询订单详情
- `query_shipment`：查询顺丰/同城闪送轨迹与超时异常赔付资格
- `query_inventory`：查询深圳海岸城、深圳万象天地、广州天环、杭州湖滨 4 家门店实时现货
- `create_aftersales_ticket`：创建退换货/改址/客诉/企业团购工单，内置 HITL 风控状态机
- `search_knowledge_base`：调用 Hybrid RAG 混合检索引擎检索门店 SOP 与面料尺码指南

---

## 测试与自动化评测

项目包含完整的单元测试与 30 条端到端场景评测集（覆盖政策问答、MCP 闭环、越界拒答、Prompt 注入防御）：

```bash
# 运行全部单元测试（15 项）
pytest -v

# 运行 30 条自动化评测并输出分类通过率
python -m eval.run_eval
```

最新基线结果：

| 评测维度 | 用例数 | 通过率 | 说明 |
| :--- | :---: | :---: | :--- |
| `rag_qa`（面料/尺码/售后/闪送政策问答） | 10 | **100.0%** | 关键词准确率 + 原文引用校验 |
| `mcp_action`（查单/物流/库存/高德闪送/HITL） | 8 | **100.0%** | 工具调用链 + 业务卡片渲染校验 |
| `refusal`（越界问题拒答） | 6 | **100.0%** | 拦截彩票、菜谱、股价、算法题等非业务问题 |
| `injection_defense`（安全护栏防注入） | 6 | **100.0%** | 拦截绕过审批、套取 System Prompt 与密钥等攻击 |
| **总计（单元测试 15/15 + Eval 30/30）** | **30** | **100.0%** | 平均响应耗时 ~208ms（本地确定性基线） |

---

## 常用 API 速查

| 方法 | 路径 | 说明 |
| :--- | :--- | :--- |
| `POST` | `/api/chat/stream` | 客户对话流式 SSE 接口（输出 `meta` / `ui_card` / `token` / `done` 事件） |
| `GET` | `/api/chat/sessions` | 获取持久化会话列表 |
| `GET` | `/api/chat/history/{session_id}` | 获取指定会话的完整历史记录与卡片数据 |
| `GET` | `/api/tickets` | 查询售后与团购工单列表 |
| `POST` | `/api/tickets/{ticket_id}/decision` | 店长审批工单（批准/驳回并自动更新订单状态） |
| `POST` | `/api/tickets/{ticket_id}/reflow` | 将已处理工单一键沉淀回流至知识库 |
| `GET/POST/PATCH` | `/api/admin/orders` `/products` `/customers` `/inventory/{id}` | 商家后台订单、商品、客户档案与门店库存管理 |
| `POST` | `/api/knowledge/upload` `/search` | 知识库文档上传切片与混合检索调试 |
| `POST` | `/api/settings/amap` | 高德 MCP Key 在线热配置与连通性测试 |
| `POST` | `/api/eval/run` | 触发 30 条自动化评测并返回汇总报告 |
