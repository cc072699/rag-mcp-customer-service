import { useEffect, useState } from 'react'
import { Minus, Plus, RefreshCw, Store } from 'lucide-react'
import { api } from '../api'

export function ProductsAdminView() {
  const [products, setProducts] = useState<any[]>([])
  const [loading, setLoading] = useState(false)
  const [toast, setToast] = useState<string | null>(null)

  const load = async () => {
    setLoading(true)
    try {
      const res = await api.listAdminProducts()
      setProducts(res.products || [])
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
    setToast(`已将「${storeName}」库存实时更新为 ${qty} 件（前台客服查库存已同步生效）`)
    setTimeout(() => setToast(null), 2800)
    load()
  }

  return (
    <div className="flex h-full flex-1 flex-col overflow-y-auto bg-[#f5f7fa] p-6">
      <div className="mb-5 flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-gray-900">商品与全国门店库存</h1>
          <p className="mt-0.5 text-sm text-gray-500">
            维护在售服饰吊牌价、会员价与各直营门店现货，点击 +/- 调整库存后，前台客服下一秒查到的就是最新数据
          </p>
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

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        {products.map((p) => (
          <div key={p.sku} className="overflow-hidden rounded-xl border border-gray-200 bg-white p-5">
            <div className="flex items-start gap-4">
              <img
                src={p.image_url}
                alt={p.name}
                className="h-24 w-24 shrink-0 rounded-xl border border-gray-100 bg-gray-50 object-cover"
              />
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-medium text-blue-700">
                    {p.category}
                  </span>
                  <span className="text-xs text-gray-400">月销 {p.monthly_sales} 件</span>
                </div>
                <h3 className="mt-1.5 text-base font-semibold text-gray-900">
                  {p.name} <span className="text-sm font-normal text-gray-500">· {p.color}</span>
                </h3>
                <div className="mt-1 text-xs text-gray-500">面料：{p.fabric}</div>
                <div className="mt-2 flex items-baseline gap-3">
                  <span className="text-lg font-bold text-gray-900">¥{Number(p.tag_price_cny).toFixed(0)}</span>
                  <span className="rounded bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-800">
                    黑金会员价 ¥{Number(p.member_price_cny).toFixed(0)}
                  </span>
                  <span className="text-xs text-gray-400">尺码：{p.sizes}</span>
                </div>
              </div>
            </div>

            {/* Store Inventory Live Editor */}
            <div className="mt-4 border-t border-gray-100 pt-3.5">
              <div className="mb-2 flex items-center justify-between text-xs font-medium text-gray-500">
                <span className="flex items-center gap-1.5">
                  <Store className="h-3.5 w-3.5 text-blue-600" /> 各门店实时现货（总库存 {p.total_stock} 件）
                </span>
                <span>点击按钮实时调库存</span>
              </div>
              <div className="space-y-2">
                {(p.stores || []).map((st: any) => (
                  <div
                    key={st.id}
                    className="flex items-center justify-between rounded-lg bg-gray-50 px-3 py-2 text-sm"
                  >
                    <div>
                      <span className="font-medium text-gray-900">{st.warehouse}</span>
                      <span className="ml-2 text-xs text-gray-400">{st.restock_eta}</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => adjustStock(st.id, st.available_qty - 1, st.warehouse)}
                        className="flex h-7 w-7 items-center justify-center rounded-md border border-gray-200 bg-white text-gray-600 hover:bg-gray-100"
                      >
                        <Minus className="h-3.5 w-3.5" />
                      </button>
                      <span
                        className={`w-10 text-center font-mono font-semibold ${
                          st.available_qty === 0
                            ? 'text-red-600'
                            : st.available_qty < st.safety_stock
                              ? 'text-amber-600'
                              : 'text-gray-900'
                        }`}
                      >
                        {st.available_qty}
                      </span>
                      <button
                        onClick={() => adjustStock(st.id, st.available_qty + 5, st.warehouse)}
                        className="flex h-7 w-7 items-center justify-center rounded-md border border-gray-200 bg-white text-gray-600 hover:bg-gray-100"
                      >
                        <Plus className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
