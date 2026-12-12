import { useEffect, useState } from 'react'
import {
  BookOpen,
  ChevronRight,
  Database,
  ExternalLink,
  Inbox,
  LayoutDashboard,
  MessageSquareText,
  SlidersHorizontal,
} from 'lucide-react'
import { api } from './api'
import { BusinessDataHub } from './components/BusinessDataHub'
import { ChatWorkbench } from './components/ChatWorkbench'
import { DashboardView } from './components/DashboardView'
import { FlowMonitorView } from './components/FlowMonitorView'
import { KnowledgeStudio } from './components/KnowledgeStudio'
import { McpEvalView } from './components/McpEvalView'
import { TicketsView } from './components/TicketsView'

type AdminTab = 'dashboard' | 'sessions' | 'tickets' | 'knowledge' | 'eval' | 'data'

const TAB_META: Record<AdminTab, { group: string; title: string }> = {
  dashboard: { group: '客服运营', title: '客服运营驾驶舱' },
  sessions: { group: '客服运营', title: '会话质检与人工接管' },
  tickets: { group: '客服运营', title: '转人工与审批工单' },
  knowledge: { group: '知识与策略', title: '知识库与未知学习' },
  eval: { group: '知识与策略', title: '风控策略与接入评测' },
  data: { group: '辅助联调', title: '业务数据底座' },
}

function AdminPortal() {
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
        { id: 'dashboard', label: '客服运营驾驶舱', icon: LayoutDashboard },
        { id: 'sessions', label: '会话质检与接管', icon: MessageSquareText },
        { id: 'tickets', label: '转人工与审批工单', icon: Inbox, badge: pendingHitl, badgeColor: 'bg-[#f53f3f]' },
      ],
    },
    {
      title: '知识与策略',
      items: [
        { id: 'knowledge', label: '知识库与未知学习', icon: BookOpen, badge: gapCount, badgeColor: 'bg-[#ff7d00]' },
        { id: 'eval', label: '风控策略与评测', icon: SlidersHorizontal },
      ],
    },
    {
      title: '辅助业务数据',
      items: [
        { id: 'data', label: '业务数据底座', icon: Database },
      ],
    },
  ]

  const currentMeta = TAB_META[adminTab]

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-[#f4f5f7] text-[#1d2129]">
      {/* Dark Enterprise Sidebar */}
      <aside className="flex w-[224px] shrink-0 flex-col bg-[#171b26] text-[#c9cdd4] select-none">
        <div className="flex h-[52px] items-center gap-2.5 border-b border-white/[0.08] px-4">
          <div className="flex h-7 w-7 items-center justify-center rounded-md bg-[#165dff] text-[13px] font-semibold text-white">
            轻
          </div>
          <div className="min-w-0">
            <div className="truncate text-[14px] font-semibold tracking-tight text-white">轻棉语智能客服台</div>
          </div>
        </div>

        <nav className="flex-1 space-y-5 overflow-y-auto px-2.5 py-4">
          {navGroups.map((grp) => (
            <div key={grp.title}>
              <div className="mb-1.5 px-2.5 text-[11px] font-medium tracking-wider text-[#6b7280]">
                {grp.title}
              </div>
              <div className="space-y-0.5">
                {grp.items.map((item) => {
                  const Icon = item.icon
                  const active = adminTab === item.id
                  return (
                    <button
                      key={item.id}
                      onClick={() => setAdminTab(item.id)}
                      className={`group relative flex w-full items-center justify-between rounded-md px-2.5 py-2 text-[13px] transition-colors ${
                        active
                          ? 'bg-white/[0.11] font-medium text-white'
                          : 'text-[#9ca3af] hover:bg-white/[0.05] hover:text-white'
                      }`}
                    >
                      {active && (
                        <span className="absolute top-1.5 bottom-1.5 left-0 w-[3px] rounded-r bg-[#165dff]" />
                      )}
                      <span className="flex items-center gap-2.5">
                        <Icon
                          className={`h-4 w-4 ${active ? 'text-[#4080ff]' : 'text-[#6b7280] group-hover:text-[#d1d5db]'}`}
                        />
                        {item.label}
                      </span>
                      {item.badge !== undefined && item.badge > 0 && (
                        <span
                          className={`tabular-nums rounded-full px-1.5 py-0.5 text-[11px] font-medium leading-none text-white ${
                            item.badgeColor || 'bg-[#f53f3f]'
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

        <div className="border-t border-white/[0.08] p-3">
          <div className="flex items-center justify-between rounded-md bg-white/[0.04] px-2.5 py-2 text-[12px]">
            <div className="flex items-center gap-2">
              <span className="h-2 w-2 rounded-full bg-[#00b42a]" />
              <span className="text-[#d1d5db]">智能接待引擎在线</span>
            </div>
            <span className="font-mono text-[11px] text-[#6b7280]">v1.3</span>
          </div>
        </div>
      </aside>

      {/* Main Content Shell */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <header className="flex h-[52px] shrink-0 items-center justify-between border-b border-[#e5e6eb] bg-white px-6">
          <div className="flex items-center gap-1.5 text-[13px]">
            <span className="text-[#86909c]">{currentMeta.group}</span>
            <ChevronRight className="h-3.5 w-3.5 text-[#c9cdd4]" />
            <span className="font-medium text-[#1d2129]">{currentMeta.title}</span>
          </div>

          <div className="flex items-center gap-3">
            <a
              href="/"
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-md border border-[#e5e6eb] bg-white px-3 py-1.5 text-[12px] font-medium text-[#4e5969] transition hover:border-[#165dff] hover:text-[#165dff]"
            >
              <span>客户咨询前台</span>
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
            <div className="h-4 w-px bg-[#e5e6eb]" />
            <div className="flex items-center gap-2">
              <div className="flex h-7 w-7 items-center justify-center rounded-full bg-[#e8f3ff] text-[12px] font-semibold text-[#165dff]">
                客
              </div>
              <div className="text-[12px] leading-tight">
                <div className="font-medium text-[#1d2129]">客服主管</div>
                <div className="text-[11px] text-[#86909c]">智能客服运营</div>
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
    </div>
  )
}

export default function App() {
  const isAdmin = window.location.pathname.startsWith('/admin')
  return isAdmin ? <AdminPortal /> : <ChatWorkbench />
}
