import { useEffect, useState } from 'react'
import { CheckCircle2, Clock, Cpu, Database, RefreshCw, ShieldCheck, Wrench } from 'lucide-react'
import { api } from '../api'

interface Props {
  refreshSignal: number
  compact?: boolean
}

export function FlowMonitorView({ refreshSignal, compact = false }: Props) {
  const [logs, setLogs] = useState<any[]>([])
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [loading, setLoading] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      const res = await api.listConversationLogs(30)
      setLogs(res.logs || [])
      if (res.logs?.length > 0 && !selectedId) {
        setSelectedId(res.logs[0].id)
      } else if (res.logs?.length > 0 && compact) {
        // In split demo mode, always auto-focus the latest turn!
        setSelectedId(res.logs[0].id)
      }
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [refreshSignal])

  const active = logs.find((l) => l.id === selectedId) || logs[0] || null

  return (
    <div className="flex h-full min-h-0 flex-1 flex-col overflow-hidden bg-[#f5f7fa]">
      <div className="flex items-center justify-between border-b border-gray-200 bg-white px-5 py-3.5">
        <div>
          <h2 className="text-[15px] font-semibold text-gray-900">
            {compact ? '商家后台 · 实时流程分析监控' : '对话过程日志与全链路流程分析'}
          </h2>
          <p className="text-xs text-gray-500">
            完整记录每次接待的模型路由、高德/业务 MCP 工具调用、知识库命中置信度与单次费用
          </p>
        </div>
        <button
          onClick={load}
          className="inline-flex items-center gap-1.5 rounded-lg border border-gray-200 bg-white px-3 py-1.5 text-xs font-medium text-gray-700 hover:bg-gray-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} /> 刷新
        </button>
      </div>

      <div className="flex min-h-0 flex-1 overflow-hidden">
        {/* Left List (hidden in compact split mode if narrow, shown in full admin) */}
        {!compact && (
          <aside className="w-80 shrink-0 overflow-y-auto border-r border-gray-200 bg-white p-3">
            {logs.length === 0 ? (
              <div className="py-12 text-center text-sm text-gray-400">暂无对话日志，请先在客户前台发送消息</div>
            ) : (
              <div className="space-y-1.5">
                {logs.map((log) => (
                  <button
                    key={log.id}
                    onClick={() => setSelectedId(log.id)}
                    className={`w-full rounded-xl p-3 text-left transition ${
                      active?.id === log.id ? 'bg-blue-50 ring-1 ring-blue-200' : 'hover:bg-gray-50'
                    }`}
                  >
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-gray-900">{log.customer_name}</span>
                      <span className="font-mono text-gray-400">{log.created_at}</span>
                    </div>
                    <p className="mt-1 truncate text-[13px] text-gray-600">{log.user_message}</p>
                    <div className="mt-1.5 flex items-center gap-2 text-[11px] text-gray-400">
                      <span className="rounded bg-gray-100 px-1.5 py-0.5 text-gray-600">
                        {log.model_used.split(' ')[0]}
                      </span>
                      <span>{log.latency_ms}ms</span>
                      <span>¥{Number(log.cost_cny).toFixed(4)}</span>
                    </div>
                  </button>
                ))}
              </div>
            )}
          </aside>
        )}

        {/* Right: Visual Pipeline Flow Analyzer */}
        <div className="flex-1 overflow-y-auto p-5">
          {!active ? (
            <div className="rounded-2xl border border-dashed border-gray-300 bg-white p-10 text-center text-sm text-gray-400">
              在左侧客户聊天端发送任意消息，这里将实时呈现完整的 AI 决策与 MCP 工具执行流程图。
            </div>
          ) : (
            <div className="mx-auto max-w-3xl space-y-4">
              {/* Top Turn Summary */}
              <div className="rounded-xl border border-gray-200 bg-white p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="text-sm font-semibold text-gray-900">
                    客户「{active.customer_name}」的提问：{active.user_message}
                  </div>
                  <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-medium text-blue-700">
                    {active.sentiment_label}
                  </span>
                </div>
                <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
                  <div className="rounded-lg bg-gray-50 p-2.5">
                    <div className="text-[11px] text-gray-400">路由模型</div>
                    <div className="mt-0.5 truncate font-mono text-xs font-semibold text-gray-900">
                      {active.model_used}
                    </div>
                  </div>
                  <div className="rounded-lg bg-gray-50 p-2.5">
                    <div className="text-[11px] text-gray-400">响应耗时</div>
                    <div className="mt-0.5 font-mono text-xs font-semibold text-gray-900">
                      {active.latency_ms} ms
                    </div>
                  </div>
                  <div className="rounded-lg bg-gray-50 p-2.5">
                    <div className="text-[11px] text-gray-400">本次费用</div>
                    <div className="mt-0.5 font-mono text-xs font-semibold text-emerald-700">
                      ¥{Number(active.cost_cny).toFixed(4)}
                    </div>
                  </div>
                  <div className="rounded-lg bg-gray-50 p-2.5">
                    <div className="text-[11px] text-gray-400">RAG 置信度</div>
                    <div className="mt-0.5 font-mono text-xs font-semibold text-blue-700">
                      {(Number(active.rag_confidence) * 100).toFixed(1)}%
                    </div>
                  </div>
                </div>
              </div>

              {/* Visual Step Flow */}
              <div className="rounded-xl border border-gray-200 bg-white p-4">
                <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-gray-900">
                  <Cpu className="h-4 w-4 text-blue-600" /> 执行流程节点回放
                </div>
                <div className="space-y-2.5 border-l-2 border-blue-100 pl-4">
                  <div className="relative flex items-center gap-2 text-[13px] text-gray-700">
                    <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-600" />
                    <span>
                      安全护栏检查：{active.blocked_injection ? '已拦截越权/注入指令' : '通过（无注入风险）'} · 激活规则：
                      <span className="font-mono font-medium text-blue-700">{active.skill_used || '通用问答'}</span>
                    </span>
                  </div>
                  {(active.check_steps || []).map((st: string, i: number) => (
                    <div key={i} className="relative flex items-center gap-2 text-[13px] text-gray-700">
                      <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-500" />
                      <span>{st}</span>
                    </div>
                  ))}
                  <div className="relative flex items-center gap-2 text-[13px] text-gray-700">
                    <Clock className="h-4 w-4 shrink-0 text-blue-500" />
                    <span>
                      输出 {active.cards?.length || 0} 张业务交互卡片，端到端耗时 {active.latency_ms}ms
                    </span>
                  </div>
                </div>
              </div>

              {/* MCP Tool Payloads */}
              <div className="rounded-xl border border-gray-200 bg-white p-4">
                <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-gray-900">
                  <Wrench className="h-4 w-4 text-blue-600" /> MCP 工具真实调用记录 ({active.tool_calls?.length || 0})
                </div>
                <div className="space-y-2.5">
                  {(active.tool_calls || []).map((tc: any, idx: number) => (
                    <details
                      key={idx}
                      open={tc.tool === 'query_amap_delivery' || idx === 0}
                      className="rounded-xl border border-gray-200 bg-gray-50/70 p-3"
                    >
                      <summary className="flex cursor-pointer items-center justify-between text-xs font-medium text-gray-900">
                        <span className="flex items-center gap-2 font-mono">
                          <Database className="h-3.5 w-3.5 text-blue-600" />
                          {tc.tool}
                          <span className="rounded bg-white px-1.5 py-0.5 text-[10px] text-gray-500 ring-1 ring-gray-200">
                            {tc.server || 'mcp'}
                          </span>
                        </span>
                        <span className="font-mono text-gray-400">{tc.latency_ms}ms</span>
                      </summary>
                      <pre className="mt-2.5 max-h-56 overflow-auto rounded-lg bg-white p-3 font-mono text-xs text-gray-700 ring-1 ring-gray-200">
                        {JSON.stringify({ arguments: tc.arguments, result: tc.result }, null, 2).slice(0, 1400)}
                      </pre>
                    </details>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
