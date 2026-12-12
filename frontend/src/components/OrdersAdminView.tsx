import { useEffect, useState } from 'react'
import { Plus, RefreshCw, Search, X } from 'lucide-react'
import { api } from '../api'

const ORDER_STATUS_META: Record<string, { label: string; dot: string; text: string }> = {
  PROCESSING: { label: '待发货', dot: 'bg-[#ff7d00]', text: 'text-[#d25f00]' },
  SHIPPED: { label: '配送中', dot: 'bg-[#165dff]', text: 'text-[#165dff]' },
  DELIVERED: { label: '已签收', dot: 'bg-[#00b42a]', text: 'text-[#009a29]' },
  REFUNDED: { label: '已退款', dot: 'bg-[#86909c]', text: 'text-[#4e5969]' },
}

export function OrdersAdminView() {
  const [orders, setOrders] = useState<any[]>([])
  const [products, setProducts] = useState<any[]>([])
  const [filter, setFilter] = useState<string>('ALL')
  const [kw, setKw] = useState('')
  const [loading, setLoading] = useState(false)
  const [toast, setToast] = useState<string | null>(null)
  const [showCreate, setShowCreate] = useState(false)
  const [form, setForm] = useState({
    customer_name: '测试租客',
    customer_phone: '138****8899',
    sku: 'SY-POCKET3',
    days: 3,
    warehouse: '深圳海岸城体验店',
    shipping_address: '深圳市南山区科技园科苑路15号',
    include_insurance: true,
  })
  const [creating, setCreating] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      const [res, pres] = await Promise.all([api.listAdminOrders(), api.listAdminProducts()])
      setOrders(res.orders || [])
      setProducts(pres.products || [])
    } finally {
      setLoading(false)
    }
  }

  const handleCreateOrder = async (e: React.FormEvent) => {
    e.preventDefault()
    setCreating(true)
    try {
      const res = await api.createAdminOrder(form)
      setShowCreate(false)
      setToast(`已新建真实租赁订单 ${res.order_id}（实付 ¥${res.amount_cny}），现在可在前台客服直接报此单号查询！`)
      setTimeout(() => setToast(null), 5000)
      load()
    } finally {
      setCreating(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const handleStatusChange = async (orderId: string, status: string) => {
    await api.updateAdminOrderStatus(orderId, status)
    setToast(`订单 ${orderId} 状态已更新为「${ORDER_STATUS_META[status]?.label || status}」`)
    setTimeout(() => setToast(null), 2800)
    load()
  }

  const totalGmv = orders.reduce((acc, o) => acc + (o.status === 'REFUNDED' ? 0 : Number(o.amount_cny || 0)), 0)
  const processingCnt = orders.filter((o) => o.status === 'PROCESSING').length
  const shippedCnt = orders.filter((o) => o.status === 'SHIPPED').length

  const visible = orders.filter((o) => {
    if (filter !== 'ALL' && o.status !== filter) return false
    const q = kw.trim().toLowerCase()
    if (!q) return true
    return (
      String(o.order_id).toLowerCase().includes(q) ||
      String(o.product_name).toLowerCase().includes(q) ||
      String(o.customer_name).toLowerCase().includes(q) ||
      String(o.customer_phone).toLowerCase().includes(q) ||
      String(o.warehouse).toLowerCase().includes(q)
    )
  })

  return (
    <div className="flex h-full flex-1 flex-col overflow-y-auto p-5">
      {/* KPI Summary Strip */}
      <div className="mb-4 grid grid-cols-2 gap-3.5 lg:grid-cols-4">
        <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
          <div className="text-[12px] text-[#86909c]">全渠道订单数</div>
          <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#1d2129]">{orders.length}</div>
          <div className="mt-1.5 text-[11px] text-[#86909c]">含直营门店闪送与顺丰仓发</div>
        </div>
        <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
          <div className="text-[12px] text-[#86909c]">有效成交总额 (GMV)</div>
          <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#1d2129]">
            ¥{totalGmv.toLocaleString()}
          </div>
          <div className="mt-1.5 text-[11px] text-[#86909c]">已剔除已退款订单</div>
        </div>
        <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
          <div className="text-[12px] text-[#86909c]">待发货订单</div>
          <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#d25f00]">{processingCnt}</div>
          <div className="mt-1.5 text-[11px] text-[#86909c]">需尽快安排门店打包发出</div>
        </div>
        <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
          <div className="text-[12px] text-[#86909c]">在途配送中</div>
          <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#165dff]">{shippedCnt}</div>
          <div className="mt-1.5 text-[11px] text-[#86909c]">支持前台实时查询轨迹与赔付</div>
        </div>
      </div>

      {toast && (
        <div className="mb-3.5 rounded-md border border-[#aff0b5] bg-[#e8ffea] px-3.5 py-2 text-[13px] text-[#009a29]">
          {toast}
        </div>
      )}

      {/* Main Data Card */}
      <div className="flex flex-1 flex-col overflow-hidden rounded-lg border border-[#e5e6eb] bg-white">
        {/* Toolbar */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e5e6eb] px-4">
          <div className="flex items-center gap-5">
            {[
              { id: 'ALL', label: '全部', count: orders.length },
              { id: 'PROCESSING', label: '待发货', count: processingCnt },
              { id: 'SHIPPED', label: '配送中', count: shippedCnt },
              { id: 'DELIVERED', label: '已签收', count: orders.filter((o) => o.status === 'DELIVERED').length },
              { id: 'REFUNDED', label: '已退款', count: orders.filter((o) => o.status === 'REFUNDED').length },
            ].map((tab) => {
              const active = filter === tab.id
              return (
                <button
                  key={tab.id}
                  onClick={() => setFilter(tab.id)}
                  className={`relative py-3 text-[13px] transition-colors ${
                    active ? 'font-medium text-[#165dff]' : 'text-[#4e5969] hover:text-[#1d2129]'
                  }`}
                >
                  <span>{tab.label}</span>
                  <span className="tabular-nums ml-1 text-[12px] text-[#86909c]">{tab.count}</span>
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
                placeholder="搜索订单号 / 客户 / 商品 / 门店"
                className="h-8 w-60 rounded-md border border-[#e5e6eb] bg-[#f7f8fa] pl-8 pr-3 text-[12px] text-[#1d2129] outline-none transition focus:border-[#165dff] focus:bg-white"
              />
            </div>
            <button
              onClick={load}
              className="inline-flex h-8 items-center gap-1.5 rounded-md border border-[#e5e6eb] bg-white px-3 text-[12px] text-[#4e5969] hover:border-[#c9cdd4] hover:text-[#1d2129]"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} /> 刷新
            </button>
            <button
              onClick={() => setShowCreate(true)}
              className="inline-flex h-8 items-center gap-1 rounded-md bg-[#3370FF] px-3 text-[12px] font-medium text-white hover:bg-[#245BDB]"
            >
              <Plus className="h-3.5 w-3.5" /> 新建租机单
            </button>
          </div>
        </div>

        {showCreate && (
          <form onSubmit={handleCreateOrder} className="border-b border-[#e5e6eb] bg-[#f9fafb] p-4">
            <div className="mb-3 flex items-center justify-between">
              <span className="text-[13px] font-semibold text-[#1d2129]">新建真实租赁订单（建单后前台智能客服立即可查）</span>
              <button type="button" onClick={() => setShowCreate(false)} className="text-[#86909c] hover:text-[#1d2129]">
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 lg:grid-cols-6">
              <input
                value={form.customer_name}
                onChange={(e) => setForm({ ...form, customer_name: e.target.value })}
                placeholder="租客姓名"
                required
                className="h-8 rounded-md border border-[#e5e6eb] bg-white px-2.5 text-[12px] outline-none focus:border-[#3370FF]"
              />
              <select
                value={form.sku}
                onChange={(e) => setForm({ ...form, sku: e.target.value })}
                className="h-8 rounded-md border border-[#e5e6eb] bg-white px-2 text-[12px] outline-none focus:border-[#3370FF]"
              >
                {products.map((p) => (
                  <option key={p.sku} value={p.sku}>
                    {p.name} (¥{p.tag_price_cny}/天)
                  </option>
                ))}
              </select>
              <input
                type="number"
                min={1}
                max={60}
                value={form.days}
                onChange={(e) => setForm({ ...form, days: Number(e.target.value) })}
                placeholder="租期天数"
                className="h-8 rounded-md border border-[#e5e6eb] bg-white px-2.5 text-[12px] outline-none focus:border-[#3370FF]"
              />
              <select
                value={form.warehouse}
                onChange={(e) => setForm({ ...form, warehouse: e.target.value })}
                className="h-8 rounded-md border border-[#e5e6eb] bg-white px-2 text-[12px] outline-none focus:border-[#3370FF]"
              >
                <option value="深圳海岸城体验店">深圳海岸城体验店</option>
                <option value="深圳万象天地取还点">深圳万象天地取还点</option>
                <option value="广州天环广场店">广州天环广场店</option>
                <option value="杭州湖滨银泰店">杭州湖滨银泰店</option>
              </select>
              <label className="flex items-center gap-1.5 text-[12px] text-[#4e5969]">
                <input
                  type="checkbox"
                  checked={form.include_insurance}
                  onChange={(e) => setForm({ ...form, include_insurance: e.target.checked })}
                  className="accent-[#3370FF]"
                />
                加购安心保(15%)
              </label>
              <button
                type="submit"
                disabled={creating}
                className="h-8 rounded-md bg-[#1d2129] px-3 text-[12px] font-medium text-white hover:bg-[#344054] disabled:opacity-50"
              >
                {creating ? '提交中…' : '确认建单'}
              </button>
            </div>
          </form>
        )}

        {/* Table */}
        <div className="flex-1 overflow-x-auto">
          <table className="w-full border-collapse text-left text-[13px]">
            <thead>
              <tr className="border-b border-[#e5e6eb] bg-[#f7f8fa] text-[12px] text-[#4e5969]">
                <th className="px-4 py-2.5 font-medium">商品与订单编号</th>
                <th className="px-4 py-2.5 font-medium">买家与收货地址</th>
                <th className="px-4 py-2.5 font-medium">渠道与履约门店</th>
                <th className="px-4 py-2.5 text-right font-medium">实付金额</th>
                <th className="px-4 py-2.5 font-medium">状态</th>
                <th className="px-4 py-2.5 text-right font-medium">状态操作</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#f0f1f5]">
              {visible.map((o) => {
                const st = ORDER_STATUS_META[o.status] || { label: o.status, dot: 'bg-[#86909c]', text: 'text-[#4e5969]' }
                return (
                  <tr key={o.order_id} className="transition-colors hover:bg-[#f7f8fa]/70">
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-3">
                        <img
                          src={o.image_url}
                          alt={o.product_name}
                          className="h-10 w-10 shrink-0 rounded border border-[#e5e6eb] bg-[#f7f8fa] object-cover"
                        />
                        <div className="min-w-0">
                          <div className="truncate font-medium text-[#1d2129]">{o.product_name}</div>
                          <div className="tabular-nums mt-0.5 font-mono text-[11px] text-[#86909c]">
                            {o.order_id} · {o.created_at}
                          </div>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="text-[#1d2129]">
                        <span className="font-medium">{o.customer_name}</span>
                        <span className="tabular-nums ml-2 font-mono text-[12px] text-[#86909c]">{o.customer_phone}</span>
                      </div>
                      <div className="mt-0.5 max-w-[260px] truncate text-[12px] text-[#86909c]">{o.shipping_address}</div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="text-[#1d2129]">{o.warehouse}</div>
                      <div className="mt-0.5 text-[12px] text-[#86909c]">
                        {o.channel} · {o.carrier}
                      </div>
                    </td>
                    <td className="tabular-nums px-4 py-3 text-right font-medium text-[#1d2129]">
                      ¥{Number(o.amount_cny).toFixed(0)}
                    </td>
                    <td className="px-4 py-3">
                      <span className={`inline-flex items-center gap-1.5 text-[12px] font-medium ${st.text}`}>
                        <span className={`h-1.5 w-1.5 rounded-full ${st.dot}`} />
                        {st.label}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <select
                        value={o.status}
                        onChange={(e) => handleStatusChange(o.order_id, e.target.value)}
                        className="h-7 rounded border border-[#e5e6eb] bg-white px-2 text-[12px] text-[#4e5969] outline-none transition hover:border-[#c9cdd4] focus:border-[#165dff]"
                      >
                        <option value="PROCESSING">待发货</option>
                        <option value="SHIPPED">配送中</option>
                        <option value="DELIVERED">已签收</option>
                        <option value="REFUNDED">已退款</option>
                      </select>
                    </td>
                  </tr>
                )
              })}
              {visible.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-12 text-center text-[13px] text-[#86909c]">
                    未找到符合条件的订单记录
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
