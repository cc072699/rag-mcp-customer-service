import { useEffect, useState } from 'react'
import { MapPin, RefreshCw, Search } from 'lucide-react'
import { api } from '../api'

const TIER_STYLE: Record<string, string> = {
  黑金会员: 'bg-gray-900 text-amber-300',
  企业客户: 'bg-indigo-50 text-indigo-700',
  银卡会员: 'bg-blue-50 text-blue-700',
  普通会员: 'bg-gray-100 text-gray-600',
}

export function CustomersAdminView() {
  const [customers, setCustomers] = useState<any[]>([])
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

  const visible = customers.filter(
    (c) =>
      !kw.trim() ||
      c.name.includes(kw.trim()) ||
      c.city.includes(kw.trim()) ||
      c.tier.includes(kw.trim()) ||
      c.tags.includes(kw.trim())
  )

  return (
    <div className="flex h-full flex-1 flex-col overflow-y-auto bg-[#f5f7fa] p-6">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-gray-900">客户档案（会员管理）</h1>
          <p className="mt-0.5 text-sm text-gray-500">沉淀会员等级、尺码偏好、常用地址与消费特征，支持客服精准推荐</p>
        </div>
        <div className="flex items-center gap-2.5">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-gray-400" />
            <input
              value={kw}
              onChange={(e) => setKw(e.target.value)}
              placeholder="搜索姓名、城市、会员等级…"
              className="w-60 rounded-lg border border-gray-200 bg-white py-2 pl-9 pr-3 text-sm outline-none focus:border-blue-500"
            />
          </div>
          <button
            onClick={load}
            className="inline-flex items-center gap-1.5 rounded-lg border border-gray-200 bg-white px-3.5 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} /> 刷新
          </button>
        </div>
      </div>

      <div className="overflow-hidden rounded-xl border border-gray-200 bg-white">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-gray-200 bg-gray-50/80 text-xs text-gray-500">
            <tr>
              <th className="px-4 py-3.5 font-medium">客户姓名与手机</th>
              <th className="px-4 py-3.5 font-medium">会员等级</th>
              <th className="px-4 py-3.5 font-medium">累计消费 / 订单数</th>
              <th className="px-4 py-3.5 font-medium">偏好尺码</th>
              <th className="px-4 py-3.5 font-medium">常住地址与画像标签</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {visible.map((c) => (
              <tr key={c.customer_id} className="hover:bg-gray-50/60">
                <td className="px-4 py-3.5">
                  <div className="flex items-center gap-3">
                    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-blue-50 text-sm font-semibold text-blue-700">
                      {c.name.slice(0, 1)}
                    </div>
                    <div>
                      <div className="font-semibold text-gray-900">{c.name}</div>
                      <div className="font-mono text-xs text-gray-400">{c.phone}</div>
                    </div>
                  </div>
                </td>
                <td className="px-4 py-3.5">
                  <span className={`rounded-full px-3 py-1 text-xs font-medium ${TIER_STYLE[c.tier] || 'bg-gray-100 text-gray-700'}`}>
                    {c.tier}
                  </span>
                </td>
                <td className="px-4 py-3.5">
                  <div className="font-mono font-semibold text-gray-900">¥{Number(c.total_spend_cny).toLocaleString()}</div>
                  <div className="text-xs text-gray-400">累计 {c.orders_count} 单 · 入会 {c.created_at}</div>
                </td>
                <td className="px-4 py-3.5">
                  <span className="rounded-md bg-gray-100 px-2.5 py-1 text-xs font-medium text-gray-700">
                    {c.preferred_size}
                  </span>
                </td>
                <td className="px-4 py-3.5">
                  <div className="flex items-center gap-1 text-xs text-gray-700">
                    <MapPin className="h-3.5 w-3.5 shrink-0 text-gray-400" />
                    <span>{c.default_address}</span>
                  </div>
                  <div className="mt-1 text-xs text-gray-400">{c.tags}</div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
