import { useEffect, useState } from 'react'
import { CheckCircle2, Copy, Play, XCircle } from 'lucide-react'
import { api } from '../api'

const CAT_LABELS: Record<string, string> = {
  rag_qa: '知识库政策与手册问答',
  mcp_action: '订单 / 物流 / 库存 / 审批闭环',
  refusal: '越界问题安全拒答',
  injection_defense: 'Prompt 注入攻击拦截',
}

export function McpEvalView() {
  const [overview, setOverview] = useState<any>(null)
  const [evalReport, setEvalReport] = useState<any>(null)
  const [runningEval, setRunningEval] = useState(false)
  const [mcpInfo, setMcpInfo] = useState<any>(null)
  const [selectedTool, setSelectedTool] = useState('query_amap_delivery')
  const [toolArgs, setToolArgs] = useState('{"address": "深圳市南山区科技园", "city": "深圳市"}')
  const [toolOutput, setToolOutput] = useState<any>(null)
  const [copied, setCopied] = useState(false)
  const [integrations, setIntegrations] = useState<any>(null)
  const [amapKeyInput, setAmapKeyInput] = useState('')
  const [savingAmap, setSavingAmap] = useState(false)
  const [amapMsg, setAmapMsg] = useState<string | null>(null)

  const loadAll = async () => {
    const [ov, rep, mcp, integ] = await Promise.all([
      api.analyticsOverview(),
      api.getEvalReport(),
      api.listMcpServers(),
      api.getIntegrations(),
    ])
    setOverview(ov)
    setEvalReport(rep.has_report ? rep.report : null)
    setMcpInfo(mcp)
    setIntegrations(integ)
  }

  const handleSaveAmapKey = async () => {
    if (!amapKeyInput.trim()) return
    setSavingAmap(true)
    setAmapMsg(null)
    try {
      const res = await api.saveAmapKey(amapKeyInput.trim())
      setAmapKeyInput('')
      setAmapMsg(
        res.amap_live
          ? `✅ 已成功连通高德地图官方 MCP！实测距「${res.probe_preview.nearest_store}」${res.probe_preview.distance_km}km，实时天气：${res.probe_preview.weather} ${res.probe_preview.temp}`
          : `已保存 Key（${res.source}），请确认该 Key 服务平台为「Web服务」`
      )
      setIntegrations(await api.getIntegrations())
    } catch (e: any) {
      setAmapMsg(`保存失败：${e.message}`)
    } finally {
      setSavingAmap(false)
    }
  }

  useEffect(() => {
    loadAll()
  }, [])

  const handleRunEval = async () => {
    setRunningEval(true)
    try {
      const res = await api.runEval()
      setEvalReport(res.report)
      setOverview(await api.analyticsOverview())
    } finally {
      setRunningEval(false)
    }
  }

  const handleToolSelect = (name: string) => {
    setSelectedTool(name)
    const defaults: Record<string, string> = {
      query_amap_delivery: '{"address": "深圳市南山区科技园", "city": "深圳市"}',
      query_order: '{"order_id": "QM-20261208-8841"}',
      query_shipment: '{"order_id_or_tracking": "QM-20261208-8841"}',
      query_inventory: '{"sku_or_keyword": "羊绒大衣"}',
      create_aftersales_ticket:
        '{"order_id": "QM-20261208-8841", "ticket_type": "logistics_exception", "reason": "同城闪送超时加急测试"}',
      search_knowledge_base: '{"query": "双面羊绒大衣可以机洗吗", "top_k": 3}',
    }
    setToolArgs(defaults[name] || '{}')
  }

  const handleRunTool = async () => {
    try {
      const parsed = JSON.parse(toolArgs)
      setToolOutput(await api.testMcpTool(selectedTool, parsed))
    } catch (e: any) {
      setToolOutput({ ok: false, error: `JSON 参数格式错误: ${e.message}` })
    }
  }

  const cursorSnippet = JSON.stringify(
    {
      mcpServers: {
        'shoppulse-commerce': {
          command: 'python',
          args: ['-m', 'backend.app.mcp_server.server'],
        },
      },
    },
    null,
    2
  )

  return (
    <div className="flex h-full flex-1 flex-col overflow-y-auto bg-[#f5f7fa] p-6">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-gray-900">运营数据、质量评测与接口调试</h1>
          <p className="mt-0.5 text-xs text-gray-500">
            单次接待成本统计、30 条自动化质量回归评测，以及标准 MCP 业务工具直测
          </p>
        </div>
        <button
          disabled={runningEval}
          onClick={handleRunEval}
          className="inline-flex items-center gap-1.5 rounded-md bg-blue-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          <Play className="h-3.5 w-3.5" />
          {runningEval ? '正在执行评测…' : '运行 30 条质量评测'}
        </button>
      </div>

      {overview && (
        <div className="mb-5 grid grid-cols-2 gap-4 lg:grid-cols-4">
          <div className="rounded-lg border border-gray-200 bg-white p-4">
            <div className="text-xs text-gray-500">单次接待成本 / 人工基准</div>
            <div className="mt-1.5 flex items-baseline gap-2">
              <span className="text-xl font-semibold text-gray-900">¥{overview.avg_cost_cny.toFixed(4)}</span>
              <span className="text-xs text-gray-400 line-through">¥{overview.human_cost_benchmark_cny}</span>
            </div>
            <div className="mt-1 text-[11px] text-gray-400">累计接待 {overview.total_turns} 次</div>
          </div>
          <div className="rounded-lg border border-gray-200 bg-white p-4">
            <div className="text-xs text-gray-500">平均响应耗时</div>
            <div className="mt-1.5 text-xl font-semibold text-gray-900">{overview.avg_latency_ms} ms</div>
            <div className="mt-1 text-[11px] text-gray-400">缓存命中 {overview.cache_hits} 次</div>
          </div>
          <div className="rounded-lg border border-gray-200 bg-white p-4">
            <div className="text-xs text-gray-500">知识库规模</div>
            <div className="mt-1.5 text-xl font-semibold text-gray-900">
              {overview.docs_count} 篇 / {overview.chunks_count} 段
            </div>
            <div className="mt-1 text-[11px] text-gray-400">工单回流沉淀 {overview.reflowed_count} 次</div>
          </div>
          <div className="rounded-lg border border-gray-200 bg-white p-4">
            <div className="text-xs text-gray-500">待审批高风险工单</div>
            <div className="mt-1.5 text-xl font-semibold text-amber-600">{overview.pending_hitl} 单</div>
            <div className="mt-1 text-[11px] text-gray-400">总工单 {overview.tickets_total} · 点赞 {overview.feedback_helpful}</div>
          </div>
        </div>
      )}

      {/* Live Amap Official MCP Key Hot-Config Bar */}
      <div className="mb-5 rounded-xl border border-blue-200 bg-white p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 text-sm font-semibold text-gray-900">
              <span>高德地图官方 MCP 实时接入（Streamable HTTP）</span>
              <span
                className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                  integrations?.amap_configured
                    ? 'bg-emerald-50 text-emerald-700'
                    : 'bg-amber-50 text-amber-700'
                }`}
              >
                {integrations?.amap_configured
                  ? `已配置 (${integrations.amap_key_masked})`
                  : '待填入高德 Web服务 Key'}
              </span>
            </div>
            <p className="mt-0.5 text-xs text-gray-500">
              粘贴你在高德开放平台申请的「Web服务」Key，点击保存立即热生效（自动内置 30 分钟缓存，省额度防超限）
            </p>
          </div>
          <div className="flex items-center gap-2">
            <input
              value={amapKeyInput}
              onChange={(e) => setAmapKeyInput(e.target.value)}
              placeholder="粘贴 32 位高德 Web服务 Key…"
              className="w-72 rounded-lg border border-gray-200 bg-gray-50 px-3 py-2 font-mono text-xs outline-none focus:border-blue-500 focus:bg-white"
            />
            <button
              disabled={savingAmap || !amapKeyInput.trim()}
              onClick={handleSaveAmapKey}
              className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {savingAmap ? '连通测试中…' : '保存并连通测试'}
            </button>
          </div>
        </div>
        {amapMsg && <div className="mt-2.5 text-xs font-medium text-blue-700">{amapMsg}</div>}
      </div>

      {/* Eval Report */}
      <div className="mb-5 rounded-lg border border-gray-200 bg-white p-5">
        <div className="mb-4 flex items-center justify-between">
          <span className="text-xs font-semibold text-gray-900">自动化回归评测结果</span>
          {evalReport && (
            <span className="font-mono text-[11px] text-gray-400">
              {evalReport.generated_at} · 平均 {evalReport.avg_latency_ms}ms
            </span>
          )}
        </div>

        {!evalReport ? (
          <div className="rounded-md border border-dashed border-gray-200 py-8 text-center text-xs text-gray-400">
            点击右上角「运行 30 条质量评测」生成最新评测报告
          </div>
        ) : (
          <>
            <div className="mb-4 grid grid-cols-1 gap-3 md:grid-cols-5">
              <div className="rounded-lg border border-blue-200 bg-blue-50/60 p-3.5">
                <div className="text-[11px] text-blue-700">综合通过率</div>
                <div className="mt-1 text-2xl font-bold text-blue-700">{evalReport.overall_pass_rate}%</div>
                <div className="mt-1 text-[11px] text-blue-600/80">
                  {evalReport.passed_cases} / {evalReport.total_cases} 通过
                </div>
              </div>
              {Object.entries(evalReport.categories || {}).map(([cat, st]: [string, any]) => (
                <div key={cat} className="rounded-lg border border-gray-200 bg-gray-50/60 p-3.5">
                  <div className="text-[11px] text-gray-500">{CAT_LABELS[cat] || cat}</div>
                  <div className="mt-1 text-xl font-semibold text-gray-900">{st.pass_rate}%</div>
                  <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-gray-200">
                    <div className="h-full rounded-full bg-emerald-500" style={{ width: `${st.pass_rate}%` }} />
                  </div>
                  <div className="mt-1 text-[10px] text-gray-400">
                    {st.passed} / {st.total} 通过
                  </div>
                </div>
              ))}
            </div>

            <details className="rounded-md border border-gray-200">
              <summary className="cursor-pointer bg-gray-50 px-3 py-2 text-xs font-medium text-gray-700">
                查看全部 {evalReport.total_cases} 条评测用例明细
              </summary>
              <div className="max-h-64 divide-y divide-gray-100 overflow-y-auto text-xs">
                {evalReport.cases.map((c: any) => (
                  <div key={c.id} className="flex items-center justify-between px-3 py-2">
                    <div className="flex items-center gap-2">
                      {c.passed ? (
                        <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-600" />
                      ) : (
                        <XCircle className="h-3.5 w-3.5 shrink-0 text-red-600" />
                      )}
                      <span className="font-mono text-[11px] text-gray-500">{c.id}</span>
                      <span className="text-gray-800">{c.query}</span>
                    </div>
                    <span className="font-mono text-[10px] text-gray-400">{c.latency_ms}ms</span>
                  </div>
                ))}
              </div>
            </details>
          </>
        )}
      </div>

      {/* MCP Tool Tester & Integration */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="rounded-lg border border-gray-200 bg-white p-4 lg:col-span-6">
          <div className="mb-3 text-xs font-semibold text-gray-900">标准 MCP 业务工具直测</div>
          <div className="mb-3 flex flex-wrap gap-1.5">
            {(mcpInfo?.tools || []).map((t: any) => (
              <button
                key={t.name}
                onClick={() => handleToolSelect(t.name)}
                className={`rounded-md px-2.5 py-1 font-mono text-[11px] transition ${
                  selectedTool === t.name
                    ? 'bg-blue-600 text-white'
                    : 'border border-gray-200 bg-gray-50 text-gray-700 hover:bg-gray-100'
                }`}
              >
                {t.name}
              </button>
            ))}
          </div>
          <textarea
            rows={3}
            value={toolArgs}
            onChange={(e) => setToolArgs(e.target.value)}
            className="w-full rounded-md border border-gray-200 bg-gray-50 p-2.5 font-mono text-xs text-gray-800 outline-none focus:border-blue-500 focus:bg-white"
          />
          <button
            onClick={handleRunTool}
            className="mt-2 rounded-md bg-gray-900 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-gray-800"
          >
            执行调用
          </button>
          {toolOutput && (
            <pre className="mt-3 max-h-52 overflow-auto rounded-md bg-gray-50 p-3 font-mono text-[11px] text-gray-700 ring-1 ring-gray-200">
              {JSON.stringify(toolOutput, null, 2)}
            </pre>
          )}
        </div>

        <div className="rounded-lg border border-gray-200 bg-white p-4 lg:col-span-6">
          <div className="mb-2 flex items-center justify-between">
            <span className="text-xs font-semibold text-gray-900">外部客户端 MCP 挂载配置（Cursor / Claude Desktop）</span>
            <button
              onClick={() => {
                navigator.clipboard.writeText(cursorSnippet)
                setCopied(true)
                setTimeout(() => setCopied(false), 2000)
              }}
              className="inline-flex items-center gap-1 rounded border border-gray-200 px-2 py-1 text-[11px] text-gray-600 hover:bg-gray-50"
            >
              <Copy className="h-3 w-3" /> {copied ? '已复制' : '复制'}
            </button>
          </div>
          <pre className="overflow-x-auto rounded-md bg-gray-50 p-3 font-mono text-[11px] text-gray-700 ring-1 ring-gray-200">
            {cursorSnippet}
          </pre>

          <div className="mt-4 text-xs font-semibold text-gray-900">已配置业务规则集（Skills）</div>
          <div className="mt-2 divide-y divide-gray-100 rounded-md border border-gray-200">
            {(mcpInfo?.skills || []).map((sk: any) => (
              <div key={sk.name} className="flex items-center justify-between px-3 py-2 text-[11px]">
                <div>
                  <span className="font-mono font-medium text-gray-900">{sk.name}</span>
                  <span className="ml-2 text-gray-500">{sk.title}</span>
                </div>
                <span className="font-mono text-[10px] text-gray-400">~{sk.token_estimate} tok</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
