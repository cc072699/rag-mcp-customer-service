import { useEffect, useState } from 'react'
import {
  Activity,
  BarChart3,
  BookOpen,
  ChevronRight,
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

const TAB_META: Record<AdminTab, { group: string; title: string; subtitle: string }> = {
  flow: { group: '接待与风控', title: '对话质检与流程监控', subtitle: '查看前台接待明细、工具调用链路与单次响应指标' },
  tickets: { group: '接待与风控', title: '售后工单与审批', subtitle: '处理高额退款、改址审批与企业团购线索' },
  orders: { group: '门店与交易', title: '订单管理', subtitle: '全渠道订单履约状态同步与发货门店追踪' },
  products: { group: '门店与交易', title: '商品与门店库存', subtitle: '维护在售服饰 SKU 及四城直营门店实时现货' },
  customers: { group: '门店与交易', title: '客户档案', subtitle: '会员等级、消费频次、尺码偏好与收货地址管理' },
  knowledge: { group: '知识与系统', title: '企业知识库', subtitle: '业务手册、文档切片索引、检索测试与 FAQ 沉淀' },
  eval: { group: '知识与系统', title: '接口配置与评测', subtitle: '高德地图接入配置、服务运行概览与回归评测' },
}

function AdminPortal() {
  const [adminTab, setAdminTab] = useState<AdminTab>('orders')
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
    }, 5000)
    return () => clearInterval(timer)
  }, [])

  const navGroups: { title: string; items: { id: AdminTab; label: string; icon: any; badge?: number }[] }[] = [
    {
      title: '门店与交易',
      items: [
        { id: 'orders', label: '订单管理', icon: ShoppingBag },
        { id: 'products', label: '商品与门店库存', icon: Package },
        { id: 'customers', label: '客户档案', icon: Users },
      ],
    },
    {
      title: '接待与风控',
      items: [
        { id: 'tickets', label: '售后工单与审批', icon: Inbox, badge: pendingHitl },
        { id: 'flow', label: '对话质检与监控', icon: Activity },
      ],
    },
    {
      title: '知识与系统',
      items: [
        { id: 'knowledge', label: '企业知识库', icon: BookOpen },
        { id: 'eval', label: '接口配置与评测', icon: BarChart3 },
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
            <div className="truncate text-[14px] font-semibold tracking-tight text-white">轻棉语商家中心</div>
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
                        <span className="absolute left-0 top-1.5 bottom-1.5 w-[3px] rounded-r bg-[#165dff]" />
                      )}
                      <span className="flex items-center gap-2.5">
                        <Icon className={`h-4 w-4 ${active ? 'text-[#4080ff]' : 'text-[#6b7280] group-hover:text-[#d1d5db]'}`} />
                        {item.label}
                      </span>
                      {item.badge !== undefined && item.badge > 0 && (
                        <span className="tabular-nums rounded-full bg-[#f53f3f] px-1.5 py-0.5 text-[11px] font-medium leading-none text-white">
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
              <span className="text-[#d1d5db]">四城门店在线</span>
            </div>
            <span className="font-mono text-[11px] text-[#6b7280]">v1.2</span>
          </div>
        </div>
      </aside>

      {/* Main Content Shell */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        {/* Global Top Header */}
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
                店
              </div>
              <div className="text-[12px] leading-tight">
                <div className="font-medium text-[#1d2129]">运营店长</div>
                <div className="text-[11px] text-[#86909c]">全国直营总控</div>
              </div>
            </div>
          </div>
        </header>

        {/* Active Page Canvas */}
        <main className="flex min-h-0 flex-1 flex-col overflow-hidden">
          {adminTab === 'flow' && <FlowMonitorView refreshSignal={refreshTick} />}
          {adminTab === 'tickets' && <TicketsView refreshSignal={refreshTick} />}
          {adminTab === 'orders' && <OrdersAdminView />}
          {adminTab === 'products' && <ProductsAdminView />}
          {adminTab === 'customers' && <CustomersAdminView />}
          {adminTab === 'knowledge' && <KnowledgeStudio />}
          {adminTab === 'eval' && <McpEvalView />}
        </main>
      </div>
    </div>
  )
}

export default function App() {
  const isAdmin = window.location.pathname.startsWith('/admin')
  return isAdmin ? <AdminPortal /> : <ChatWorkbench />
}
