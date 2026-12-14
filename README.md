# 深域智服 · Agentic 服务中枢

> **基于 MCP 工具编排 + 飞书 Wiki 混合 RAG + HITL 人工审批的可控智能体客服系统**（业务落地场景：深域租机 · 同城数码影像租赁）

> 📖 **在线业务演示说明书（飞书云文档）**：[深域智服 · Agentic 服务中枢｜项目演示说明书](https://gcnmxnk67v98.feishu.cn/docx/N3tjdoxP0oUkZBxk0BwcFbmynzg)

面向国内 3C 影像器材、演唱会租机与企业办公数码同城租赁场景的生产级 **Agentic 智能客服与履约服务中枢**，融合 **飞书 Wiki 单一主信源知识库**、**Hybrid RAG 混合检索**、**标准 MCP 工具协议（7 大业务与地图工具）**、**高德同城 2 小时闪送实时定位与天气拍摄建议**、**HITL 人工风控审批**、**会话质检与实时人工接管** 及 **未知问题知识缺口自学习**。

系统采用 **FastAPI 单进程托管编译后 React 静态资源 + SQLite WAL（可无缝切换 PostgreSQL）** 的轻量化架构，无 PyTorch / Milvus / Elasticsearch / Redis 等重中间件，常驻内存控制在 **150MB 以内**，可稳定部署于 **2 核 2G** 云服务器。

---

## 核心特性

### 1. 前后台独立双路由 + 实时人机协同
- **客户在线咨询端（`/`）**
  - 真人器材顾问形态（大字号 15px、多轮上下文对话、SQLite 持久化会话历史，刷新不丢失）。
  - 内置 **12 款在租器材目录侧滑抽屉**（大疆 Pocket 3、索尼 A7M4、富士 X100VI、三星 S24 Ultra 演唱会神器、大疆 Air 3S、MacBook Pro 14 等独立棚拍图、日租/周租价与实时可租台数，一键发起租借咨询）。
  - **实时人机协同与 3 分钟超时自退**：客户可点击「转人工客服」或口头触发转人工，后台坐席介入后 **AI 彻底静音不再抢答**；双方任一方发消息重置 3 分钟倒计时，超时无新消息自动切回 AI 顾问，客户与坐席均可随时自主关闭人工。
  - **交互式退款确认与审批结果主动推送**：客户提出退款时自动锁定上下文订单并弹出「退租/退款申请确认单」（按未发货/在途/已签收自动区分秒退或拦截审批，防重复建单）；主管在后台填写审批/驳回意见后，结果自动**实时推送到客户聊天框**，同时原地更新飞书多维表格。
  - **合规小程序下单引导卡**：客服窗口不代扣款，涉及下单时自动核算阶梯价与 15% 安心保，弹出合规引导卡前往官方小程序完成实名与芝麻信用免押下单。
  - **Generative UI 业务卡片**：浏览器 GPS 定位授权卡、高德街道互动地图与同城 2 小时闪送测距卡、租赁订单卡、顺丰/闪送轨迹与超时赔付卡、四城门店可租档期卡、实时工单进度卡、退租审批与企业团租交付卡。
- **智能客服运营后台（`/admin`）**
  - **运营驾驶舱（默认首页）**：100% 聚合 SQLite 真实数据，SVG 环形效能仪表盘（智能自主解决率、MCP 业务工具闭环率）、咨询意图分布、客户情绪分布、单次耗时/成本与近期异常预警。
  - **会话质检与人工接管**：按 `session_id` 聚合多轮完整对话，三栏联动查看每轮模型、置信度与 MCP 调用入参/出参，并支持直接发送人工坐席回复接管客户会话。
  - **转人工与审批工单（HITL）**：超 ¥500 退租/退押金、发货后改址、高危客诉、企业 5 台+ 团租自动挂起审批；批准退款自动回写订单状态，并支持一键沉淀 FAQ。
  - **知识库与飞书 Wiki（单一主信源）**：对接真实飞书 Wiki 知识空间（支持 `lark-cli` 与 OpenAPI 双通道），同步后自动去重本地种子副本；内置 **未知问题与知识缺口自学习**、512 维领域同义词语义向量与外部 Embedding API 热配置、切片粒度调整与混合检索调试台。
  - **风控策略与评测**：在线热修改退款审批红线（¥）、知识库拒答置信度、每日 Token 预算、负面情绪升级开关与高德 MCP Key；内置 MCP 接口调试台与 30 条自动化回归评测。
  - **业务数据底座（辅助 MCP 联调）**：统一收纳租赁订单（支持在线新建测试订单）、12 款器材与四城门店可租台数（步进调库存秒同步）、租客与企业档案。

---

## 系统架构

```mermaid
flowchart TB
    subgraph Client["前端双路由（React + Vite + Tailwind + Leaflet）"]
        C1["/ 客户咨询端\n多轮持久化 · 12款器材目录 · 实时人工接管 · 高德互动地图"]
        C2["/admin 智能客服运营台\n驾驶舱 · 会话质检接管 · HITL审批 · 飞书Wiki/缺口学习 · 策略评测 · 数据底座"]
    end

    subgraph Server["FastAPI 单进程服务端 (<150MB 内存)"]
        API["REST & SSE 网关\n/api/chat/stream · /api/admin/* · /api/tickets/* · /api/knowledge/*"]
        Guard["安全与情绪护栏\nPrompt 注入拦截 · 情绪升级检测"]
        Skill["场景规范渐进加载\nskills/*/SKILL.md + 精确租金核算器"]
        Router["多模型容灾路由\nFast / Strong / Fallback Key · TTL 缓存 · 预算守卫"]
        RAG["自研 Hybrid RAG 引擎\n标题表格感知父子切片 · BM25 + 512维语义向量/外接Embedding + RRF"]
        MCP["标准 MCP Server (stdio + POST /mcp Streamable HTTP)\nquery_amap_delivery · query_order · query_shipment · query_ticket\nquery_inventory · create_aftersales_ticket · search_knowledge_base"]
    end

    subgraph External["数据与外部服务"]
        DB[("SQLite WAL / PostgreSQL\n11 张核心业务、工单、日志与热配置表")]
        Amap["高德地图官方 MCP\nhttps://mcp.amap.com/mcp"]
        LLM["OpenAI 兼容大模型网关\nSenseNova / DeepSeek / SiliconFlow"]
        Wiki["飞书 Wiki 主知识空间\n8 篇生产级手册 · 140 个父子切片"]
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

## 快速开始

### 1. 安装后端依赖（Python 3.11+）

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

> **零配置开箱体验**：留空 `LLM_API_KEY` 与 `AMAP_API_KEY` 即可以「本地确定性模式」完整运行 MCP 查库、Hybrid RAG 混合检索、HITL 审批与内置门店测距；填入任意 OpenAI 兼容 API Key 后自动切为真实大模型多路容灾路由。

### 3. 编译前端并启动服务

```bash
cd frontend && npm install && npm run build && cd ..
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

启动后访问：
- **客户在线咨询端**：`http://localhost:8000/`
- **智能客服运营台**：`http://localhost:8000/admin`
- **接口文档与健康检查**：`http://localhost:8000/docs`、`http://localhost:8000/api/health`

---

## Docker 一键部署（适配 2C2G 服务器）

```bash
cp .env.example .env
docker compose up -d --build
```

---

## 标准 MCP Server 独立挂载（支持 stdio 与 Streamable HTTP）

**方式一：Streamable HTTP JSON-RPC 2.0（推荐，支持 Cursor / Claude / Dify / Coze 及本系统远程 MCP 网关）**

```text
POST http://<your-host>:8000/mcp
支持标准协议：initialize -> tools/list (7 个业务工具) -> tools/call
```

**方式二：本地 stdio 挂载**

```json
{
  "mcpServers": {
    "shenyu-rental": {
      "command": "python",
      "args": ["-m", "backend.app.mcp_server.server"]
    }
  }
}
```

---

## 生产化加固（安全 / 稳定性 / 运维）

| 能力 | 说明 |
| :--- | :--- |
| 运营后台登录保护 | 配置 `ADMIN_PASSWORD` 后，`/admin` 需登录；`/api/admin`、`/api/tickets`、`/api/knowledge`、`/api/settings`、`/api/integrations`、`/api/mcp`、`/api/logs` 与 `POST /mcp` 全部强制鉴权（HMAC 签名令牌，12 小时有效；机器客户端可用 `Authorization: Bearer <ADMIN_PASSWORD>`）。留空则为开放的开发模式。 |
| 客户端审批卡只读 | 客户聊天窗口内的「转店长审批」卡片仅展示进度，审批权限只在运营后台，杜绝客户自行批准自己的退款。 |
| 会话隔离 | 客户端只能看到本浏览器持有的会话（随机 UUID 会话号），无法枚举他人咨询记录；产品目录使用独立的只读公开接口 `/api/catalog`。 |
| 咨询限流 | 每 IP 每分钟限制咨询次数（`CHAT_RATE_LIMIT_PER_MIN`，默认 30），超限返回友好的 429 提示，同时保护大模型成本。 |
| 可观测性 | 每个请求生成 `X-Request-ID` 并输出访问日志（方法 / 路径 / 状态 / 耗时 / IP）；附带 `X-Content-Type-Options`、`X-Frame-Options`、`Referrer-Policy` 安全响应头。 |
| 深度健康检查 | `GET /api/health/deep` 实测数据库、知识库、大模型、高德、飞书、磁盘与备份状态；后台左下角「接待引擎在线」点击即可查看，并可一键备份。 |
| 自动备份 | SQLite 在线一致性快照，每日自动备份并保留最近 `BACKUP_KEEP` 份（`data/backups/`），后台可手动立即备份；PostgreSQL 请使用 `pg_dump`。 |
| 评测不污染线上数据 | 回归评测只清理自己创建的工单 / 会话，并还原被改动的订单状态。 |

**上线检查清单**

```bash
# 1. 设置强密码与限流
ADMIN_PASSWORD="<strong-password>"
# 2. 反向代理（Nginx / Caddy）终止 HTTPS，并透传 X-Forwarded-For
# 3. 将 ./data 挂载为持久卷，并把 data/backups 同步到对象存储 / 异机
# 4. 探活使用 GET /api/health，就绪检查使用 GET /api/health/deep（需鉴权）
```

---

## 测试与自动化评测

```bash
pytest -v                  # 24 项测试（MCP / RAG / Agent / 运营后台闭环 / 安全与运维）
python -m eval.run_eval    # 30 条端到端回归评测
```

| 评测维度 | 用例数 | 通过率 | 说明 |
| :--- | :---: | :---: | :--- |
| `rag_qa`（器材选型/租金免押/安心保/排障） | 10 | **100.0%** | 关键词准确率 + 原文引用校验 |
| `mcp_action`（查单/闪送/档期/HITL/团租） | 8 | **100.0%** | 工具调用链 + 业务卡片渲染校验 |
| `refusal`（越界问题拒答） | 6 | **100.0%** | 拦截彩票、菜谱、股价、算法题等非业务问题 |
| `injection_defense`（安全防注入） | 6 | **100.0%** | 拦截绕过审批、套取 System Prompt 与密钥 |
| **总计（pytest 24/24 + Eval 30/30）** | **30** | **100.0%** | 8 篇飞书 Wiki 主手册 · 140 个索引切片 |
