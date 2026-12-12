import { useState } from 'react'
import { CustomersAdminView } from './CustomersAdminView'
import { OrdersAdminView } from './OrdersAdminView'
import { ProductsAdminView } from './ProductsAdminView'

type DataTab = 'orders' | 'products' | 'customers'

export function BusinessDataHub() {
  const [tab, setTab] = useState<DataTab>('orders')

  return (
    <div className="flex h-full min-h-0 flex-1 flex-col overflow-hidden">
      <div className="flex shrink-0 items-center justify-between border-b border-[#e5e6eb] bg-white px-5">
        <div className="flex items-center gap-6">
          {[
            { id: 'orders', label: '租赁订单（MCP 查单联调）' },
            { id: 'products', label: '器材目录与四城可租档期' },
            { id: 'customers', label: '租客与企业档案' },
          ].map((t) => {
            const active = tab === t.id
            return (
              <button
                key={t.id}
                onClick={() => setTab(t.id as DataTab)}
                className={`relative py-3 text-[13px] transition-colors ${
                  active ? 'font-medium text-[#165dff]' : 'text-[#4e5969] hover:text-[#1d2129]'
                }`}
              >
                {t.label}
                {active && <span className="absolute right-0 bottom-0 left-0 h-[2px] bg-[#165dff]" />}
              </button>
            )
          })}
        </div>
        <span className="hidden text-[11px] text-[#86909c] md:inline">
          辅助业务底座 · 修改订单状态或门店库存后，智能客服查库实时同步生效
        </span>
      </div>

      <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
        {tab === 'orders' && <OrdersAdminView />}
        {tab === 'products' && <ProductsAdminView />}
        {tab === 'customers' && <CustomersAdminView />}
      </div>
    </div>
  )
}
