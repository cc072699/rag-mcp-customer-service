import { Fragment, useEffect, useState } from 'react'
import { ChevronDown, ChevronRight, Minus, Plus, RefreshCw, Search } from 'lucide-react'
import { api } from '../api'

export function ProductsAdminView() {
  const [products, setProducts] = useState<any[]>([])
  const [category, setCategory] = useState('ALL')
  const [kw, setKw] = useState('')
  const [onlyAlert, setOnlyAlert] = useState(false)
  const [expandedSku, setExpandedSku] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [toast, setToast] = useState<string | null>(null)

  const load = async () => {
    setLoading(true)
    try {
      const res = await api.listAdminProducts()
      const list = res.products || []
      setProducts(list)
      if (!expandedSku && list.length > 0) {
        setExpandedSku(list[0].sku)
      }
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const adjustStock = async (invId: number, nextQty: number, storeName: string) => {
    const qty = Math.max(0, nextQty)
    await api.updateAdminInventory(invId, qty)
    setToast(`已更新「${storeName}」现货为 ${qty} 件，前台查询已同步`)
    setTimeout(() => setToast(null), 2600)
    load()
  }

  const categories = Array.from(new Set(products.map((p) => p.category).filter(Boolean)))
  const totalStock = products.reduce((acc, p) => acc + Number(p.total_stock || 0), 0)
  const alertStores = products.reduce(
    (acc, p) => acc + (p.stores || []).filter((s: any) => s.available_qty < s.safety_stock).length,
    0
  )

  const visible = products.filter((p) => {
    if (category !== 'ALL' && p.category !== category) return false
    if (onlyAlert && !(p.stores || []).some((s: any) => s.available_qty < s.safety_stock)) return false
    const q = kw.trim().toLowerCase()
    if (!q) return true
    return (
      String(p.name).toLowerCase().includes(q) ||
      String(p.sku).toLowerCase().includes(q) ||
      String(p.fabric).toLowerCase().includes(q)
    )
  })

  return (
    <div className="flex h-full flex-1 flex-col overflow-y-auto p-5">
      {/* KPI Strip */}
      <div className="mb-4 grid grid-cols-2 gap-3.5 lg:grid-cols-4">
        <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
          <div className="text-[12px] text-[#86909c]">在租器材 SKU</div>
          <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#1d2129]">{products.length}</div>
          <div className="mt-1.5 text-[11px] text-[#86909c]">覆盖 {categories.length} 个主营品类</div>
        </div>
        <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
          <div className="text-[12px] text-[#86909c]">全国门店可租台数</div>
          <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#1d2129]">
            {totalStock.toLocaleString()} <span className="text-[13px] font-normal text-[#86909c]">台</span>
          </div>
          <div className="mt-1.5 text-[11px] text-[#86909c]">深圳 / 广州 / 杭州 4 家直营门店</div>
        </div>
        <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
          <div className="text-[12px] text-[#86909c]">低库存 / 缺货门店项</div>
          <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#f53f3f]">{alertStores}</div>
          <div className="mt-1.5 text-[11px] text-[#86909c]">低于安全库存阈值，建议及时调拨</div>
        </div>
        <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
          <div className="text-[12px] text-[#86909c]">库存同步机制</div>
          <div className="mt-1.5 flex items-center gap-1.5 text-[15px] font-semibold leading-none text-[#009a29]">
            <span className="h-2 w-2 rounded-full bg-[#00b42a]" /> 实时直连生效
          </div>
          <div className="mt-2 text-[11px] text-[#86909c]">调库存后前台查询秒级更新</div>
        </div>
      </div>

      {toast && (
        <div className="mb-3.5 rounded-md border border-[#aff0b5] bg-[#e8ffea] px-3.5 py-2 text-[13px] text-[#009a29]">
          {toast}
        </div>
      )}

      {/* Main ERP Table Card */}
      <div className="flex flex-1 flex-col overflow-hidden rounded-lg border border-[#e5e6eb] bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e5e6eb] px-4">
          <div className="flex items-center gap-4 overflow-x-auto">
            {['ALL', ...categories].map((cat) => {
              const active = category === cat
              return (
                <button
                  key={cat}
                  onClick={() => setCategory(cat)}
                  className={`relative shrink-0 py-3 text-[13px] transition-colors ${
                    active ? 'font-medium text-[#165dff]' : 'text-[#4e5969] hover:text-[#1d2129]'
                  }`}
                >
                  {cat === 'ALL' ? '全部商品' : cat}
                  {active && <span className="absolute right-0 bottom-0 left-0 h-[2px] bg-[#165dff]" />}
                </button>
              )
            })}
          </div>

          <div className="flex items-center gap-2.5 py-2">
            <label className="flex cursor-pointer items-center gap-1.5 text-[12px] text-[#4e5969] select-none">
              <input
                type="checkbox"
                checked={onlyAlert}
                onChange={(e) => setOnlyAlert(e.target.checked)}
                className="h-3.5 w-3.5 rounded border-[#c9cdd4] accent-[#165dff]"
              />
              仅看库存预警
            </label>
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#86909c]" />
              <input
                value={kw}
                onChange={(e) => setKw(e.target.value)}
                placeholder="搜索商品名称 / SKU / 面料"
                className="h-8 w-52 rounded-md border border-[#e5e6eb] bg-[#f7f8fa] pl-8 pr-3 text-[12px] text-[#1d2129] outline-none focus:border-[#165dff] focus:bg-white"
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
                <th className="w-8 px-3 py-2.5" />
                <th className="px-3 py-2.5 font-medium">器材信息</th>
                <th className="px-4 py-2.5 font-medium">类目 / 标配配件</th>
                <th className="px-4 py-2.5 text-right font-medium">日租价 / 周租日均</th>
                <th className="px-4 py-2.5 text-right font-medium">月租单量</th>
                <th className="px-4 py-2.5 text-right font-medium">可租台数</th>
                <th className="px-4 py-2.5 text-right font-medium">门店调拨</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#f0f1f5]">
              {visible.map((p) => {
                const isExpanded = expandedSku === p.sku
                const hasLow = (p.stores || []).some((s: any) => s.available_qty < s.safety_stock)
                return (
                  <Fragment key={p.sku}>
                    <tr
                      onClick={() => setExpandedSku(isExpanded ? null : p.sku)}
                      className={`cursor-pointer transition-colors ${isExpanded ? 'bg-[#f2f6ff]/60' : 'hover:bg-[#f7f8fa]/70'}`}
                    >
                      <td className="px-3 py-3 text-[#86909c]">
                        {isExpanded ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
                      </td>
                      <td className="px-3 py-3">
                        <div className="flex items-center gap-3">
                          <img
                            src={p.image_url}
                            alt={p.name}
                            className="h-11 w-11 shrink-0 rounded border border-[#e5e6eb] bg-[#f7f8fa] object-cover"
                          />
                          <div className="min-w-0">
                            <div className="font-medium text-[#1d2129]">
                              {p.name}
                              <span className="ml-1.5 text-[12px] font-normal text-[#86909c]">{p.color}</span>
                            </div>
                            <div className="mt-0.5 flex items-center gap-2 text-[11px] text-[#86909c]">
                              <span className="font-mono">{p.sku}</span>
                              <span>·</span>
                              <span className="max-w-[240px] truncate">{p.fabric}</span>
                            </div>
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <div className="text-[#1d2129]">{p.category}</div>
                        <div className="mt-0.5 text-[11px] text-[#86909c]">{p.sizes}</div>
                      </td>
                      <td className="tabular-nums px-4 py-3 text-right">
                        <div className="font-medium text-[#1d2129]">¥{Number(p.tag_price_cny).toFixed(0)}/天</div>
                        <div className="mt-0.5 text-[11px] text-[#d25f00]">周租 ¥{Number(p.member_price_cny).toFixed(0)}/天</div>
                      </td>
                      <td className="tabular-nums px-4 py-3 text-right text-[#4e5969]">{p.monthly_sales}</td>
                      <td className="tabular-nums px-4 py-3 text-right">
                        <span className={`font-medium ${hasLow ? 'text-[#d25f00]' : 'text-[#1d2129]'}`}>
                          {p.total_stock} 件
                        </span>
                        {hasLow && <div className="mt-0.5 text-[11px] text-[#f53f3f]">有门店偏紧</div>}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <span className="text-[12px] font-medium text-[#165dff]">
                          {isExpanded ? '收起门店' : '调整库存'}
                        </span>
                      </td>
                    </tr>
                    {isExpanded && (
                      <tr className="bg-[#fafbfc]">
                        <td colSpan={7} className="border-t border-[#f0f1f5] px-8 py-3.5">
                          <div className="mb-2 text-[12px] font-medium text-[#4e5969]">
                            各直营门店实时现货调整（共 {(p.stores || []).length} 家门店）
                          </div>
                          <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2 xl:grid-cols-4">
                            {(p.stores || []).map((st: any) => {
                              const isOut = st.available_qty === 0
                              const isLow = st.available_qty > 0 && st.available_qty < st.safety_stock
                              return (
                                <div
                                  key={st.id}
                                  className="flex items-center justify-between rounded-md border border-[#e5e6eb] bg-white px-3 py-2.5"
                                >
                                  <div className="min-w-0 pr-2">
                                    <div className="truncate text-[12px] font-medium text-[#1d2129]">{st.warehouse}</div>
                                    <div className="mt-0.5 flex items-center gap-1.5 text-[11px]">
                                      <span
                                        className={`h-1.5 w-1.5 rounded-full ${
                                          isOut ? 'bg-[#f53f3f]' : isLow ? 'bg-[#ff7d00]' : 'bg-[#00b42a]'
                                        }`}
                                      />
                                      <span className="truncate text-[#86909c]">{st.restock_eta}</span>
                                    </div>
                                  </div>
                                  <div className="flex shrink-0 items-center gap-1.5">
                                    <button
                                      onClick={(e) => {
                                        e.stopPropagation()
                                        adjustStock(st.id, st.available_qty - 1, st.warehouse)
                                      }}
                                      className="flex h-6 w-6 items-center justify-center rounded border border-[#e5e6eb] bg-[#f7f8fa] text-[#4e5969] hover:border-[#c9cdd4] hover:bg-white"
                                      title="减少 1 件"
                                    >
                                      <Minus className="h-3 w-3" />
                                    </button>
                                    <span
                                      className={`tabular-nums w-8 text-center font-mono text-[13px] font-semibold ${
                                        isOut ? 'text-[#f53f3f]' : isLow ? 'text-[#d25f00]' : 'text-[#1d2129]'
                                      }`}
                                    >
                                      {st.available_qty}
                                    </span>
                                    <button
                                      onClick={(e) => {
                                        e.stopPropagation()
                                        adjustStock(st.id, st.available_qty + 5, st.warehouse)
                                      }}
                                      className="flex h-6 w-6 items-center justify-center rounded border border-[#e5e6eb] bg-[#f7f8fa] text-[#4e5969] hover:border-[#c9cdd4] hover:bg-white"
                                      title="补货 5 件"
                                    >
                                      <Plus className="h-3 w-3" />
                                    </button>
                                  </div>
                                </div>
                              )
                            })}
                          </div>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
