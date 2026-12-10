import { useEffect, useState } from 'react'
import { RefreshCw, Search } from 'lucide-react'
import { api } from '../api'

interface Props {
  refreshSignal: number
  compact?: boolean
}

export function FlowMonitorView({ refreshSignal, compact = false }: Props) {
  const [logs, setLogs] = useState<any[]>([])
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [kw, setKw] = useState('')
  const [loading, setLoading] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      const res = await api.listConversationLogs(40)
      const list = res.logs || []
      setLogs(list)
      if (list.length > 0 && !selectedId) {
        setSelectedId(list[0].id)
      } else if (list.length > 0 && compact) {
        setSelectedId(list[0].id)
      }
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [refreshSignal])

  const filtered = logs.filter((l) => {
    const q = kw.trim().toLowerCase()
    if (!q) return true
    return (
      String(l.customer_name || '').toLowerCase().includes(q) ||
      String(l.user_message || '').toLowerCase().includes(q) ||
      String(l.model_used || '').toLowerCase().includes(q)
    )
  })

  const active = filtered.find((l) => l.id === selectedId) || filtered[0] || null
  const avgLatency = logs.length
    ? Math.round(logs.reduce((a, b) => a + Number(b.latency_ms || 0), 0) / logs.length)
    : 0
  const avgCost = logs.length
    ? logs.reduce((a, b) => a + Number(b.cost_cny || 0), 0) / logs.length
    : 0
  const toolTriggered = logs.filter((l) => (l.tool_calls || []).length > 0).length

  return (
    <div className="flex h-full min-h-0 flex-1 flex-col overflow-hidden p-5">
      {/* KPI Strip */}
      {!compact && (
        <div className="mb-4 grid shrink-0 grid-cols-2 gap-3.5 lg:grid-cols-4">
          <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
            <div className="text-[12px] text-[#86909c]">近期接待轮次</div>
            <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#1d2129]">{logs.length}</div>
            <div className="mt-1.5 text-[11px] text-[#86909c]">全量持久化留痕</div>
          </div>
          <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
            <div className="text-[12px] text-[#86909c]">工具闭环触发率</div>
            <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#165dff]">
              {logs.length ? Math.round((toolTriggered / logs.length) * 100) : 0}%
            </div>
            <div className="mt-1.5 text-[11px] text-[#86909c]">共 {toolTriggered} 次调用查单 / 闪送 / 库存</div>
          </div>
          <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
            <div className="text-[12px] text-[#86909c]">平均响应耗时</div>
            <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#1d2129]">
              {avgLatency} <span className="text-[13px] font-normal text-[#86909c]">ms</span>
            </div>
            <div className="mt-1.5 text-[11px] text-[#86909c]">端到端含检索与工具调用</div>
          </div>
          <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
            <div className="text-[12px] text-[#86909c]">单次平均模型成本</div>
            <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#009a29]">
              ¥{avgCost.toFixed(4)}
            </div>
            <div className="mt-1.5 text-[11px] text-[#86909c]">分级路由 + 缓存降本</div>
          </div>
        </div>
      )}

      {/* Split Master-Detail Panel */}
      <div className="flex min-h-0 flex-1 overflow-hidden rounded-lg border border-[#e5e6eb] bg-white">
        {!compact && (
          <aside className="flex w-[320px] shrink-0 flex-col border-r border-[#e5e6eb]">
            <div className="flex items-center gap-2 border-b border-[#e5e6eb] p-3">
              <div className="relative flex-1">
                <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#86909c]" />
                <input
                  value={kw}
                  onChange={(e) => setKw(e.target.value)}
                  placeholder="筛选客户或提问内容"
                  className="h-8 w-full rounded-md border border-[#e5e6eb] bg-[#f7f8fa] pl-8 pr-2.5 text-[12px] outline-none focus:border-[#165dff] focus:bg-white"
                />
              </div>
              <button
                onClick={load}
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-[#e5e6eb] text-[#4e5969] hover:border-[#c9cdd4]"
                title="刷新日志"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              </button>
            </div>

            <div className="flex-1 divide-y divide-[#f0f1f5] overflow-y-auto">
              {filtered.length === 0 ? (
                <div className="py-16 text-center text-[12px] text-[#86909c]">暂无对话质检记录</div>
              ) : (
                filtered.map((log) => {
                  const selected = active?.id === log.id
                  return (
                    <button
                      key={log.id}
                      onClick={() => setSelectedId(log.id)}
                      className={`relative block w-full px-3.5 py-3 text-left transition-colors ${
                        selected ? 'bg-[#f2f6ff]' : 'hover:bg-[#f7f8fa]'
                      }`}
                    >
                      {selected && <span className="absolute top-0 bottom-0 left-0 w-[3px] bg-[#165dff]" />}
                      <div className="flex items-center justify-between gap-2 text-[12px]">
                        <span className="truncate font-medium text-[#1d2129]">{log.customer_name}</span>
                        <span className="tabular-nums shrink-0 font-mono text-[11px] text-[#86909c]">
                          {log.created_at}
                        </span>
                      </div>
                      <div className="mt-1 truncate text-[12px] text-[#4e5969]">{log.user_message}</div>
                      <div className="tabular-nums mt-1.5 flex items-center gap-2 text-[11px] text-[#86909c]">
                        <span
                          className={`h-1.5 w-1.5 rounded-full ${
                            log.blocked_injection ? 'bg-[#f53f3f]' : 'bg-[#00b42a]'
                          }`}
                        />
                        <span className="truncate">{log.model_used.split(' ')[0]}</span>
                        <span>·</span>
                        <span>{log.latency_ms}ms</span>
                        {(log.tool_calls?.length || 0) > 0 && (
                          <>
                            <span>·</span>
                            <span className="text-[#165dff]">{log.tool_calls.length} 次工具</span>
                          </>
                        )}
                      </div>
                    </button>
                  )
                })
              )}
            </div>
          </aside>
        )}

        {/* Right Detail Panel */}
        <div className="flex-1 overflow-y-auto bg-[#fafbfc] p-5">
          {!active ? (
            <div className="flex h-full items-center justify-center text-[13px] text-[#86909c]">
              请选择左侧对话记录查看执行明细
            </div>
          ) : (
            <div className="mx-auto max-w-3xl space-y-4">
              {/* Conversation Snapshot */}
              <div className="rounded-lg border border-[#e5e6eb] bg-white p-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#f0f1f5] pb-3">
                  <div>
                    <div className="text-[12px] text-[#86909c]">客户提问 · {active.customer_name}</div>
                    <div className="mt-1 text-[14px] font-medium text-[#1d2129]">{active.user_message}</div>
                  </div>
                  <span className="inline-flex items-center gap-1.5 text-[12px] text-[#4e5969]">
                    <span
                      className={`h-1.5 w-1.5 rounded-full ${
                        active.blocked_injection ? 'bg-[#f53f3f]' : 'bg-[#00b42a]'
                      }`}
                    />
                    {active.sentiment_label}
                  </span>
                </div>

                {/* Structured Key-Value Grid */}
                <div className="mt-3 grid grid-cols-2 gap-x-6 gap-y-2.5 text-[12px] sm:grid-cols-4">
                  <div>
                    <div className="text-[#86909c]">路由模型</div>
                    <div className="mt-0.5 truncate font-mono font-medium text-[#1d2129]">{active.model_used}</div>
                  </div>
                  <div>
                    <div className="text-[#86909c]">端到端耗时</div>
                    <div className="tabular-nums mt-0.5 font-mono font-medium text-[#1d2129]">{active.latency_ms} ms</div>
                  </div>
                  <div>
                    <div className="text-[#86909c]">知识置信度</div>
                    <div className="tabular-nums mt-0.5 font-mono font-medium text-[#165dff]">
                      {(Number(active.rag_confidence) * 100).toFixed(1)}%
                    </div>
                  </div>
                  <div>
                    <div className="text-[#86909c]">本次费用</div>
                    <div className="tabular-nums mt-0.5 font-mono font-medium text-[#009a29]">
                      ¥{Number(active.cost_cny).toFixed(4)}
                    </div>
                  </div>
                </div>
              </div>

              {/* Execution Timeline */}
              <div className="rounded-lg border border-[#e5e6eb] bg-white p-4">
                <div className="mb-3 text-[13px] font-medium text-[#1d2129]">执行链路节点</div>
                <ol className="relative space-y-2.5 border-l border-[#e5e6eb] pl-4 text-[12px]">
                  <li className="relative text-[#4e5969]">
                    <span className="absolute -left-[21px] top-1.5 h-2 w-2 rounded-full bg-[#00b42a] ring-4 ring-white" />
                    安全护栏：{active.blocked_injection ? '已拦截高风险指令' : '校验通过'} · 命中规则集：
                    <span className="ml-1 font-mono text-[#1d2129]">{active.skill_used || '通用接待'}</span>
                  </li>
                  {(active.check_steps || []).map((st: string, i: number) => (
                    <li key={i} className="relative text-[#4e5969]">
                      <span className="absolute -left-[21px] top-1.5 h-2 w-2 rounded-full bg-[#165dff] ring-4 ring-white" />
                      {st}
                    </li>
                  ))}
                  <li className="relative text-[#86909c]">
                    <span className="absolute -left-[21px] top-1.5 h-2 w-2 rounded-full bg-[#c9cdd4] ring-4 ring-white" />
                    响应完成：输出 {active.cards?.length || 0} 张业务卡片，耗时 {active.latency_ms} ms
                  </li>
                </ol>
              </div>

              {/* Tool Invocations */}
              <div className="rounded-lg border border-[#e5e6eb] bg-white p-4">
                <div className="mb-3 flex items-center justify-between">
                  <span className="text-[13px] font-medium text-[#1d2129]">
                    工具调用明细 ({active.tool_calls?.length || 0})
                  </span>
                  <span className="text-[11px] text-[#86909c]">点击展开查看入参与返回值</span>
                </div>
                {(active.tool_calls || []).length === 0 ? (
                  <div className="rounded-md bg-[#f7f8fa] py-5 text-center text-[12px] text-[#86909c]">
                    本轮对话未触发外部或业务工具调用
                  </div>
                ) : (
                  <div className="divide-y divide-[#f0f1f5] rounded-md border border-[#e5e6eb]">
                    {(active.tool_calls || []).map((tc: any, idx: number) => (
                      <details key={idx} className="group">
                        <summary className="flex cursor-pointer items-center justify-between px-3.5 py-2.5 text-[12px] hover:bg-[#f7f8fa]">
                          <div className="flex items-center gap-2">
                            <span className="font-mono font-medium text-[#1d2129]">{tc.tool}</span>
                            <span className="rounded bg-[#f2f3f5] px-1.5 py-0.5 text-[11px] text-[#4e5969]">
                              {tc.server || 'mcp'}
                            </span>
                          </div>
                          <span className="tabular-nums font-mono text-[11px] text-[#86909c]">{tc.latency_ms} ms</span>
                        </summary>
                        <div className="border-t border-[#f0f1f5] bg-[#fafbfc] p-3">
                          <pre className="max-h-52 overflow-auto rounded border border-[#e5e6eb] bg-white p-2.5 font-mono text-[11px] leading-relaxed text-[#4e5969]">
                            {JSON.stringify({ arguments: tc.arguments, result: tc.result }, null, 2).slice(0, 1400)}
                          </pre>
                        </div>
                      </details>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
