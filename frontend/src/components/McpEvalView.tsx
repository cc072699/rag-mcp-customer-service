import { useEffect, useState } from 'react'
import { Copy, Play, Plus, Trash2 } from 'lucide-react'
import { api } from '../api'

const CAT_LABELS: Record<string, string> = {
  rag_qa: '选型 / 计费 / 安心保 / 排障问答',
  mcp_action: '查单 / 闪送 / 档期 / 审批闭环',
  refusal: '越界问题拒答',
  injection_defense: '安全防注入拦截',
}

type SubTab = 'policy' | 'eval' | 'amap' | 'tools'

export function McpEvalView() {
  const [subTab, setSubTab] = useState<SubTab>('policy')
  const [policy, setPolicy] = useState({
    hitl_refund_threshold_cny: 300,
    rag_confidence_threshold: 0.21,
    daily_token_budget: 200000,
    auto_escalate_negative: true,
  })
  const [savingPolicy, setSavingPolicy] = useState(false)
  const [policyMsg, setPolicyMsg] = useState<string | null>(null)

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
  const [remoteServers, setRemoteServers] = useState<any[]>([])
  const [rmName, setRmName] = useState('')
  const [rmUrl, setRmUrl] = useState('')
  const [rmToken, setRmToken] = useState('')
  const [addingRm, setAddingRm] = useState(false)
  const [rmMsg, setRmMsg] = useState<string | null>(null)

  const loadAll = async () => {
    const [pol, rep, mcp, integ, rms] = await Promise.all([
      api.getAdminPolicy(),
      api.getEvalReport(),
      api.listMcpServers(),
      api.getIntegrations(),
      api.listRemoteMcp(),
    ])
    if (pol.policy) setPolicy(pol.policy)
    setEvalReport(rep.has_report ? rep.report : null)
    setMcpInfo(mcp)
    setIntegrations(integ)
    setRemoteServers(rms.servers || [])
  }

  const handleAddRemoteMcp = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!rmName.trim() || !rmUrl.trim()) return
    setAddingRm(true)
    setRmMsg(null)
    try {
      const res = await api.registerRemoteMcp({ name: rmName.trim(), url: rmUrl.trim(), api_token: rmToken.trim() })
      setRmName('')
      setRmUrl('')
      setRmToken('')
      setRmMsg(
        res.ok
          ? `已挂载「${res.server.name}」并自动发现 ${res.server.tools?.length || 0} 个远程 MCP 工具`
          : `已保存，但探测未连通：${res.error || '请检查 URL 与鉴权 Token'}`
      )
      setRemoteServers((await api.listRemoteMcp()).servers || [])
    } finally {
      setAddingRm(false)
    }
  }

  const handleDeleteRemoteMcp = async (name: string) => {
    await api.deleteRemoteMcp(name)
    setRemoteServers((await api.listRemoteMcp()).servers || [])
  }

  useEffect(() => {
    loadAll()
  }, [])

  const handleSavePolicy = async (e: React.FormEvent) => {
    e.preventDefault()
    setSavingPolicy(true)
    setPolicyMsg(null)
    try {
      const res = await api.updateAdminPolicy(policy)
      setPolicy(res.policy)
      setPolicyMsg('客服风控与检索策略已持久化落库，前台对话下一轮即刻生效')
      setTimeout(() => setPolicyMsg(null), 3500)
    } finally {
      setSavingPolicy(false)
    }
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
    } finally {
      setRunningEval(false)
    }
  }

  const handleToolSelect = (name: string) => {
    setSelectedTool(name)
    const defaults: Record<string, string> = {
      query_amap_delivery: '{"address": "深圳市南山区科技园", "city": "深圳市"}',
      query_order: '{"order_id": "SY-20261210-8841"}',
      query_shipment: '{"order_id_or_tracking": "SY-20261210-8841"}',
      query_inventory: '{"sku_or_keyword": "Pocket 3"}',
      create_aftersales_ticket:
        '{"order_id": "SY-20261210-8841", "ticket_type": "logistics_exception", "reason": "同城闪送超时加急测试"}',
      search_knowledge_base: '{"query": "三星 S24 Ultra 演唱会免押金多少分", "top_k": 3}',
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
        'shenyu-rental': {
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
      <div className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-lg border border-[#e5e6eb] bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e5e6eb] px-5">
          <div className="flex items-center gap-6">
            {[
              { id: 'policy', label: '风控与转人工策略' },
              { id: 'amap', label: '模型与外部接口接入' },
              { id: 'eval', label: '自动化质量评测' },
              { id: 'tools', label: 'MCP 工具调试台' },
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

        {/* Tab 1: Live Runtime Policy Configuration */}
        {subTab === 'policy' && (
          <div className="flex-1 overflow-y-auto p-6">
            <form onSubmit={handleSavePolicy} className="mx-auto max-w-2xl space-y-5">
              <div>
                <h3 className="text-[14px] font-medium text-[#1d2129]">实时生效风控与转人工规则</h3>
                <p className="mt-1 text-[12px] text-[#86909c]">
                  所有参数持久化存储于本地数据库，保存后立即作用于线上客服编排与混合检索引擎，无需重启服务。
                </p>
              </div>

              {policyMsg && (
                <div className="rounded-md border border-[#aff0b5] bg-[#e8ffea] px-3.5 py-2 text-[12px] text-[#009a29]">
                  {policyMsg}
                </div>
              )}

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="rounded-md border border-[#e5e6eb] p-4">
                  <label className="block text-[13px] font-medium text-[#1d2129]">大额退款人工审批红线（元）</label>
                  <p className="mt-1 text-[11px] text-[#86909c]">超过此金额的退款申请自动挂起，需店长在工单中心人工批准</p>
                  <input
                    type="number"
                    min={0}
                    max={50000}
                    step={50}
                    value={policy.hitl_refund_threshold_cny}
                    onChange={(e) => setPolicy({ ...policy, hitl_refund_threshold_cny: Number(e.target.value) })}
                    className="tabular-nums mt-3 h-9 w-full rounded-md border border-[#e5e6eb] bg-[#f7f8fa] px-3 font-mono text-[13px] outline-none focus:border-[#165dff] focus:bg-white"
                  />
                </div>

                <div className="rounded-md border border-[#e5e6eb] p-4">
                  <label className="block text-[13px] font-medium text-[#1d2129]">知识库最低答复置信度</label>
                  <p className="mt-1 text-[11px] text-[#86909c]">召回得分低于该值且无业务工具命中时触发拒答，防幻觉</p>
                  <input
                    type="number"
                    min={0.05}
                    max={0.9}
                    step={0.01}
                    value={policy.rag_confidence_threshold}
                    onChange={(e) => setPolicy({ ...policy, rag_confidence_threshold: Number(e.target.value) })}
                    className="tabular-nums mt-3 h-9 w-full rounded-md border border-[#e5e6eb] bg-[#f7f8fa] px-3 font-mono text-[13px] outline-none focus:border-[#165dff] focus:bg-white"
                  />
                </div>

                <div className="rounded-md border border-[#e5e6eb] p-4">
                  <label className="block text-[13px] font-medium text-[#1d2129]">每日模型 Token 预算上限</label>
                  <p className="mt-1 text-[11px] text-[#86909c]">达到上限后自动切换本地确定性应答，防止公网刷爆账单</p>
                  <input
                    type="number"
                    min={10000}
                    max={5000000}
                    step={10000}
                    value={policy.daily_token_budget}
                    onChange={(e) => setPolicy({ ...policy, daily_token_budget: Number(e.target.value) })}
                    className="tabular-nums mt-3 h-9 w-full rounded-md border border-[#e5e6eb] bg-[#f7f8fa] px-3 font-mono text-[13px] outline-none focus:border-[#165dff] focus:bg-white"
                  />
                </div>

                <div className="flex flex-col justify-between rounded-md border border-[#e5e6eb] p-4">
                  <div>
                    <div className="text-[13px] font-medium text-[#1d2129]">负面情绪自动升级转人工</div>
                    <p className="mt-1 text-[11px] text-[#86909c]">识别到客户强烈不满、投诉等情绪时自动建单提醒主管</p>
                  </div>
                  <label className="mt-3 flex cursor-pointer items-center gap-2 text-[13px] text-[#1d2129]">
                    <input
                      type="checkbox"
                      checked={policy.auto_escalate_negative}
                      onChange={(e) => setPolicy({ ...policy, auto_escalate_negative: e.target.checked })}
                      className="h-4 w-4 accent-[#165dff]"
                    />
                    <span>{policy.auto_escalate_negative ? '已启用自动升级' : '已关闭'}</span>
                  </label>
                </div>
              </div>

              <button
                type="submit"
                disabled={savingPolicy}
                className="h-9 rounded-md bg-[#165dff] px-5 text-[13px] font-medium text-white hover:bg-[#0e42d2] disabled:opacity-50"
              >
                {savingPolicy ? '保存中…' : '保存并立即生效'}
              </button>
            </form>
          </div>
        )}

        {/* Tab 2: Models & External Integrations */}
        {subTab === 'amap' && (
          <div className="flex-1 overflow-y-auto p-6">
            <div className="mx-auto max-w-2xl space-y-6">
              {/* Live Model Gateway Status */}
              <div className="rounded-md border border-[#e5e6eb] p-4">
                <div className="mb-3 flex items-center justify-between">
                  <span className="text-[13px] font-medium text-[#1d2129]">大模型多路容灾路由状态</span>
                  <span className="inline-flex items-center gap-1.5 text-[12px] font-medium text-[#009a29]">
                    <span
                      className={`h-2 w-2 rounded-full ${integrations?.llm_live ? 'bg-[#00b42a]' : 'bg-[#ff7d00]'}`}
                    />
                    {integrations?.llm_live ? '真实大模型在线' : '本地确定性演示模式'}
                  </span>
                </div>
                <div className="grid grid-cols-3 gap-3 text-[12px]">
                  <div className="rounded bg-[#f7f8fa] p-2.5">
                    <div className="text-[11px] text-[#86909c]">轻量主模型</div>
                    <div className="mt-0.5 truncate font-mono font-medium text-[#1d2129]">
                      {integrations?.llm_fast_model || '--'}
                    </div>
                  </div>
                  <div className="rounded bg-[#f7f8fa] p-2.5">
                    <div className="text-[11px] text-[#86909c]">强推理模型</div>
                    <div className="mt-0.5 truncate font-mono font-medium text-[#1d2129]">
                      {integrations?.llm_strong_model || '--'}
                    </div>
                  </div>
                  <div className="rounded bg-[#f7f8fa] p-2.5">
                    <div className="text-[11px] text-[#86909c]">备用容灾模型</div>
                    <div className="mt-0.5 truncate font-mono font-medium text-[#1d2129]">
                      {integrations?.llm_fallback_model || '未配置'}
                    </div>
                  </div>
                </div>
              </div>

              {/* Amap Official MCP Hot-Config */}
              <div className="rounded-md border border-[#e5e6eb] p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-[13px] font-medium text-[#1d2129]">高德地图官方 MCP（Streamable HTTP）</span>
                  <span className="text-[12px] text-[#4e5969]">
                    {integrations?.amap_configured ? `已配置 ${integrations.amap_key_masked}` : '内置门店坐标兜底'}
                  </span>
                </div>
                <p className="text-[12px] text-[#86909c]">
                  填写在高德开放平台申请的「Web服务」Key，保存后即时热生效，内置 30 分钟地理与天气缓存。
                </p>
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
                    {savingAmap ? '连通测试中…' : '保存并测试'}
                  </button>
                </div>
                {amapMsg && (
                  <div className="rounded-md border border-[#bedaff] bg-[#e8f3ff] px-3 py-2 text-[12px] text-[#165dff]">
                    {amapMsg}
                  </div>
                )}
              </div>

              {/* Dynamic Remote MCP Hot-Plug Registry (ModelScope / Alipay / Tianyancha etc.) */}
              <div className="space-y-3 rounded-md border border-[#e5e6eb] p-4">
                <div className="flex items-center justify-between">
                  <span className="text-[13px] font-medium text-[#1d2129]">外部 Hosted MCP 热插拔挂载（魔搭 / 支付宝 / 天眼查等）</span>
                  <span className="text-[11px] text-[#86909c]">支持标准 Streamable HTTP / JSON-RPC</span>
                </div>
                <p className="text-[12px] text-[#86909c]">
                  粘贴在魔搭 MCP 广场（modelscope.cn/mcp）或第三方平台生成的 Hosted MCP URL，点击挂载将自动执行 `tools/list` 协议探测并动态注册远程工具。
                </p>
                <form onSubmit={handleAddRemoteMcp} className="grid grid-cols-1 gap-2 sm:grid-cols-12">
                  <input
                    value={rmName}
                    onChange={(e) => setRmName(e.target.value)}
                    placeholder="服务名称（如 alipay-mcp）"
                    className="h-9 rounded-md border border-[#e5e6eb] bg-[#f7f8fa] px-2.5 text-[12px] outline-none focus:border-[#165dff] focus:bg-white sm:col-span-3"
                  />
                  <input
                    value={rmUrl}
                    onChange={(e) => setRmUrl(e.target.value)}
                    placeholder="https://.../mcp"
                    className="h-9 rounded-md border border-[#e5e6eb] bg-[#f7f8fa] px-2.5 font-mono text-[12px] outline-none focus:border-[#165dff] focus:bg-white sm:col-span-5"
                  />
                  <input
                    type="password"
                    value={rmToken}
                    onChange={(e) => setRmToken(e.target.value)}
                    placeholder="Bearer Token（可选）"
                    className="h-9 rounded-md border border-[#e5e6eb] bg-[#f7f8fa] px-2.5 font-mono text-[12px] outline-none focus:border-[#165dff] focus:bg-white sm:col-span-2"
                  />
                  <button
                    type="submit"
                    disabled={addingRm || !rmName.trim() || !rmUrl.trim()}
                    className="inline-flex h-9 items-center justify-center gap-1 rounded-md bg-[#165dff] px-3 text-[12px] font-medium text-white hover:bg-[#0e42d2] disabled:opacity-50 sm:col-span-2"
                  >
                    <Plus className="h-3.5 w-3.5" /> {addingRm ? '探测中' : '挂载'}
                  </button>
                </form>
                {rmMsg && (
                  <div className="rounded-md border border-[#bedaff] bg-[#e8f3ff] px-3 py-2 text-[12px] text-[#165dff]">
                    {rmMsg}
                  </div>
                )}
                {remoteServers.length > 0 && (
                  <div className="divide-y divide-[#f0f1f5] rounded-md border border-[#e5e6eb]">
                    {remoteServers.map((sv) => (
                      <div key={sv.name} className="flex items-center justify-between px-3 py-2.5 text-[12px]">
                        <div className="min-w-0 pr-2">
                          <div className="flex items-center gap-2">
                            <span className={`h-1.5 w-1.5 rounded-full ${sv.status === 'online' ? 'bg-[#00b42a]' : 'bg-[#ff7d00]'}`} />
                            <span className="font-mono font-medium text-[#1d2129]">{sv.name}</span>
                            <span className="text-[11px] text-[#86909c]">
                              {sv.tools?.length || 0} 个工具 · {sv.latency_ms}ms
                            </span>
                          </div>
                          <div className="mt-0.5 truncate font-mono text-[11px] text-[#86909c]">{sv.url}</div>
                        </div>
                        <button
                          onClick={() => handleDeleteRemoteMcp(sv.name)}
                          className="rounded p-1 text-[#86909c] hover:bg-[#ffece8] hover:text-[#f53f3f]"
                          title="移除"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Feishu IM Bot Bridge Quick Guide */}
              <div className="rounded-md border border-[#e5e6eb] bg-[#fafbfc] p-4 text-[12px]">
                <div className="font-medium text-[#1d2129]">飞书 IM 机器人长连接桥接（免公网 IP）</div>
                <p className="mt-1 text-[#86909c]">
                  直接复用本机已登录的 `lark-cli`，在终端运行以下命令即可让飞书机器人实时接入深域租机智能客服：
                </p>
                <pre className="mt-2 overflow-x-auto rounded border border-[#e5e6eb] bg-white px-3 py-2 font-mono text-[11px] text-[#4e5969]">
                  python -m backend.app.integrations.feishu_bot
                </pre>
              </div>

              {/* MCP Client Snippet */}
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

        {/* Tab 3: Regression Evaluation */}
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

        {/* Tab 4: MCP Tool Playground */}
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
                <div className="mb-2.5 text-[12px] font-medium text-[#4e5969]">已加载场景规则集</div>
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
