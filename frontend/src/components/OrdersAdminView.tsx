import { useEffect, useState } from 'react'
import { MapPin, RefreshCw, Truck } from 'lucide-react'
import { api } from '../api'

const ORDER_STATUS_CN: Record<string, { label: string; cls: string }> = {
  PROCESSING: { label: '待发货', cls: 'bg-amber-50 text-amber-700 border-amber-200' },
  SHIPPED: { label: '配送中', cls: 'bg-blue-50 text-blue-700 border-blue-200' },
  DELIVERED: { label: '已签收', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  REFUNDED: { label: '已退款', cls: 'bg-gray-100 text-gray-600 border-gray-200' },
}

export function OrdersAdminView() {
  const [orders, setOrders] = useState<any[]>([])
  const [filter, setFilter] = useState<string>('ALL')
  const [loading, setLoading] = useState(false)
  const [toast, setToast] = useState<string | null>(null)

  const load = async () => {
    setLoading(true)
    try {
      const res = await api.listAdminOrders()
      setOrders(res.orders || [])
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const handleStatusChange = async (orderId: string, status: string) => {
    await api.updateAdminOrderStatus(orderId, status)
    setToast(`订单 ${orderId} 状态已更新为「${ORDER_STATUS_CN[status]?.label || status}」，前台客服查询已同步生效`)
    setTimeout(() => setToast(null), 3000)
    load()
  }

  const visible = filter === 'ALL' ? orders : orders.filter((o) => o.status === filter)

  return (
    <div className="flex h-full flex-1 flex-col overflow-y-auto bg-[#f5f7fa] p-6">
      <div className="mb-5 flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-gray-900">订单管理</h1>
          <p className="mt-0.5 text-sm text-gray-500">管理全渠道订单与履约状态，修改后客服实时查单立即同步</p>
        </div>
        <button
          onClick={load}
          className="inline-flex items-center gap-1.5 rounded-lg border border-gray-200 bg-white px-3.5 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} /> 刷新
        </button>
      </div>

      {toast && (
        <div className="mb-4 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">
          {toast}
        </div>
      )}

      <div className="mb-4 flex flex-wrap gap-2">
        {[
          { id: 'ALL', label: `全部订单 (${orders.length})` },
          { id: 'PROCESSING', label: '待发货' },
          { id: 'SHIPPED', label: '配送中' },
          { id: 'DELIVERED', label: '已签收' },
          { id: 'REFUNDED', label: '已退款' },
        ].map((tab) => (
          <button
            key={tab.id}
            onClick={() => setFilter(tab.id)}
            className={`rounded-lg px-3.5 py-1.5 text-sm font-medium transition ${
              filter === tab.id
                ? 'bg-blue-600 text-white'
                : 'border border-gray-200 bg-white text-gray-600 hover:bg-gray-50'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <div className="overflow-hidden rounded-xl border border-gray-200 bg-white">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-gray-200 bg-gray-50/80 text-xs text-gray-500">
            <tr>
              <th className="px-4 py-3.5 font-medium">商品与订单号</th>
              <th className="px-4 py-3.5 font-medium">买家与收货地</th>
              <th className="px-4 py-3.5 font-medium">渠道与发货门店</th>
              <th className="px-4 py-3.5 font-medium">实付金额</th>
              <th className="px-4 py-3.5 font-medium">状态管理</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {visible.map((o) => {
              const st = ORDER_STATUS_CN[o.status] || { label: o.status, cls: 'bg-gray-100 text-gray-600 border-gray-200' }
              return (
                <tr key={o.order_id} className="hover:bg-gray-50/60">
                  <td className="px-4 py-3.5">
                    <div className="flex items-center gap-3">
                      <img
                        src={o.image_url}
                        alt={o.product_name}
                        className="h-12 w-12 shrink-0 rounded-lg border border-gray-100 object-cover"
                      />
                      <div>
                        <div className="font-medium text-gray-900">{o.product_name}</div>
                        <div className="mt-0.5 font-mono text-xs text-gray-400">
                          {o.order_id} · {o.created_at}
                        </div>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-3.5">
                    <div className="font-medium text-gray-900">
                      {o.customer_name} <span className="font-normal text-gray-400">{o.customer_phone}</span>
                    </div>
                    <div className="mt-0.5 flex items-center gap-1 text-xs text-gray-500">
                      <MapPin className="h-3.5 w-3.5 shrink-0 text-gray-400" />
                      <span className="max-w-xs truncate">{o.shipping_address}</span>
                    </div>
                  </td>
                  <td className="px-4 py-3.5">
                    <div className="text-gray-800">{o.channel}</div>
                    <div className="mt-0.5 flex items-center gap-1 text-xs text-gray-500">
                      <Truck className="h-3.5 w-3.5 text-gray-400" />
                      <span>
                        {o.warehouse} · {o.carrier}
                      </span>
                    </div>
                  </td>
                  <td className="px-4 py-3.5 font-mono text-base font-semibold text-gray-900">
                    ¥{Number(o.amount_cny).toFixed(0)}
                  </td>
                  <td className="px-4 py-3.5">
                    <div className="flex items-center gap-2">
                      <span className={`rounded-md border px-2.5 py-0.5 text-xs font-medium ${st.cls}`}>
                        {st.label}
                      </span>
                      <select
                        value={o.status}
                        onChange={(e) => handleStatusChange(o.order_id, e.target.value)}
                        className="rounded-md border border-gray-200 bg-gray-50 px-2 py-1 text-xs text-gray-700 outline-none focus:border-blue-500"
                      >
                        <option value="PROCESSING">待发货</option>
                        <option value="SHIPPED">配送中</option>
                        <option value="DELIVERED">已签收</option>
                        <option value="REFUNDED">已退款</option>
                      </select>
                    </div>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}
