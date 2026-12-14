import { useEffect, useRef, useState } from 'react'
import { BookOpen, Camera, ExternalLink, Headphones, Menu, MessageSquare, Plus, Send, ThumbsDown, ThumbsUp, Trash2, X } from 'lucide-react'
import { api, mySessions } from '../api'
import type { ChatMessage, TakeoverState } from '../types'
import { GenUICard } from './GenUICard'
import { RichText } from './RichText'

const PROJECT_MANUAL_URL = 'https://gcnmxnk67v98.feishu.cn/docx/N3tjdoxP0oUkZBxk0BwcFbmynzg'

function formatCountdown(sec: number): string {
  const s = Math.max(0, Math.floor(sec))
  const m = Math.floor(s / 60)
  const r = s % 60
  return `${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`
}

interface SavedSession {
  session_id: string
  title: string
  preview: string
  updated_at: string
}

const STORAGE_ACTIVE_KEY = 'sy_active_session_id'

function newSessionId(): string {
  const rnd = typeof crypto !== 'undefined' && 'randomUUID' in crypto ? crypto.randomUUID().replace(/-/g, '').slice(0, 16) : Math.random().toString(36).slice(2, 18)
  return `chat-${rnd}`
}

const STARTER_QUESTIONS = [
  {
    label: '深圳南山同城闪送 Pocket 3 + 天气',
    text: '我在深圳南山科技园，想租一台大疆 Pocket 3 全能套装，能同城 2 小时闪送吗？顺便看下今天天气适不适合外拍。',
  },
  {
    label: '查租机闪送超时赔付',
    text: '帮我查一下订单 SY-20261210-8841 的 Pocket 3 闪送怎么还没到？超时有补偿吗？',
  },
  {
    label: '微单大额退租人工审批',
    text: '订单 SY-20261208-7720 的索尼 A7M4 拍摄改期了，我要申请提前退租并退还 ¥780！',
  },
  {
    label: '企业展会 12 台 MacBook 团租',
    text: '我们公司展会想批量租借 12 台 MacBook Pro 14，需要开 6% 增值税专票并配备用机，麻烦报个团租价。',
  },
  {
    label: '演唱会租机推荐与安心保',
    text: '周末去看演唱会租三星 S24 Ultra 好用吗？芝麻信用免押要多少分，买了安心保摔了怎么赔？',
  },
]

export function ChatWorkbench() {
  const [sessions, setSessions] = useState<SavedSession[]>([])
  const [activeId, setActiveId] = useState<string>(() => {
    return localStorage.getItem(STORAGE_ACTIVE_KEY) || newSessionId()
  })
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [historyLoading, setHistoryLoading] = useState(true)
  const [takeover, setTakeover] = useState<TakeoverState | null>(null)
  const [takeoverBusy, setTakeoverBusy] = useState(false)
  const [catalogOpen, setCatalogOpen] = useState(false)
  const [catalogItems, setCatalogItems] = useState<any[]>([])
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)

  const refreshSessions = async () => {
    try {
      const res = await api.listChatSessions()
      setSessions(res.sessions || [])
      return res.sessions || []
    } catch {
      return []
    }
  }

  const loadHistory = async (sid: string) => {
    setHistoryLoading(true)
    try {
      const res = await api.getChatHistory(sid)
      setMessages(res.messages || [])
      setTakeover(res.takeover || null)
    } catch {
      setMessages([])
      setTakeover(null)
    } finally {
      setHistoryLoading(false)
    }
  }

  // Initial load: restore persisted sessions & active thread from SQLite!
  useEffect(() => {
    ;(async () => {
      const list = await refreshSessions()
      const savedId = localStorage.getItem(STORAGE_ACTIVE_KEY)
      const targetId = savedId || (list[0]?.session_id ?? activeId)
      setActiveId(targetId)
      localStorage.setItem(STORAGE_ACTIVE_KEY, targetId)
      await loadHistory(targetId)
    })()
  }, [])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages.length])

  // Real-time sync for Human Agent Takeover messages & 3-min auto-exit state
  useEffect(() => {
    if (!activeId || loading || historyLoading) return
    const intervalMs = takeover?.active ? 2500 : 4000
    const timer = setInterval(async () => {
      try {
        const res = await api.getChatHistory(activeId)
        const remote = res.messages || []
        if (remote.length !== messages.length) {
          setMessages(remote)
        }
        if (res.takeover) {
          setTakeover(res.takeover)
        }
      } catch {
        // ignore transient poll error
      }
    }, intervalMs)
    return () => clearInterval(timer)
  }, [activeId, loading, historyLoading, messages.length, takeover?.active])

  // Smooth 1-second local countdown while in human takeover
  useEffect(() => {
    if (!takeover?.active) return
    const tick = setInterval(() => {
      setTakeover((prev) => {
        if (!prev?.active) return prev
        const nextSec = Math.max(0, (prev.remaining_seconds || 0) - 1)
        return { ...prev, remaining_seconds: nextSec }
      })
    }, 1000)
    return () => clearInterval(tick)
  }, [takeover?.active])

  const handleStartHuman = async () => {
    if (!activeId || takeoverBusy) return
    setTakeoverBusy(true)
    try {
      const res = await api.startHumanTakeover(activeId, 'customer', '客服主管', '在线顾客', '客户点击前台转人工按钮')
      if (res.takeover) setTakeover(res.takeover)
      const hist = await api.getChatHistory(activeId)
      setMessages(hist.messages || [])
      refreshSessions()
    } finally {
      setTakeoverBusy(false)
    }
  }

  const handleStopHuman = async () => {
    if (!activeId || takeoverBusy) return
    setTakeoverBusy(true)
    try {
      const res = await api.stopHumanTakeover(activeId, 'customer', '在线顾客')
      if (res.takeover) setTakeover(res.takeover)
      const hist = await api.getChatHistory(activeId)
      setMessages(hist.messages || [])
      refreshSessions()
    } finally {
      setTakeoverBusy(false)
    }
  }

  const openCatalog = async () => {
    setCatalogOpen(true)
    if (catalogItems.length === 0) {
      try {
        const res = await api.listCatalog()
        setCatalogItems(res.products || [])
      } catch {
        // ignore
      }
    }
  }

  const handleSelectSession = async (sid: string) => {
    setActiveId(sid)
    localStorage.setItem(STORAGE_ACTIVE_KEY, sid)
    setMobileMenuOpen(false)
    await loadHistory(sid)
  }

  const handleNewChat = () => {
    const newId = newSessionId()
    setActiveId(newId)
    localStorage.setItem(STORAGE_ACTIVE_KEY, newId)
    setMessages([])
    setTakeover(null)
    setMobileMenuOpen(false)
  }

  const handleDeleteSession = async (e: React.MouseEvent, sid: string) => {
    e.stopPropagation()
    await api.deleteChatHistory(sid)
    mySessions.remove(sid)
    const nextList = await refreshSessions()
    if (sid === activeId) {
      if (nextList.length > 0) {
        await handleSelectSession(nextList[0].session_id)
      } else {
        handleNewChat()
      }
    }
  }

  const sendMessage = async (text?: string) => {
    const query = (text ?? input).trim()
    if (!query || loading) return
    setInput('')
    setLoading(true)
    mySessions.add(activeId)

    const visibleUserText = query.replace(/\s*\[GPS:[^\]]+\]\s*/gi, '').trim() || '已授权当前定位，帮我查最近门店距离'
    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: 'user',
      content: visibleUserText,
    }

    // If session is already in human takeover mode, AI stays silent — only send customer message!
    if (takeover?.active) {
      setMessages((prev) => [...prev, userMsg])
      try {
        await api.chatStream(
          query,
          activeId,
          [],
          {
            onDone: (payload) => {
              if (payload.takeover_state) {
                setTakeover(payload.takeover_state)
              }
              refreshSessions()
            },
          },
          '在线顾客'
        )
      } finally {
        setLoading(false)
      }
      return
    }

    const assistantId = `a-${Date.now() + 1}`
    const placeholder: ChatMessage = {
      id: assistantId,
      role: 'assistant',
      content: '',
      ui_cards: [],
      citations: [],
      streaming: true,
    }

    const history = messages
      .filter((m) => m.role === 'user' || m.role === 'assistant')
      .slice(-6)
      .map((m) => ({ role: m.role, content: m.content }))
    setMessages((prev) => [...prev, userMsg, placeholder])

    try {
      await api.chatStream(
        query,
        activeId,
        history,
        {
          onCard: (card) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId ? { ...m, ui_cards: [...(m.ui_cards || []), card] } : m
              )
            )
          },
          onToken: (delta) => {
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantId ? { ...m, content: m.content + delta } : m))
            )
          },
          onDone: (payload) => {
            if (payload.takeover_state) {
              setTakeover(payload.takeover_state)
            }
            if (payload.human_takeover && !payload.reply) {
              setMessages((prev) => prev.filter((m) => m.id !== assistantId))
              refreshSessions()
              return
            }
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? {
                      ...m,
                      content: payload.reply,
                      citations: payload.citations || [],
                      ui_cards: payload.ui_cards || [],
                      trace: payload.trace,
                      streaming: false,
                    }
                  : m
              )
            )
            refreshSessions()
          },
        },
        '在线顾客'
      )
    } catch (err: any) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantId
            ? { ...m, content: `暂时无法连接顾问服务：${err?.message || '请稍后重试'}`, streaming: false }
            : m
        )
      )
    } finally {
      setLoading(false)
    }
  }

  const handleFeedback = async (msg: ChatMessage, idx: number, rating: 'helpful' | 'unhelpful') => {
    const prevUser = messages
      .slice(0, idx)
      .reverse()
      .find((m) => m.role === 'user')
    await api.submitFeedback(msg, prevUser?.content || '', activeId, rating)
    setMessages((prev) => prev.map((m) => (m.id === msg.id ? { ...m, feedback: rating } : m)))
  }

  return (
    <div className="relative flex h-dvh w-screen overflow-hidden bg-[#f7f8fa] text-gray-900">
      {/* Mobile Sidebar Backdrop */}
      {mobileMenuOpen && (
        <div
          onClick={() => setMobileMenuOpen(false)}
          className="fixed inset-0 z-30 bg-black/30 backdrop-blur-[1px] md:hidden"
        />
      )}

      {/* Left: Clean Persisted Chat History Sidebar (Desktop fixed, Mobile slide-over drawer) */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-72 shrink-0 flex-col border-r border-gray-200/80 bg-white transition-transform duration-200 md:static md:w-68 md:translate-x-0 ${
          mobileMenuOpen ? 'translate-x-0 shadow-2xl' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between px-4 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#1D2129] text-sm font-bold text-white">
              深
            </div>
            <div>
              <div className="text-[15px] font-semibold text-gray-900">深域智服</div>
              <div className="text-xs text-gray-400">Agentic 智能顾问 · 7×24h</div>
            </div>
          </div>
          <button
            onClick={handleNewChat}
            title="新建咨询"
            className="flex h-8 w-8 items-center justify-center rounded-lg border border-gray-200 text-gray-600 transition hover:border-blue-300 hover:bg-blue-50 hover:text-blue-600"
          >
            <Plus className="h-4 w-4" />
          </button>
        </div>

        <div className="px-4 pb-2 text-xs font-medium text-gray-400">历史咨询记录</div>

        <div className="flex-1 space-y-1 overflow-y-auto px-2.5 pb-4">
          {sessions.length === 0 ? (
            <div className="px-3 py-8 text-center text-xs text-gray-400">暂无历史咨询，发送消息后自动永久保存</div>
          ) : (
            sessions.map((s) => {
              const active = s.session_id === activeId
              return (
                <div
                  key={s.session_id}
                  onClick={() => handleSelectSession(s.session_id)}
                  className={`group flex cursor-pointer items-center justify-between gap-2 rounded-xl px-3 py-2.5 transition ${
                    active ? 'bg-blue-50 text-blue-700' : 'text-gray-700 hover:bg-gray-50'
                  }`}
                >
                  <div className="flex min-w-0 items-center gap-2.5">
                    <MessageSquare className={`h-4 w-4 shrink-0 ${active ? 'text-blue-600' : 'text-gray-400'}`} />
                    <div className="min-w-0">
                      <div className="truncate text-[13px] font-medium">{s.title}</div>
                      <div className="text-[11px] text-gray-400">{s.updated_at}</div>
                    </div>
                  </div>
                  <button
                    onClick={(e) => handleDeleteSession(e, s.session_id)}
                    title="删除记录"
                    className="hidden rounded p-1 text-gray-400 hover:bg-red-50 hover:text-red-500 group-hover:block"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              )
            })
          )}
        </div>

        {/* Prominent Project Manual + Merchant Portal Links */}
        <div className="space-y-1.5 border-t border-gray-100 p-3">
          <a
            href={PROJECT_MANUAL_URL}
            target="_blank"
            rel="noreferrer"
            className="flex items-center justify-between rounded-xl border border-blue-200 bg-blue-50/80 px-3 py-2.5 text-xs font-semibold text-blue-700 transition hover:border-blue-300 hover:bg-blue-100/80"
          >
            <span className="inline-flex items-center gap-1.5">
              <BookOpen className="h-3.5 w-3.5 text-blue-600" />
              项目演示说明书
            </span>
            <ExternalLink className="h-3.5 w-3.5 text-blue-500" />
          </a>
          <a
            href="/admin"
            target="_blank"
            rel="noreferrer"
            className="flex items-center justify-between rounded-xl px-3 py-2 text-xs text-gray-500 transition hover:bg-gray-50 hover:text-gray-900"
          >
            <span>商家运营后台</span>
            <ExternalLink className="h-3.5 w-3.5" />
          </a>
        </div>
      </aside>

      {/* Main: Spacious Human-Advisor Chat Canvas */}
      <main className="flex min-w-0 flex-1 flex-col bg-[#f7f8fa]">
        <header className="flex items-center justify-between gap-2 border-b border-gray-200/80 bg-white px-3 py-2.5 md:px-7 md:py-3.5">
          <div className="flex min-w-0 items-center gap-2.5 md:gap-3.5">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="打开历史会话"
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-gray-200 text-gray-600 hover:bg-gray-50 md:hidden"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="relative shrink-0">
              <img
                src="/images/agent-avatar.jpg"
                alt="林小夏"
                className="h-9 w-9 rounded-full object-cover md:h-10 md:w-10"
              />
              <span className="absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full bg-emerald-500 ring-2 ring-white" />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-1.5 md:gap-2">
                <span className="truncate text-[15px] font-semibold text-gray-900 md:text-base">林小夏</span>
                <span className="shrink-0 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700 md:px-2.5 md:text-xs">
                  在线
                </span>
              </div>
              <div className="hidden truncate text-[13px] text-gray-500 sm:block">深域智服 · Agentic 数码租机顾问</div>
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-1.5 md:gap-2.5">
            <a
              href={PROJECT_MANUAL_URL}
              target="_blank"
              rel="noreferrer"
              title="查看深域智服 · Agentic 服务中枢项目说明书（飞书云文档）"
              className="inline-flex items-center gap-1 rounded-xl border border-blue-300 bg-blue-50 px-2.5 py-2 text-xs font-semibold text-blue-700 shadow-2xs transition hover:border-blue-400 hover:bg-blue-100 md:gap-1.5 md:px-3.5 md:text-[13px]"
            >
              <BookOpen className="h-3.5 w-3.5 text-blue-600 md:h-4 md:w-4" />
              <span className="hidden sm:inline">项目说明书</span>
              <span className="sm:hidden">说明书</span>
              <ExternalLink className="hidden h-3 w-3 text-blue-500 md:inline" />
            </a>
            {takeover?.active ? (
              <button
                disabled={takeoverBusy}
                onClick={handleStopHuman}
                className="inline-flex items-center gap-1 rounded-xl border border-amber-300 bg-amber-50 px-2.5 py-2 text-xs font-medium text-amber-800 transition hover:bg-amber-100 disabled:opacity-50 md:gap-1.5 md:px-3.5 md:text-[13px]"
              >
                <X className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">结束人工 · 切回 AI</span>
                <span className="sm:hidden">结束人工</span>
              </button>
            ) : (
              <button
                disabled={takeoverBusy}
                onClick={handleStartHuman}
                className="inline-flex items-center gap-1 rounded-xl border border-gray-200 bg-white px-2.5 py-2 text-xs font-medium text-gray-700 transition hover:border-emerald-300 hover:bg-emerald-50 hover:text-emerald-700 disabled:opacity-50 md:gap-1.5 md:px-3.5 md:text-[13px]"
              >
                <Headphones className="h-3.5 w-3.5 text-emerald-600 md:h-4 md:w-4" />
                <span className="hidden sm:inline">转人工客服</span>
                <span className="sm:hidden">人工</span>
              </button>
            )}
            <button
              onClick={openCatalog}
              className="inline-flex items-center gap-1 rounded-xl border border-gray-200 bg-gray-50 px-2.5 py-2 text-xs font-medium text-gray-700 transition hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700 md:gap-1.5 md:px-3.5 md:text-[13px]"
            >
              <Camera className="h-3.5 w-3.5 text-blue-600 md:h-4 md:w-4" />
              <span className="hidden sm:inline">在租器材目录 (12)</span>
              <span className="sm:hidden">器材(12)</span>
            </button>
          </div>
        </header>

        {takeover?.active && (
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-emerald-200 bg-emerald-50/90 px-3 py-2 text-xs text-emerald-900 md:px-7 md:text-[13px]">
            <div className="flex flex-wrap items-center gap-1.5 md:gap-2">
              <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-500" />
              <span className="font-medium">人工服务中（AI 已暂停）</span>
              <span className="tabular-nums rounded bg-white/80 px-2 py-0.5 font-mono text-[11px] text-emerald-700 md:text-xs">
                {formatCountdown(takeover.remaining_seconds)} 后自动切回 AI
              </span>
            </div>
            <button
              disabled={takeoverBusy}
              onClick={handleStopHuman}
              className="text-xs font-medium text-emerald-800 underline underline-offset-2 hover:text-emerald-950"
            >
              自主关闭
            </button>
          </div>
        )}

        {/* Conversation Feed */}
        <div className="flex-1 overflow-y-auto px-3 py-4 md:px-7 md:py-6">
          {historyLoading ? (
            <div className="py-20 text-center text-sm text-gray-400">正在加载历史对话…</div>
          ) : messages.length === 0 ? (
            <div className="mx-auto mt-10 max-w-2xl">
              <div className="rounded-2xl border border-gray-200/80 bg-white p-8 text-center shadow-2xs">
                <img
                  src="/images/agent-avatar.jpg"
                  alt="林小夏"
                  className="mx-auto h-16 w-16 rounded-full object-cover shadow-xs"
                />
                <h1 className="mt-4 text-xl font-semibold text-gray-900">您好，我是您的专属顾问林小夏</h1>
                <p className="mt-2 text-[15px] leading-relaxed text-gray-500">
                  请问有什么可以帮您？我可以为您推荐演唱会/旅拍/办公器材、测算附近门店 2 小时闪送与天气拍摄建议、查租机订单或解答芝麻免押与安心保规则。
                </p>

                <div className="mt-6 flex flex-wrap justify-center gap-2.5">
                  {STARTER_QUESTIONS.map((q) => (
                    <button
                      key={q.label}
                      onClick={() => sendMessage(q.text)}
                      className="rounded-full border border-gray-200 bg-gray-50 px-4 py-2 text-sm text-gray-700 transition hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700"
                    >
                      {q.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <div className="mx-auto max-w-3xl space-y-6">
              {messages.map((msg, idx) => {
                if (msg.role === 'system' || msg.is_system) {
                  return (
                    <div key={msg.id} className="flex justify-center">
                      <span className="rounded-full bg-gray-200/75 px-4 py-1.5 text-xs text-gray-600">
                        {msg.content}
                      </span>
                    </div>
                  )
                }
                return (
                <div
                  key={msg.id}
                  className={`flex items-start gap-3.5 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  {msg.role === 'assistant' && (
                    <img
                      src="/images/agent-avatar.jpg"
                      alt="林小夏"
                      className="mt-0.5 hidden h-9 w-9 shrink-0 rounded-full object-cover sm:block"
                    />
                  )}

                  <div className={`max-w-[94%] space-y-2.5 sm:max-w-[84%] sm:space-y-3 ${msg.role === 'user' ? 'items-end' : 'items-start'}`}>
                    <div
                      className={`rounded-2xl px-5 py-3.5 ${
                        msg.role === 'user'
                          ? 'bg-blue-600 text-[15px] leading-7 text-white'
                          : msg.is_human
                            ? 'border border-emerald-200 bg-emerald-50/70 text-gray-900 shadow-2xs'
                            : 'border border-gray-200/80 bg-white text-gray-800 shadow-2xs'
                      }`}
                    >
                      {msg.is_human && (
                        <div className="mb-1.5 inline-flex items-center gap-1.5 rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-800">
                          <span className="h-1.5 w-1.5 rounded-full bg-emerald-600" />
                          人工客服坐席 · 已接入为您跟进
                        </div>
                      )}
                      {msg.role === 'user' ? (
                        msg.content
                      ) : msg.content ? (
                        <RichText text={msg.content} />
                      ) : (
                        <span className="text-sm text-gray-400">小夏正在为您核实，请稍等片刻…</span>
                      )}
                    </div>

                    {msg.ui_cards && msg.ui_cards.length > 0 && (
                      <div className="space-y-3">
                        {msg.ui_cards.map((card, cIdx) => (
                          <GenUICard key={cIdx} card={card} onSendMessage={(t) => sendMessage(t)} />
                        ))}
                      </div>
                    )}

                    {msg.role === 'assistant' && !msg.streaming && (
                      <div className="flex items-center justify-end gap-1.5 px-1 text-xs text-gray-400">
                        <span>这次回复有帮助吗？</span>
                        <button
                          onClick={() => handleFeedback(msg, idx, 'helpful')}
                          className={`rounded-lg p-1.5 transition ${
                            msg.feedback === 'helpful'
                              ? 'bg-emerald-50 text-emerald-600'
                              : 'hover:bg-gray-200/70 hover:text-gray-600'
                          }`}
                        >
                          <ThumbsUp className="h-3.5 w-3.5" />
                        </button>
                        <button
                          onClick={() => handleFeedback(msg, idx, 'unhelpful')}
                          className={`rounded-lg p-1.5 transition ${
                            msg.feedback === 'unhelpful'
                              ? 'bg-red-50 text-red-600'
                              : 'hover:bg-gray-200/70 hover:text-gray-600'
                          }`}
                        >
                          <ThumbsDown className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    )}
                  </div>

                  {msg.role === 'user' && (
                    <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-blue-100 text-sm font-semibold text-blue-700">
                      我
                    </div>
                  )}
                </div>
                )
              })}
              <div ref={bottomRef} />
            </div>
          )}
        </div>

        {/* Clean Composer */}
        <div className="border-t border-gray-200/80 bg-white px-3 py-3 md:px-7 md:py-4">
          <div className="mx-auto max-w-3xl">
            {messages.length > 0 && (
              <div className="mb-2 flex flex-nowrap gap-2 overflow-x-auto pb-1 md:mb-2.5 md:flex-wrap md:overflow-visible md:pb-0">
                {STARTER_QUESTIONS.slice(0, 4).map((q) => (
                  <button
                    key={q.label}
                    disabled={loading}
                    onClick={() => sendMessage(q.text)}
                    className="shrink-0 rounded-full border border-gray-200 bg-gray-50 px-3 py-1 text-xs text-gray-600 transition hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700 md:px-3.5 md:text-[13px]"
                  >
                    {q.label}
                  </button>
                ))}
              </div>
            )}
            <form
              onSubmit={(e) => {
                e.preventDefault()
                sendMessage()
              }}
              className="flex items-center gap-2 md:gap-3"
            >
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="输入您想咨询的问题…"
                className="min-w-0 flex-1 rounded-xl border border-gray-200 bg-gray-50 px-3.5 py-2.5 text-[14px] text-gray-900 outline-none transition focus:border-blue-500 focus:bg-white md:px-4 md:py-3 md:text-[15px]"
              />
              <button
                type="submit"
                disabled={loading || !input.trim()}
                className="inline-flex shrink-0 items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-blue-700 disabled:opacity-50 md:gap-2 md:px-5 md:py-3"
              >
                <Send className="h-4 w-4" />
                <span>发送</span>
              </button>
            </form>
          </div>
        </div>
      </main>

      {/* Live 12-Device Rental Catalog Slide-Over Drawer */}
      {catalogOpen && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/25 backdrop-blur-[1px]">
          <div className="flex h-full w-full max-w-md flex-col bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-gray-100 px-5 py-4">
              <div>
                <div className="text-[15px] font-semibold text-gray-900">深域租机 · 在租器材目录</div>
                <div className="text-xs text-gray-400">全部实拍真机 · 芝麻 ≥ 650 全额免押 · 3天起85折包邮</div>
              </div>
              <button
                onClick={() => setCatalogOpen(false)}
                className="rounded-lg p-1.5 text-gray-400 hover:bg-gray-100 hover:text-gray-700"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex-1 space-y-3 overflow-y-auto p-4">
              {catalogItems.map((item) => (
                <div
                  key={item.sku}
                  className="flex items-center gap-3.5 rounded-xl border border-gray-100 bg-gray-50/50 p-3 transition hover:border-blue-200 hover:bg-white"
                >
                  <img
                    src={item.image_url}
                    alt={item.name}
                    className="h-16 w-16 shrink-0 rounded-lg border border-gray-100 bg-white object-cover"
                  />
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-[13px] font-semibold text-gray-900">{item.name}</div>
                    <div className="mt-0.5 truncate text-[11px] text-gray-500">{item.fabric}</div>
                    <div className="mt-1.5 flex items-center justify-between">
                      <span className="tabular-nums text-[13px] font-bold text-blue-600">
                        ¥{Number(item.tag_price_cny).toFixed(0)}
                        <span className="text-[11px] font-normal text-gray-400">/天 · 可租 {item.total_stock} 台</span>
                      </span>
                      <button
                        onClick={() => {
                          setCatalogOpen(false)
                          sendMessage(`我想了解 ${item.name}，租 3 天加上安心保一共多少钱？深圳门店现在有货吗？`)
                        }}
                        className="rounded-lg bg-blue-600 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-blue-700"
                      >
                        咨询租借
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
