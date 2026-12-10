import { useEffect, useState } from 'react'
import { Copy, Play } from 'lucide-react'
import { api } from '../api'

const CAT_LABELS: Record<string, string> = {
  rag_qa: '政策与面料问答',
  mcp_action: '订单 / 闪送 / 库存 / 审批',
  refusal: '越界问题拒答',
  injection_defense: '安全防注入拦截',
}

type SubTab = 'eval' | 'amap' | 'tools'

export function McpEvalView() {
  const [subTab, setSubTab] = useState<SubTab>('eval')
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

  useEffect(() => {
    loadAll()
  }, [])

  const handleSaveAmapKey = async () => {
    if (!amapKeyInput.trim()) return
    setSavingAmap(true)
    setAmapMsg(null)
    try {
      const res = await api.saveAmapKey(amapKeyInput.trim())
      setAmapKeyInput('')
      setAmapMsg(
        res.amap_live
          ? `已连通高德地图官方 MCP：实测距「${res.probe_preview.nearest_store}」${res.probe_preview.distance_km}km，实时天气 ${res.probe_preview.weather} ${res.probe_preview.temp}`
          : `已保存配置（${res.source}），请确认该 Key 对应「Web服务」平台`
      )
      setIntegrations(await api.getIntegrations())
    } catch (e: any) {
      setAmapMsg(`保存失败：${e.message}`)
    } finally {
      setSavingAmap(false)
    }
  }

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

  const mcpSnippet = JSON.stringify(
    {
      mcpServers: {
        'qingmianyu-commerce': {
          command: 'python',
          args: ['-m', 'backend.app.mcp_server.server'],
        },
      },
    },
    null,
    2
  )

  return (
    <div className="flex h-full flex-1 flex-col overflow-hidden p-5">
      {/* KPI Strip */}
      {overview && (
        <div className="mb-4 grid shrink-0 grid-cols-2 gap-3.5 lg:grid-cols-4">
          <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
            <div className="text-[12px] text-[#86909c]">单次接待成本 / 人工基准</div>
            <div className="tabular-nums mt-1.5 flex items-baseline gap-2">
              <span className="text-[22px] font-semibold leading-none text-[#1d2129]">
                ¥{overview.avg_cost_cny.toFixed(4)}
              </span>
              <span className="text-[12px] text-[#86909c] line-through">¥{overview.human_cost_benchmark_cny}</span>
            </div>
            <div className="mt-1.5 text-[11px] text-[#86909c]">累计接待 {overview.total_turns} 次</div>
          </div>
          <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
            <div className="text-[12px] text-[#86909c]">平均响应耗时</div>
            <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#1d2129]">
              {overview.avg_latency_ms} <span className="text-[13px] font-normal text-[#86909c]">ms</span>
            </div>
            <div className="mt-1.5 text-[11px] text-[#86909c]">缓存命中 {overview.cache_hits} 次</div>
          </div>
          <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
            <div className="text-[12px] text-[#86909c]">知识库索引规模</div>
            <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#1d2129]">
              {overview.docs_count} <span className="text-[13px] font-normal text-[#86909c]">篇</span> / {overview.chunks_count}{' '}
              <span className="text-[13px] font-normal text-[#86909c]">段</span>
            </div>
            <div className="mt-1.5 text-[11px] text-[#86909c]">工单沉淀回流 {overview.reflowed_count} 次</div>
          </div>
          <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
            <div className="text-[12px] text-[#86909c]">高德地图 MCP 状态</div>
            <div className="mt-1.5 flex items-center gap-1.5 text-[15px] font-semibold leading-none text-[#1d2129]">
              <span
                className={`h-2 w-2 rounded-full ${
                  integrations?.amap_configured ? 'bg-[#00b42a]' : 'bg-[#ff7d00]'
                }`}
              />
              {integrations?.amap_configured ? '已配置实时接入' : '内置坐标兜底'}
            </div>
            <div className="mt-2 text-[11px] text-[#86909c]">
              {integrations?.amap_configured ? integrations.amap_key_masked : '可在「高德地图接入」页热配置'}
            </div>
          </div>
        </div>
      )}

      {/* Tabbed Panel */}
      <div className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-lg border border-[#e5e6eb] bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e5e6eb] px-5">
          <div className="flex items-center gap-6">
            {[
              { id: 'eval', label: '自动化质量评测' },
              { id: 'amap', label: '高德地图接入配置' },
              { id: 'tools', label: 'MCP 接口调试台' },
            ].map((t) => {
              const active = subTab === t.id
              return (
                <button
                  key={t.id}
                  onClick={() => setSubTab(t.id as SubTab)}
                  className={`relative py-3.5 text-[13px] transition-colors ${
                    active ? 'font-medium text-[#165dff]' : 'text-[#4e5969] hover:text-[#1d2129]'
                  }`}
                >
                  {t.label}
                  {active && <span className="absolute right-0 bottom-0 left-0 h-[2px] bg-[#165dff]" />}
                </button>
              )
            })}
          </div>

          {subTab === 'eval' && (
            <button
              disabled={runningEval}
              onClick={handleRunEval}
              className="inline-flex h-8 items-center gap-1.5 rounded-md bg-[#165dff] px-3.5 text-[12px] font-medium text-white hover:bg-[#0e42d2] disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              {runningEval ? '正在执行评测…' : '运行 30 条回归评测'}
            </button>
          )}
        </div>

        {/* Tab 1: Regression Evaluation */}
        {subTab === 'eval' && (
          <div className="flex-1 overflow-y-auto p-5">
            {!evalReport ? (
              <div className="rounded-md border border-dashed border-[#d9dce2] py-12 text-center text-[13px] text-[#86909c]">
                点击右上角「运行 30 条回归评测」生成最新质量报告
              </div>
            ) : (
              <div className="space-y-4">
                <div className="grid grid-cols-1 gap-3 md:grid-cols-5">
                  <div className="rounded-md border border-[#bedaff] bg-[#f2f6ff] p-3.5">
                    <div className="text-[12px] text-[#165dff]">综合通过率</div>
                    <div className="tabular-nums mt-1 text-[24px] font-semibold text-[#165dff]">
                      {evalReport.overall_pass_rate}%
                    </div>
                    <div className="tabular-nums mt-1 text-[11px] text-[#4e5969]">
                      {evalReport.passed_cases} / {evalReport.total_cases} 通过 · {evalReport.avg_latency_ms}ms
                    </div>
                  </div>
                  {Object.entries(evalReport.categories || {}).map(([cat, st]: [string, any]) => (
                    <div key={cat} className="rounded-md border border-[#e5e6eb] bg-[#fafbfc] p-3.5">
                      <div className="text-[12px] text-[#4e5969]">{CAT_LABELS[cat] || cat}</div>
                      <div className="tabular-nums mt-1 text-[20px] font-semibold text-[#1d2129]">{st.pass_rate}%</div>
                      <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[#e5e6eb]">
                        <div className="h-full rounded-full bg-[#00b42a]" style={{ width: `${st.pass_rate}%` }} />
                      </div>
                      <div className="tabular-nums mt-1 text-[11px] text-[#86909c]">
                        {st.passed} / {st.total} 通过
                      </div>
                    </div>
                  ))}
                </div>

                <div className="overflow-hidden rounded-md border border-[#e5e6eb]">
                  <table className="w-full border-collapse text-left text-[12px]">
                    <thead>
                      <tr className="border-b border-[#e5e6eb] bg-[#f7f8fa] text-[#4e5969]">
                        <th className="w-24 px-3.5 py-2 font-medium">用例编号</th>
                        <th className="px-3.5 py-2 font-medium">测试提问</th>
                        <th className="w-24 px-3.5 py-2 font-medium">结果</th>
                        <th className="w-24 px-3.5 py-2 text-right font-medium">耗时</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#f0f1f5]">
                      {evalReport.cases.map((c: any) => (
                        <tr key={c.id} className="hover:bg-[#f7f8fa]/70">
                          <td className="px-3.5 py-2 font-mono text-[#4e5969]">{c.id}</td>
                          <td className="px-3.5 py-2 text-[#1d2129]">{c.query}</td>
                          <td className="px-3.5 py-2">
                            <span
                              className={`inline-flex items-center gap-1.5 font-medium ${
                                c.passed ? 'text-[#009a29]' : 'text-[#f53f3f]'
                              }`}
                            >
                              <span
                                className={`h-1.5 w-1.5 rounded-full ${c.passed ? 'bg-[#00b42a]' : 'bg-[#f53f3f]'}`}
                              />
                              {c.passed ? '通过' : '未通过'}
                            </span>
                          </td>
                          <td className="tabular-nums px-3.5 py-2 text-right font-mono text-[#86909c]">
                            {c.latency_ms} ms
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Tab 2: Amap Configuration */}
        {subTab === 'amap' && (
          <div className="flex-1 overflow-y-auto p-6">
            <div className="mx-auto max-w-2xl space-y-5">
              <div>
                <h3 className="text-[14px] font-medium text-[#1d2129]">高德地图官方 MCP（Streamable HTTP）</h3>
                <p className="mt-1 text-[12px] text-[#86909c]">
                  填写在高德开放平台申请的「Web服务」Key，保存后即时热生效，内置 30 分钟地理与天气缓存，避免重复消耗配额。
                </p>
              </div>

              <div className="flex gap-2">
                <input
                  value={amapKeyInput}
                  onChange={(e) => setAmapKeyInput(e.target.value)}
                  placeholder="输入 32 位高德 Web服务 Key"
                  className="h-9 flex-1 rounded-md border border-[#e5e6eb] bg-[#f7f8fa] px-3 font-mono text-[13px] outline-none focus:border-[#165dff] focus:bg-white"
                />
                <button
                  disabled={savingAmap || !amapKeyInput.trim()}
                  onClick={handleSaveAmapKey}
                  className="h-9 rounded-md bg-[#165dff] px-4 text-[13px] font-medium text-white hover:bg-[#0e42d2] disabled:opacity-50"
                >
                  {savingAmap ? '测试连通中…' : '保存并测试'}
                </button>
              </div>

              {amapMsg && (
                <div className="rounded-md border border-[#bedaff] bg-[#e8f3ff] px-3.5 py-2.5 text-[12px] text-[#165dff]">
                  {amapMsg}
                </div>
              )}

              <div className="rounded-md border border-[#e5e6eb] bg-[#fafbfc] p-4">
                <div className="mb-2 flex items-center justify-between">
                  <span className="text-[12px] font-medium text-[#1d2129]">标准 MCP 客户端挂载配置</span>
                  <button
                    onClick={() => {
                      navigator.clipboard.writeText(mcpSnippet)
                      setCopied(true)
                      setTimeout(() => setCopied(false), 2000)
                    }}
                    className="inline-flex items-center gap-1 rounded border border-[#e5e6eb] bg-white px-2.5 py-1 text-[11px] text-[#4e5969] hover:border-[#c9cdd4]"
                  >
                    <Copy className="h-3 w-3" /> {copied ? '已复制' : '复制配置'}
                  </button>
                </div>
                <pre className="overflow-x-auto rounded border border-[#e5e6eb] bg-white p-3 font-mono text-[11px] text-[#4e5969]">
                  {mcpSnippet}
                </pre>
              </div>
            </div>
          </div>
        )}

        {/* Tab 3: MCP Tool Playground */}
        {subTab === 'tools' && (
          <div className="flex-1 overflow-y-auto p-5">
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
              <div className="space-y-3 lg:col-span-7">
                <div className="text-[12px] font-medium text-[#4e5969]">选择业务接口</div>
                <div className="flex flex-wrap gap-1.5">
                  {(mcpInfo?.tools || []).map((t: any) => (
                    <button
                      key={t.name}
                      onClick={() => handleToolSelect(t.name)}
                      className={`rounded-md px-2.5 py-1.5 font-mono text-[12px] transition ${
                        selectedTool === t.name
                          ? 'bg-[#165dff] text-white'
                          : 'border border-[#e5e6eb] bg-[#f7f8fa] text-[#4e5969] hover:bg-white'
                      }`}
                    >
                      {t.name}
                    </button>
                  ))}
                </div>
                <textarea
                  rows={4}
                  value={toolArgs}
                  onChange={(e) => setToolArgs(e.target.value)}
                  className="w-full rounded-md border border-[#e5e6eb] bg-[#f7f8fa] p-3 font-mono text-[12px] text-[#1d2129] outline-none focus:border-[#165dff] focus:bg-white"
                />
                <button
                  onClick={handleRunTool}
                  className="h-8 rounded-md bg-[#1d2129] px-4 text-[12px] font-medium text-white hover:bg-[#374151]"
                >
                  发送调用
                </button>
                {toolOutput && (
                  <pre className="max-h-64 overflow-auto rounded-md border border-[#e5e6eb] bg-[#fafbfc] p-3 font-mono text-[11px] text-[#4e5969]">
                    {JSON.stringify(toolOutput, null, 2)}
                  </pre>
                )}
              </div>

              <div className="lg:col-span-5">
                <div className="mb-2.5 text-[12px] font-medium text-[#4e5969]">已加载业务规则集</div>
                <div className="divide-y divide-[#f0f1f5] rounded-md border border-[#e5e6eb]">
                  {(mcpInfo?.skills || []).map((sk: any) => (
                    <div key={sk.name} className="flex items-center justify-between px-3.5 py-2.5 text-[12px]">
                      <div>
                        <div className="font-mono font-medium text-[#1d2129]">{sk.name}</div>
                        <div className="mt-0.5 text-[11px] text-[#86909c]">{sk.title}</div>
                      </div>
                      <span className="tabular-nums font-mono text-[11px] text-[#86909c]">
                        ~{sk.token_estimate} tok
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
