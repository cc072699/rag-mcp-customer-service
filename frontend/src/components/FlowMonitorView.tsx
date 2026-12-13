import { useEffect, useState } from 'react'
import { Headphones, RefreshCw, Search, Send, X } from 'lucide-react'
import { api } from '../api'
import type { TakeoverState } from '../types'

interface Props {
  refreshSignal: number
}

function formatCountdown(sec: number): string {
  const s = Math.max(0, Math.floor(sec))
  const m = Math.floor(s / 60)
  const r = s % 60
  return `${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`
}

export function FlowMonitorView({ refreshSignal }: Props) {
  const [sessions, setSessions] = useState<any[]>([])
  const [selectedSessionId, setSelectedSessionId] = useState<string | null>(null)
  const [messages, setMessages] = useState<any[]>([])
  const [takeover, setTakeover] = useState<TakeoverState | null>(null)
  const [selectedMsgId, setSelectedMsgId] = useState<string | null>(null)
  const [kw, setKw] = useState('')
  const [humanText, setHumanText] = useState('')
  const [sending, setSending] = useState(false)
  const [takeoverBusy, setTakeoverBusy] = useState(false)
  const [loading, setLoading] = useState(false)
  const [toast, setToast] = useState<string | null>(null)

  const loadSessions = async (silent = false) => {
    if (!silent) setLoading(true)
    try {
      const res = await api.listAdminSessions(40)
      const list = res.sessions || []
      setSessions(list)
      if (!selectedSessionId && list.length > 0) {
        setSelectedSessionId(list[0].session_id)
      }
    } finally {
      if (!silent) setLoading(false)
    }
  }

  const loadHistory = async (sid: string) => {
    const res = await api.getChatHistory(sid)
    const msgs = res.messages || []
    setMessages(msgs)
    setTakeover(res.takeover || null)
    const lastAssistant = [...msgs].reverse().find((m) => m.role === 'assistant')
    setSelectedMsgId((prev) => prev || lastAssistant?.id || null)
  }

  useEffect(() => {
    loadSessions()
  }, [refreshSignal])

  useEffect(() => {
    if (selectedSessionId) {
      setSelectedMsgId(null)
      loadHistory(selectedSessionId)
    }
  }, [selectedSessionId, refreshSignal])

  // Real-time 3-second polling so human agent sees incoming customer messages immediately
  useEffect(() => {
    if (!selectedSessionId) return
    const timer = setInterval(() => {
      loadHistory(selectedSessionId).catch(() => {})
      loadSessions(true).catch(() => {})
    }, 3000)
    return () => clearInterval(timer)
  }, [selectedSessionId])

  // Smooth 1s countdown tick for active human takeover
  useEffect(() => {
    if (!takeover?.active) return
    const tick = setInterval(() => {
      setTakeover((prev) =>
        prev?.active ? { ...prev, remaining_seconds: Math.max(0, (prev.remaining_seconds || 0) - 1) } : prev
      )
    }, 1000)
    return () => clearInterval(tick)
  }, [takeover?.active])

  const handleToggleTakeover = async (nextActive: boolean) => {
    if (!selectedSessionId || takeoverBusy) return
    setTakeoverBusy(true)
    try {
      if (nextActive) {
        await api.startHumanTakeover(selectedSessionId, 'agent', '客服主管')
        setToast('已接管该会话，AI 自动回复已静音（3 分钟无新消息自动退回 AI）')
      } else {
        await api.stopHumanTakeover(selectedSessionId, 'agent')
        setToast('已结束人工接管，会话交回 AI 智能顾问')
      }
      setTimeout(() => setToast(null), 3000)
      await loadHistory(selectedSessionId)
      await loadSessions(true)
    } finally {
      setTakeoverBusy(false)
    }
  }

  const handleHumanSend = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedSessionId || !humanText.trim()) return
    setSending(true)
    try {
      await api.sendHumanReply(selectedSessionId, humanText.trim(), '客服主管')
      setHumanText('')
      setToast('人工坐席回复已发送，AI 自动回复已暂停（3 分钟无新消息自动切回）')
      setTimeout(() => setToast(null), 2800)
      await loadHistory(selectedSessionId)
      await loadSessions(true)
    } finally {
      setSending(false)
    }
  }

  const filtered = sessions.filter((s) => {
    const q = kw.trim().toLowerCase()
    if (!q) return true
    return (
      String(s.customer_name || '').toLowerCase().includes(q) ||
      String(s.last_message || '').toLowerCase().includes(q) ||
      String(s.session_id || '').toLowerCase().includes(q)
    )
  })

  const activeSession = sessions.find((s) => s.session_id === selectedSessionId) || null
  const activeMsg = messages.find((m) => m.id === selectedMsgId) || [...messages].reverse().find((m) => m.role === 'assistant') || null

  return (
    <div className="flex h-full min-h-0 flex-1 flex-col overflow-hidden p-5">
      {toast && (
        <div className="mb-3 shrink-0 rounded-md border border-[#aff0b5] bg-[#e8ffea] px-3.5 py-2 text-[12px] text-[#009a29]">
          {toast}
        </div>
      )}

      <div className="flex min-h-0 flex-1 overflow-hidden rounded-lg border border-[#e5e6eb] bg-white">
        {/* Left: Grouped Multi-Turn Sessions (Full width on mobile when no session opened) */}
        <aside
          className={`${
            selectedSessionId ? 'hidden lg:flex' : 'flex'
          } w-full shrink-0 flex-col border-r border-[#e5e6eb] lg:w-[280px]`}
        >
          <div className="flex items-center gap-2 border-b border-[#e5e6eb] p-3">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#86909c]" />
              <input
                value={kw}
                onChange={(e) => setKw(e.target.value)}
                placeholder="筛选客户或会话内容"
                className="h-8 w-full rounded-md border border-[#e5e6eb] bg-[#f7f8fa] pl-8 pr-2.5 text-[12px] outline-none focus:border-[#165dff] focus:bg-white"
              />
            </div>
            <button
              onClick={() => loadSessions()}
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-[#e5e6eb] text-[#4e5969] hover:border-[#c9cdd4]"
              title="刷新会话"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            </button>
          </div>

          <div className="flex-1 divide-y divide-[#f0f1f5] overflow-y-auto">
            {filtered.length === 0 ? (
              <div className="py-16 text-center text-[12px] text-[#86909c]">暂无客户咨询会话</div>
            ) : (
              filtered.map((s) => {
                const selected = selectedSessionId === s.session_id
                return (
                  <button
                    key={s.session_id}
                    onClick={() => setSelectedSessionId(s.session_id)}
                    className={`relative block w-full px-3.5 py-3 text-left transition-colors ${
                      selected ? 'bg-[#f2f6ff]' : 'hover:bg-[#f7f8fa]'
                    }`}
                  >
                    {selected && <span className="absolute top-0 bottom-0 left-0 w-[3px] bg-[#165dff]" />}
                    <div className="flex items-center justify-between gap-2 text-[12px]">
                      <span className="truncate font-medium text-[#1d2129]">{s.customer_name}</span>
                      <span className="tabular-nums shrink-0 font-mono text-[11px] text-[#86909c]">{s.last_time}</span>
                    </div>
                    <div className="mt-1 truncate text-[12px] text-[#4e5969]">{s.last_message}</div>
                    <div className="tabular-nums mt-1.5 flex items-center gap-2 text-[11px] text-[#86909c]">
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          s.takeover_active ? 'animate-pulse bg-[#00b42a]' : s.has_alert ? 'bg-[#f53f3f]' : s.has_human_reply ? 'bg-[#165dff]' : 'bg-[#00b42a]'
                        }`}
                      />
                      <span>{s.turns} 轮</span>
                      {s.tool_calls_count > 0 && <span>· {s.tool_calls_count} 次查库</span>}
                      {s.takeover_active ? (
                        <span className="rounded bg-[#e8ffea] px-1.5 py-0.5 font-medium text-[#009a29]">
                          人工接管中 {formatCountdown(s.takeover_remaining_seconds || 0)}
                        </span>
                      ) : (
                        s.has_human_reply && <span className="text-[#165dff]">· 人工介入</span>
                      )}
                    </div>
                  </button>
                )
              })
            )}
          </div>
        </aside>

        {/* Center: Full Multi-Turn Transcript + Human Takeover Input */}
        <section
          className={`${
            selectedSessionId ? 'flex' : 'hidden lg:flex'
          } min-w-0 flex-1 flex-col border-r border-[#e5e6eb] bg-[#fafbfc]`}
        >
          <div className="flex min-h-12 shrink-0 flex-wrap items-center justify-between gap-2 border-b border-[#e5e6eb] bg-white px-3 py-2 lg:px-4">
            <div className="flex min-w-0 items-center gap-2">
              <button
                type="button"
                onClick={() => setSelectedSessionId(null)}
                className="rounded border border-[#e5e6eb] px-2 py-0.5 text-[11px] text-[#4e5969] hover:bg-[#f7f8fa] lg:hidden"
              >
                ← 列表
              </button>
              <span className="truncate text-[13px] font-medium text-[#1d2129]">
                {activeSession ? `${activeSession.customer_name} 的完整会话` : '请选择左侧会话'}
              </span>
              {activeSession && (
                <span className="hidden font-mono text-[11px] text-[#86909c] sm:inline">{activeSession.session_id}</span>
              )}
            </div>
            {activeSession && (
              <div className="flex items-center gap-2">
                {takeover?.active ? (
                  <>
                    <span className="tabular-nums inline-flex items-center gap-1.5 rounded-md border border-[#aff0b5] bg-[#e8ffea] px-2.5 py-1 text-[11px] font-medium text-[#009a29]">
                      <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-[#00b42a]" />
                      AI 已静音 · 剩余 {formatCountdown(takeover.remaining_seconds)}
                    </span>
                    <button
                      disabled={takeoverBusy}
                      onClick={() => handleToggleTakeover(false)}
                      className="inline-flex h-7 items-center gap-1 rounded-md border border-[#ffcf8b] bg-[#fff7e8] px-2.5 text-[11px] font-medium text-[#d25f00] hover:bg-[#ffecd0] disabled:opacity-50"
                    >
                      <X className="h-3 w-3" /> 结束接管（交回 AI）
                    </button>
                  </>
                ) : (
                  <button
                    disabled={takeoverBusy}
                    onClick={() => handleToggleTakeover(true)}
                    className="inline-flex h-7 items-center gap-1 rounded-md border border-[#bedaff] bg-[#e8f3ff] px-2.5 text-[11px] font-medium text-[#165dff] hover:bg-[#d6e8ff] disabled:opacity-50"
                  >
                    <Headphones className="h-3 w-3" /> 接管会话（暂停 AI）
                  </button>
                )}
              </div>
            )}
          </div>

          <div className="flex-1 space-y-3 overflow-y-auto p-4">
            {messages.length === 0 ? (
              <div className="flex h-full items-center justify-center text-[13px] text-[#86909c]">
                暂无对话消息记录
              </div>
            ) : (
              messages.map((m) => {
                if (m.role === 'system' || m.is_system) {
                  return (
                    <div key={m.id} className="flex justify-center">
                      <span className="rounded-full bg-[#f2f3f5] px-3 py-1 text-[11px] text-[#86909c]">
                        {m.content}
                      </span>
                    </div>
                  )
                }
                if (m.role === 'user') {
                  return (
                    <div key={m.id} className="flex justify-start">
                      <div className="max-w-[80%] rounded-lg border border-[#e5e6eb] bg-white px-3.5 py-2.5 text-[13px] text-[#1d2129]">
                        <div className="mb-1 flex items-center gap-2 text-[11px] text-[#86909c]">
                          <span className="font-medium text-[#4e5969]">客户</span>
                          <span className="font-mono">{m.created_at}</span>
                        </div>
                        <div className="whitespace-pre-wrap leading-relaxed">{m.content}</div>
                      </div>
                    </div>
                  )
                }
                const isSelected = activeMsg?.id === m.id
                return (
                  <div key={m.id} className="flex justify-end">
                    <div
                      onClick={() => setSelectedMsgId(m.id)}
                      className={`max-w-[82%] cursor-pointer rounded-lg border px-3.5 py-2.5 text-[13px] transition ${
                        m.is_human
                          ? 'border-[#bedaff] bg-[#e8f3ff] text-[#1d2129]'
                          : isSelected
                            ? 'border-[#165dff] bg-white text-[#1d2129] ring-2 ring-[#165dff]/15'
                            : 'border-[#e5e6eb] bg-white text-[#1d2129] hover:border-[#c9cdd4]'
                      }`}
                    >
                      <div className="mb-1 flex items-center justify-between gap-4 text-[11px] text-[#86909c]">
                        <span className={`font-medium ${m.is_human ? 'text-[#165dff]' : 'text-[#4e5969]'}`}>
                          {m.is_human ? '人工坐席接管回复' : '智能客服回复'}
                        </span>
                        <span className="tabular-nums font-mono">
                          {m.created_at}
                          {!m.is_human && m.trace ? ` · ${m.trace.latency_ms}ms` : ''}
                        </span>
                      </div>
                      <div className="whitespace-pre-wrap leading-relaxed">{m.content}</div>
                    </div>
                  </div>
                )
              })
            )}
          </div>

          {/* Human Agent Takeover Bar */}
          {selectedSessionId && (
            <form onSubmit={handleHumanSend} className="shrink-0 border-t border-[#e5e6eb] bg-white p-3">
              <div className="mb-1.5 flex items-center justify-between text-[11px] text-[#86909c]">
                <span>人工坐席接管发送（提交后直接写入该客户会话，前台实时可见）</span>
              </div>
              <div className="flex gap-2">
                <input
                  value={humanText}
                  onChange={(e) => setHumanText(e.target.value)}
                  placeholder="输入人工客服补充回复或核实结论…"
                  className="h-9 flex-1 rounded-md border border-[#e5e6eb] bg-[#f7f8fa] px-3 text-[13px] text-[#1d2129] outline-none focus:border-[#165dff] focus:bg-white"
                />
                <button
                  type="submit"
                  disabled={sending || !humanText.trim()}
                  className="inline-flex h-9 items-center gap-1.5 rounded-md bg-[#165dff] px-4 text-[12px] font-medium text-white hover:bg-[#0e42d2] disabled:opacity-50"
                >
                  <Send className="h-3.5 w-3.5" />
                  {sending ? '发送中' : '人工发送'}
                </button>
              </div>
            </form>
          )}
        </section>

        {/* Right: Turn QA & Tool Trace Inspector */}
        <aside className="hidden w-[340px] shrink-0 flex-col overflow-y-auto bg-white p-4 xl:flex">
          <div className="mb-3 border-b border-[#f0f1f5] pb-2.5 text-[13px] font-medium text-[#1d2129]">
            单轮质检与执行追踪
          </div>

          {!activeMsg || !activeMsg.trace ? (
            <div className="py-12 text-center text-[12px] text-[#86909c]">点击中间任意回复查看质检详情</div>
          ) : (
            <div className="space-y-4 text-[12px]">
              <div className="grid grid-cols-2 gap-2.5">
                <div className="rounded bg-[#f7f8fa] p-2.5">
                  <div className="text-[11px] text-[#86909c]">响应主体 / 模型</div>
                  <div className="mt-0.5 truncate font-mono font-medium text-[#1d2129]">
                    {activeMsg.trace.model_used || '--'}
                  </div>
                </div>
                <div className="rounded bg-[#f7f8fa] p-2.5">
                  <div className="text-[11px] text-[#86909c]">知识置信度</div>
                  <div className="tabular-nums mt-0.5 font-mono font-medium text-[#165dff]">
                    {(Number(activeMsg.trace.rag_max_confidence || 0) * 100).toFixed(1)}%
                  </div>
                </div>
                <div className="rounded bg-[#f7f8fa] p-2.5">
                  <div className="text-[11px] text-[#86909c]">响应耗时</div>
                  <div className="tabular-nums mt-0.5 font-mono font-medium text-[#1d2129]">
                    {activeMsg.trace.latency_ms} ms
                  </div>
                </div>
                <div className="rounded bg-[#f7f8fa] p-2.5">
                  <div className="text-[11px] text-[#86909c]">本次模型成本</div>
                  <div className="tabular-nums mt-0.5 font-mono font-medium text-[#009a29]">
                    ¥{Number(activeMsg.trace.cost_cny || 0).toFixed(4)}
                  </div>
                </div>
              </div>

              <div>
                <div className="mb-2 font-medium text-[#4e5969]">执行节点</div>
                <ol className="space-y-2 border-l border-[#e5e6eb] pl-3.5 text-[12px] text-[#4e5969]">
                  <li className="relative">
                    <span className="absolute -left-[18px] top-1.5 h-1.5 w-1.5 rounded-full bg-[#00b42a]" />
                    命中规则：{activeMsg.trace.skill_used || '通用接待'} · {activeMsg.trace.sentiment_label || '常规'}
                  </li>
                  {(activeMsg.trace.check_steps || []).map((st: string, i: number) => (
                    <li key={i} className="relative">
                      <span className="absolute -left-[18px] top-1.5 h-1.5 w-1.5 rounded-full bg-[#165dff]" />
                      {st}
                    </li>
                  ))}
                </ol>
              </div>

              <div>
                <div className="mb-2 font-medium text-[#4e5969]">
                  MCP 工具调用 ({(activeMsg.trace.tool_calls || []).length})
                </div>
                {(activeMsg.trace.tool_calls || []).length === 0 ? (
                  <div className="rounded bg-[#f7f8fa] py-3 text-center text-[11px] text-[#86909c]">
                    未调用外部或业务工具
                  </div>
                ) : (
                  <div className="space-y-2">
                    {(activeMsg.trace.tool_calls || []).map((tc: any, idx: number) => (
                      <details key={idx} className="rounded border border-[#e5e6eb]">
                        <summary className="flex cursor-pointer items-center justify-between px-2.5 py-2 text-[11px] hover:bg-[#f7f8fa]">
                          <span className="font-mono font-medium text-[#1d2129]">{tc.tool}</span>
                          <span className="tabular-nums font-mono text-[#86909c]">{tc.latency_ms}ms</span>
                        </summary>
                        <pre className="max-h-44 overflow-auto border-t border-[#f0f1f5] bg-[#fafbfc] p-2 font-mono text-[10px] text-[#4e5969]">
                          {JSON.stringify({ arguments: tc.arguments, result: tc.result }, null, 2).slice(0, 1200)}
                        </pre>
                      </details>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </aside>
      </div>
    </div>
  )
}
