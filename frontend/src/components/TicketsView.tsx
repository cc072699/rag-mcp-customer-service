import { useEffect, useState } from 'react'
import { BookPlus, Check, RefreshCw, X } from 'lucide-react'
import { api } from '../api'
import type { TicketItem } from '../types'

interface Props {
  refreshSignal: number
}

const STATUS_LABEL: Record<string, { text: string; cls: string }> = {
  PENDING_APPROVAL: { text: '待店长审批', cls: 'bg-amber-50 text-amber-700 border-amber-200' },
  OPEN: { text: '处理中', cls: 'bg-blue-50 text-blue-700 border-blue-200' },
  APPROVED: { text: '已批准执行', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  RESOLVED: { text: '已完结', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  REJECTED: { text: '已驳回', cls: 'bg-gray-100 text-gray-600 border-gray-200' },
}

const TYPE_LABEL: Record<string, string> = {
  refund: '退款申请',
  replacement: '换货 / 换尺码',
  address_change: '修改收货地址',
  logistics_exception: '配送异常',
  escalation: '客诉升级',
  sales_lead: '企业团购大单',
}

export function TicketsView({ refreshSignal }: Props) {
  const [tickets, setTickets] = useState<TicketItem[]>([])
  const [filter, setFilter] = useState<'all' | 'pending' | 'done'>('all')
  const [loading, setLoading] = useState(false)
  const [toast, setToast] = useState<string | null>(null)

  const load = async () => {
    setLoading(true)
    try {
      const res = await api.listTickets()
      setTickets(res.tickets)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [refreshSignal])

  const notify = (msg: string) => {
    setToast(msg)
    setTimeout(() => setToast(null), 3500)
  }

  const handleDecision = async (id: string, decision: 'approve' | 'reject' | 'resolve') => {
    await api.decideTicket(id, decision)
    notify(`工单 ${id} 已更新并同步至业务数据库`)
    load()
  }

  const handleReflow = async (tk: TicketItem) => {
    await api.reflowTicket(tk.ticket_id)
    notify(`工单 ${tk.ticket_id} 的处置方案已沉淀至知识中心并即时生效`)
    load()
  }

  const pendingCount = tickets.filter((t) => t.status === 'PENDING_APPROVAL').length
  const visible = tickets.filter((t) => {
    if (filter === 'pending') return t.status === 'PENDING_APPROVAL' || t.status === 'OPEN'
    if (filter === 'done') return t.status === 'APPROVED' || t.status === 'RESOLVED' || t.status === 'REJECTED'
    return true
  })

  return (
    <div className="flex h-full flex-1 flex-col overflow-y-auto bg-[#f5f7fa] p-6">
      <div className="mb-5 flex items-center justify-between">
        <div>
          <h1 className="text-base font-semibold text-gray-900">售后工单与主管审批</h1>
          <p className="mt-0.5 text-xs text-gray-500">管理自动创建的售后单、高风险退款/改址审批，并将典型案例沉淀至知识中心</p>
        </div>
        <button
          onClick={load}
          className="inline-flex items-center gap-1.5 rounded-md border border-gray-200 bg-white px-3 py-1.5 text-xs font-medium text-gray-700 hover:bg-gray-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} /> 刷新列表
        </button>
      </div>

      {toast && (
        <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-xs text-emerald-800">
          {toast}
        </div>
      )}

      {/* Filter Tabs */}
      <div className="mb-4 flex items-center justify-between">
        <div className="inline-flex rounded-lg border border-gray-200 bg-white p-0.5 text-xs">
          {[
            { id: 'all', label: `全部工单 (${tickets.length})` },
            { id: 'pending', label: `待处理 / 待审批 (${pendingCount})` },
            { id: 'done', label: '已闭环' },
          ].map((t) => (
            <button
              key={t.id}
              onClick={() => setFilter(t.id as any)}
              className={`rounded-md px-3 py-1.5 font-medium transition ${
                filter === t.id ? 'bg-blue-600 text-white' : 'text-gray-600 hover:text-gray-900'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-gray-200 bg-gray-50/80 text-[11px] text-gray-500">
            <tr>
              <th className="px-4 py-3 font-medium">工单号 / 关联订单</th>
              <th className="px-4 py-3 font-medium">类型与金额</th>
              <th className="px-4 py-3 font-medium">当前状态</th>
              <th className="px-4 py-3 font-medium">问题描述与处理记录</th>
              <th className="px-4 py-3 text-right font-medium">操作</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {visible.map((tk) => {
              const st = STATUS_LABEL[tk.status] || { text: tk.status, cls: 'bg-gray-100 text-gray-600 border-gray-200' }
              return (
                <tr key={tk.ticket_id} className="hover:bg-gray-50/60">
                  <td className="px-4 py-3">
                    <div className="font-mono font-medium text-gray-900">{tk.ticket_id}</div>
                    <div className="mt-0.5 font-mono text-[11px] text-gray-500">{tk.order_id}</div>
                    <div className="text-[10px] text-gray-400">{tk.created_at}</div>
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-medium text-gray-800">{TYPE_LABEL[tk.ticket_type] || tk.ticket_type}</div>
                    <div className="mt-0.5 font-mono font-semibold text-gray-900">¥{tk.amount_usd.toFixed(0)}</div>
                  </td>
                  <td className="px-4 py-3">
                    <span className={`inline-flex rounded border px-2 py-0.5 text-[11px] font-medium ${st.cls}`}>
                      {st.text}
                    </span>
                  </td>
                  <td className="max-w-md px-4 py-3">
                    <div className="text-gray-800">{tk.reason}</div>
                    {tk.resolution_note && (
                      <div className="mt-1 text-[11px] text-gray-500">备注：{tk.resolution_note}</div>
                    )}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="flex flex-wrap justify-end gap-1.5">
                      {tk.status === 'PENDING_APPROVAL' && (
                        <>
                          <button
                            onClick={() => handleDecision(tk.ticket_id, 'approve')}
                            className="inline-flex items-center gap-1 rounded-md bg-blue-600 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-blue-700"
                          >
                            <Check className="h-3 w-3" /> 同意
                          </button>
                          <button
                            onClick={() => handleDecision(tk.ticket_id, 'reject')}
                            className="inline-flex items-center gap-1 rounded-md border border-gray-200 bg-white px-2.5 py-1 text-[11px] font-medium text-gray-700 hover:bg-gray-50"
                          >
                            <X className="h-3 w-3" /> 驳回
                          </button>
                        </>
                      )}
                      {tk.status === 'OPEN' && (
                        <button
                          onClick={() => handleDecision(tk.ticket_id, 'resolve')}
                          className="rounded-md bg-blue-600 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-blue-700"
                        >
                          完成
                        </button>
                      )}
                      {!tk.reflowed_to_kb ? (
                        <button
                          onClick={() => handleReflow(tk)}
                          className="inline-flex items-center gap-1 rounded-md border border-gray-200 bg-white px-2.5 py-1 text-[11px] font-medium text-gray-700 hover:border-blue-300 hover:text-blue-600"
                        >
                          <BookPlus className="h-3 w-3" /> 沉淀知识
                        </button>
                      ) : (
                        <span className="px-2 py-1 text-[11px] text-gray-400">已沉淀</span>
                      )}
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
