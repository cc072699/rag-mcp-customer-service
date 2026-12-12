import { useEffect, useState } from 'react'
import { RefreshCw, Search } from 'lucide-react'
import { api } from '../api'

const TIER_DOT: Record<string, { dot: string; text: string }> = {
  黑金会员: { dot: 'bg-[#1d2129]', text: 'text-[#1d2129] font-medium' },
  企业客户: { dot: 'bg-[#165dff]', text: 'text-[#165dff] font-medium' },
  银卡会员: { dot: 'bg-[#00b42a]', text: 'text-[#009a29]' },
  普通会员: { dot: 'bg-[#c9cdd4]', text: 'text-[#4e5969]' },
}

export function CustomersAdminView() {
  const [customers, setCustomers] = useState<any[]>([])
  const [tierFilter, setTierFilter] = useState('ALL')
  const [kw, setKw] = useState('')
  const [loading, setLoading] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      const res = await api.listAdminCustomers()
      setCustomers(res.customers || [])
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const totalSpend = customers.reduce((acc, c) => acc + Number(c.total_spend_cny || 0), 0)
  const vipCount = customers.filter((c) => c.tier === '黑金会员').length
  const b2bCount = customers.filter((c) => c.tier === '企业客户').length

  const visible = customers.filter((c) => {
    if (tierFilter !== 'ALL' && c.tier !== tierFilter) return false
    const q = kw.trim().toLowerCase()
    if (!q) return true
    return (
      String(c.name).toLowerCase().includes(q) ||
      String(c.phone).toLowerCase().includes(q) ||
      String(c.city).toLowerCase().includes(q) ||
      String(c.tags).toLowerCase().includes(q)
    )
  })

  return (
    <div className="flex h-full flex-1 flex-col overflow-y-auto p-5">
      {/* KPI Strip */}
      <div className="mb-4 grid grid-cols-2 gap-3.5 lg:grid-cols-4">
        <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
          <div className="text-[12px] text-[#86909c]">建档客户总数</div>
          <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#1d2129]">{customers.length}</div>
          <div className="mt-1.5 text-[11px] text-[#86909c]">已同步芝麻免押资质与常用地址</div>
        </div>
        <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
          <div className="text-[12px] text-[#86909c]">黑金高价值会员</div>
          <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#1d2129]">{vipCount}</div>
          <div className="mt-1.5 text-[11px] text-[#86909c]">尊享黑金会员价与优先闪送</div>
        </div>
        <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
          <div className="text-[12px] text-[#86909c]">企业团购客户</div>
          <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#165dff]">{b2bCount}</div>
          <div className="mt-1.5 text-[11px] text-[#86909c]">大客户经理专属跟进</div>
        </div>
        <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
          <div className="text-[12px] text-[#86909c]">客户累计消费额</div>
          <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#1d2129]">
            ¥{totalSpend.toLocaleString()}
          </div>
          <div className="mt-1.5 text-[11px] text-[#86909c]">全渠道复购消费汇总</div>
        </div>
      </div>

      {/* Main Card */}
      <div className="flex flex-1 flex-col overflow-hidden rounded-lg border border-[#e5e6eb] bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e5e6eb] px-4">
          <div className="flex items-center gap-5">
            {['ALL', '黑金会员', '企业客户', '银卡会员', '普通会员'].map((t) => {
              const active = tierFilter === t
              return (
                <button
                  key={t}
                  onClick={() => setTierFilter(t)}
                  className={`relative py-3 text-[13px] transition-colors ${
                    active ? 'font-medium text-[#165dff]' : 'text-[#4e5969] hover:text-[#1d2129]'
                  }`}
                >
                  {t === 'ALL' ? '全部客户' : t}
                  {active && <span className="absolute right-0 bottom-0 left-0 h-[2px] bg-[#165dff]" />}
                </button>
              )
            })}
          </div>

          <div className="flex items-center gap-2 py-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#86909c]" />
              <input
                value={kw}
                onChange={(e) => setKw(e.target.value)}
                placeholder="搜索姓名 / 手机号 / 城市 / 标签"
                className="h-8 w-56 rounded-md border border-[#e5e6eb] bg-[#f7f8fa] pl-8 pr-3 text-[12px] text-[#1d2129] outline-none focus:border-[#165dff] focus:bg-white"
              />
            </div>
            <button
              onClick={load}
              className="inline-flex h-8 items-center gap-1.5 rounded-md border border-[#e5e6eb] bg-white px-3 text-[12px] text-[#4e5969] hover:border-[#c9cdd4]"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} /> 刷新
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-x-auto">
          <table className="w-full border-collapse text-left text-[13px]">
            <thead>
              <tr className="border-b border-[#e5e6eb] bg-[#f7f8fa] text-[12px] text-[#4e5969]">
                <th className="px-4 py-2.5 font-medium">客户姓名与手机</th>
                <th className="px-4 py-2.5 font-medium">会员等级</th>
                <th className="px-4 py-2.5 text-right font-medium">累计消费</th>
                <th className="px-4 py-2.5 font-medium">免押资质</th>
                <th className="px-4 py-2.5 font-medium">常用地址与标签</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#f0f1f5]">
              {visible.map((c) => {
                const td = TIER_DOT[c.tier] || { dot: 'bg-[#c9cdd4]', text: 'text-[#4e5969]' }
                return (
                  <tr key={c.customer_id} className="transition-colors hover:bg-[#f7f8fa]/70">
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2.5">
                        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#f2f3f5] text-[12px] font-semibold text-[#4e5969]">
                          {c.name.slice(0, 1)}
                        </div>
                        <div>
                          <div className="font-medium text-[#1d2129]">{c.name}</div>
                          <div className="tabular-nums font-mono text-[11px] text-[#86909c]">{c.phone}</div>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <span className={`inline-flex items-center gap-1.5 text-[12px] ${td.text}`}>
                        <span className={`h-1.5 w-1.5 rounded-full ${td.dot}`} />
                        {c.tier}
                      </span>
                    </td>
                    <td className="tabular-nums px-4 py-3 text-right">
                      <div className="font-medium text-[#1d2129]">¥{Number(c.total_spend_cny).toLocaleString()}</div>
                      <div className="text-[11px] text-[#86909c]">{c.orders_count} 单 · {c.created_at}</div>
                    </td>
                    <td className="px-4 py-3">
                      <span className="rounded bg-[#f2f3f5] px-2 py-0.5 text-[12px] text-[#4e5969]">
                        {c.preferred_size}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <div className="max-w-[320px] truncate text-[12px] text-[#1d2129]">{c.default_address}</div>
                      <div className="mt-1 flex flex-wrap gap-1">
                        {String(c.tags || '')
                          .split(/[、,，]/)
                          .filter(Boolean)
                          .slice(0, 3)
                          .map((tag: string, i: number) => (
                            <span
                              key={i}
                              className="rounded bg-[#f7f8fa] px-1.5 py-0.5 text-[11px] text-[#86909c] ring-1 ring-[#e5e6eb]"
                            >
                              {tag.trim()}
                            </span>
                          ))}
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
