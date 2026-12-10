import { useEffect, useState } from 'react'
import {
  Activity,
  BarChart3,
  BookOpen,
  ExternalLink,
  Inbox,
  Package,
  ShoppingBag,
  Users,
} from 'lucide-react'
import { api } from './api'
import { ChatWorkbench } from './components/ChatWorkbench'
import { CustomersAdminView } from './components/CustomersAdminView'
import { FlowMonitorView } from './components/FlowMonitorView'
import { KnowledgeStudio } from './components/KnowledgeStudio'
import { McpEvalView } from './components/McpEvalView'
import { OrdersAdminView } from './components/OrdersAdminView'
import { ProductsAdminView } from './components/ProductsAdminView'
import { TicketsView } from './components/TicketsView'

type AdminTab = 'flow' | 'tickets' | 'orders' | 'products' | 'customers' | 'knowledge' | 'eval'

function AdminPortal() {
  const [adminTab, setAdminTab] = useState<AdminTab>('flow')
  const [pendingHitl, setPendingHitl] = useState(0)
  const [refreshTick, setRefreshTick] = useState(0)

  const refreshMeta = async () => {
    try {
      const tk = await api.listTickets()
      setPendingHitl(tk.tickets.filter((t) => t.status === 'PENDING_APPROVAL').length)
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    refreshMeta()
    const timer = setInterval(() => {
      refreshMeta()
      setRefreshTick((n) => n + 1)
    }, 4000)
    return () => clearInterval(timer)
  }, [])

  const navGroups: { title: string; items: { id: AdminTab; label: string; icon: any; badge?: number }[] }[] = [
    {
      title: '智能接待与风控',
      items: [
        { id: 'flow', label: '对话流程分析', icon: Activity },
        { id: 'tickets', label: '工单与店长审批', icon: Inbox, badge: pendingHitl },
      ],
    },
    {
      title: '门店与电商业务',
      items: [
        { id: 'orders', label: '订单管理', icon: ShoppingBag },
        { id: 'products', label: '商品与门店库存', icon: Package },
        { id: 'customers', label: '客户档案', icon: Users },
      ],
    },
    {
      title: '知识库与系统评测',
      items: [
        { id: 'knowledge', label: '知识库管理', icon: BookOpen },
        { id: 'eval', label: '接口配置与评测', icon: BarChart3 },
      ],
    },
  ]

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-[#f5f7fa] text-gray-900">
      <aside className="flex w-60 shrink-0 flex-col border-r border-gray-200 bg-white">
        <div className="flex items-center gap-2.5 border-b border-gray-100 px-5 py-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-600 text-sm font-bold text-white">
            轻
          </div>
          <div>
            <div className="text-[15px] font-semibold text-gray-900">轻棉语运营后台</div>
            <div className="text-xs text-gray-400">门店电商 · 智能客服</div>
          </div>
        </div>

        <nav className="flex-1 space-y-5 overflow-y-auto p-3.5">
          {navGroups.map((grp) => (
            <div key={grp.title}>
              <div className="mb-1.5 px-3 text-[11px] font-medium text-gray-400">{grp.title}</div>
              <div className="space-y-1">
                {grp.items.map((item) => {
                  const Icon = item.icon
                  const active = adminTab === item.id
                  return (
                    <button
                      key={item.id}
                      onClick={() => setAdminTab(item.id)}
                      className={`flex w-full items-center justify-between rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                        active ? 'bg-blue-50 text-blue-700' : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
                      }`}
                    >
                      <span className="flex items-center gap-2.5">
                        <Icon className="h-4 w-4" />
                        {item.label}
                      </span>
                      {item.badge !== undefined && item.badge > 0 && (
                        <span className="rounded-full bg-red-500 px-2 py-0.5 text-[11px] font-semibold text-white">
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

        <div className="border-t border-gray-100 p-3.5">
          <a
            href="/"
            target="_blank"
            rel="noreferrer"
            className="flex items-center justify-between rounded-xl bg-gray-50 px-3.5 py-2.5 text-sm font-medium text-gray-700 transition hover:bg-blue-50 hover:text-blue-700"
          >
            <span>打开客户咨询端</span>
            <ExternalLink className="h-4 w-4" />
          </a>
        </div>
      </aside>

      <main className="flex min-w-0 flex-1 flex-col overflow-hidden">
        {adminTab === 'flow' && <FlowMonitorView refreshSignal={refreshTick} />}
        {adminTab === 'tickets' && <TicketsView refreshSignal={refreshTick} />}
        {adminTab === 'orders' && <OrdersAdminView />}
        {adminTab === 'products' && <ProductsAdminView />}
        {adminTab === 'customers' && <CustomersAdminView />}
        {adminTab === 'knowledge' && <KnowledgeStudio />}
        {adminTab === 'eval' && <McpEvalView />}
      </main>
    </div>
  )
}

export default function App() {
  const isAdmin = window.location.pathname.startsWith('/admin')
  return isAdmin ? <AdminPortal /> : <ChatWorkbench />
}
