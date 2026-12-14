import { useEffect, useState } from 'react'
import {
  BookOpen,
  ChevronRight,
  Database,
  ExternalLink,
  Inbox,
  LayoutDashboard,
  Menu,
  MessageSquareText,
  SlidersHorizontal,
} from 'lucide-react'
import { api, auth } from './api'
import { AdminLogin, SystemStatusModal } from './components/AdminSystem'
import { BusinessDataHub } from './components/BusinessDataHub'
import { ChatWorkbench } from './components/ChatWorkbench'
import { DashboardView } from './components/DashboardView'
import { FlowMonitorView } from './components/FlowMonitorView'
import { KnowledgeStudio } from './components/KnowledgeStudio'
import { McpEvalView } from './components/McpEvalView'
import { TicketsView } from './components/TicketsView'

const PROJECT_MANUAL_URL = 'https://gcnmxnk67v98.feishu.cn/docx/N3tjdoxP0oUkZBxk0BwcFbmynzg'

type AdminTab = 'dashboard' | 'sessions' | 'tickets' | 'knowledge' | 'eval' | 'data'

const TAB_META: Record<AdminTab, { group: string; title: string }> = {
  dashboard: { group: '客服运营', title: '运营驾驶舱' },
  sessions: { group: '客服运营', title: '会话质检与人工接管' },
  tickets: { group: '客服运营', title: '转人工与审批工单' },
  knowledge: { group: '知识与策略', title: '知识库与飞书 Wiki' },
  eval: { group: '知识与策略', title: '风控策略与评测' },
  data: { group: '辅助联调', title: '业务数据底座' },
}

function AdminPortal({ onLogout }: { onLogout: () => void }) {
  const [statusOpen, setStatusOpen] = useState(false)
  const [mobileNavOpen, setMobileNavOpen] = useState(false)
  const [adminTab, setAdminTab] = useState<AdminTab>('dashboard')
  const [pendingHitl, setPendingHitl] = useState(0)
  const [gapCount, setGapCount] = useState(0)
  const [refreshTick, setRefreshTick] = useState(0)

  const refreshMeta = async () => {
    try {
      const [tk, dash] = await Promise.all([api.listTickets(), api.getAdminDashboard()])
      setPendingHitl(tk.tickets.filter((t) => t.status === 'PENDING_APPROVAL').length)
      setGapCount(dash?.kpis?.knowledge_gaps_count || 0)
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    refreshMeta()
    const timer = setInterval(() => {
      refreshMeta()
      setRefreshTick((n) => n + 1)
    }, 5000)
    return () => clearInterval(timer)
  }, [])

  const navGroups: { title: string; items: { id: AdminTab; label: string; icon: any; badge?: number; badgeColor?: string }[] }[] = [
    {
      title: '客服运营',
      items: [
        { id: 'dashboard', label: '运营驾驶舱', icon: LayoutDashboard },
        { id: 'sessions', label: '会话质检与接管', icon: MessageSquareText },
        { id: 'tickets', label: '转人工与审批工单', icon: Inbox, badge: pendingHitl, badgeColor: 'bg-[#F53F3F]' },
      ],
    },
    {
      title: '知识与策略',
      items: [
        { id: 'knowledge', label: '知识库与飞书 Wiki', icon: BookOpen, badge: gapCount, badgeColor: 'bg-[#FF7D00]' },
        { id: 'eval', label: '风控策略与评测', icon: SlidersHorizontal },
      ],
    },
    {
      title: '辅助业务数据',
      items: [{ id: 'data', label: '业务数据底座', icon: Database }],
    },
  ]

  const currentMeta = TAB_META[adminTab]

  return (
    <div className="relative flex h-dvh w-screen overflow-hidden bg-[#F7F8FA] text-[#1D2129]">
      {/* Mobile Nav Backdrop */}
      {mobileNavOpen && (
        <div
          onClick={() => setMobileNavOpen(false)}
          className="fixed inset-0 z-30 bg-black/30 backdrop-blur-[1px] lg:hidden"
        />
      )}

      {/* Airy Light Enterprise Sidebar (Desktop fixed, Mobile slide-over drawer) */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-[236px] shrink-0 flex-col border-r border-[#E8EAEF] bg-[#FAFAFB] select-none transition-transform duration-200 lg:static lg:w-[228px] lg:translate-x-0 ${
          mobileNavOpen ? 'translate-x-0 shadow-2xl' : '-translate-x-full'
        }`}
      >
        <div className="flex h-[56px] items-center gap-2.5 border-b border-[#ECEEF2] px-4">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#1D2129] text-[13px] font-semibold text-white shadow-xs">
            深
          </div>
          <div className="min-w-0">
            <div className="truncate text-[14px] font-semibold tracking-tight text-[#1D2129]">深域智服</div>
            <div className="truncate text-[11px] text-[#86909C]">Agentic 服务中枢</div>
          </div>
        </div>

        <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
          {navGroups.map((grp) => (
            <div key={grp.title}>
              <div className="mb-1.5 px-2.5 text-[11px] font-medium tracking-wide text-[#86909C]">
                {grp.title}
              </div>
              <div className="space-y-0.5">
                {grp.items.map((item) => {
                  const Icon = item.icon
                  const active = adminTab === item.id
                  return (
                    <button
                      key={item.id}
                      onClick={() => {
                        setAdminTab(item.id)
                        setMobileNavOpen(false)
                      }}
                      className={`group flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-[13px] transition-all ${
                        active
                          ? 'bg-white font-medium text-[#1D2129] shadow-[0_1px_2px_rgba(16,24,40,0.06)] ring-1 ring-[#E4E7EC]'
                          : 'text-[#4E5969] hover:bg-[#EFEFF2]/70 hover:text-[#1D2129]'
                      }`}
                    >
                      <span className="flex items-center gap-2.5">
                        <Icon
                          className={`h-4 w-4 ${active ? 'text-[#3370FF]' : 'text-[#86909C] group-hover:text-[#4E5969]'}`}
                        />
                        {item.label}
                      </span>
                      {item.badge !== undefined && item.badge > 0 && (
                        <span
                          className={`tabular-nums rounded-full px-1.5 py-0.5 text-[11px] font-medium leading-none text-white ${
                            item.badgeColor || 'bg-[#F53F3F]'
                          }`}
                        >
                          {item.badge}
                        </span>
                      )}
                    </button>
                  )
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="border-t border-[#ECEEF2] p-3">
          <div
            onClick={() => setStatusOpen(true)}
            title="点击查看系统运行状态 / 备份"
            className="flex cursor-pointer items-center justify-between rounded-lg bg-white px-3 py-2 text-[12px] ring-1 ring-[#ECEEF2] transition hover:ring-[#3370FF]"
          >
            <div className="flex items-center gap-2">
              <span className="h-2 w-2 rounded-full bg-[#00B42A]" />
              <span className="font-medium text-[#4E5969]">接待引擎在线</span>
            </div>
            <span className="font-mono text-[11px] text-[#86909C]">v1.6</span>
          </div>
        </div>
      </aside>

      {/* Main Content Shell */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <header className="flex h-[56px] shrink-0 items-center justify-between gap-2 border-b border-[#E8EAEF] bg-white px-3.5 lg:px-6">
          <div className="flex min-w-0 items-center gap-2 text-[13px]">
            <button
              type="button"
              onClick={() => setMobileNavOpen(true)}
              aria-label="打开后台菜单"
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-[#E4E7EC] text-[#4E5969] hover:bg-[#F7F8FA] lg:hidden"
            >
              <Menu className="h-4 w-4" />
            </button>
            <span className="hidden text-[#86909C] sm:inline">{currentMeta.group}</span>
            <ChevronRight className="hidden h-3.5 w-3.5 text-[#C9CDD4] sm:inline" />
            <span className="truncate font-semibold text-[#1D2129]">{currentMeta.title}</span>
          </div>

          <div className="flex shrink-0 items-center gap-2 lg:gap-3">
            <a
              href={PROJECT_MANUAL_URL}
              target="_blank"
              rel="noreferrer"
              title="查看项目演示说明书（飞书云文档）"
              className="inline-flex items-center gap-1 rounded-lg border border-[#94BFFF] bg-[#EEF4FF] px-2.5 py-1.5 text-[12px] font-semibold text-[#165DFF] transition hover:border-[#3370FF] hover:bg-[#E0ECFF] lg:gap-1.5 lg:px-3"
            >
              <BookOpen className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">项目说明书</span>
              <span className="sm:hidden">说明书</span>
              <ExternalLink className="h-3 w-3" />
            </a>
            <a
              href="/"
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 rounded-lg border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-[12px] font-medium text-[#344054] transition hover:border-[#3370FF] hover:text-[#3370FF] lg:gap-1.5 lg:px-3"
            >
              <span className="hidden sm:inline">客户咨询前台</span>
              <span className="sm:hidden">前台</span>
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
            <div className="hidden h-4 w-px bg-[#E8EAEF] sm:block" />
            <div className="hidden items-center gap-2 sm:flex">
              <div className="flex h-7 w-7 items-center justify-center rounded-full bg-[#EEF4FF] text-[12px] font-semibold text-[#3370FF]">
                客
              </div>
              <div className="text-[12px] leading-tight">
                <div className="font-medium text-[#1D2129]">客服主管</div>
                <div className="text-[11px] text-[#86909C]">运营管理</div>
              </div>
            </div>
          </div>
        </header>

        <main className="flex min-h-0 flex-1 flex-col overflow-hidden">
          {adminTab === 'dashboard' && (
            <DashboardView refreshSignal={refreshTick} onNavigate={(t) => setAdminTab(t)} />
          )}
          {adminTab === 'sessions' && <FlowMonitorView refreshSignal={refreshTick} />}
          {adminTab === 'tickets' && <TicketsView refreshSignal={refreshTick} />}
          {adminTab === 'knowledge' && <KnowledgeStudio />}
          {adminTab === 'eval' && <McpEvalView />}
          {adminTab === 'data' && <BusinessDataHub />}
        </main>
      </div>
      {statusOpen && <SystemStatusModal onClose={() => setStatusOpen(false)} onLogout={onLogout} />}
    </div>
  )
}

function AdminGate() {
  const [state, setState] = useState<'checking' | 'login' | 'ok'>('checking')

  const check = async () => {
    try {
      const st = await api.authStatus()
      if (!st.auth_enabled) return setState('ok')
      if (!auth.getToken()) return setState('login')
      // Validate the stored token against a protected endpoint
      await api.getAdminDashboard()
      setState('ok')
    } catch {
      setState('login')
    }
  }

  useEffect(() => {
    check()
    const onExpired = () => setState('login')
    window.addEventListener('sy-auth-required', onExpired)
    return () => window.removeEventListener('sy-auth-required', onExpired)
  }, [])

  if (state === 'checking') return <div className="flex h-screen items-center justify-center text-[13px] text-[#86909C]">加载中…</div>
  if (state === 'login') return <AdminLogin onSuccess={() => setState('ok')} />
  return <AdminPortal onLogout={() => setState('login')} />
}

export default function App() {
  const isAdmin = window.location.pathname.startsWith('/admin')
  return isAdmin ? <AdminGate /> : <ChatWorkbench />
}
