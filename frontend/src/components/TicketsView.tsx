import { useEffect, useState } from 'react'
import { BellRing, ExternalLink, RefreshCw, Search, Table2 } from 'lucide-react'
import { api } from '../api'
import type { TicketItem } from '../types'

interface Props {
  refreshSignal: number
}

const STATUS_META: Record<string, { text: string; dot: string; cls: string }> = {
  PENDING_APPROVAL: { text: '待店长审批', dot: 'bg-[#ff7d00]', cls: 'text-[#d25f00]' },
  OPEN: { text: '处理中', dot: 'bg-[#165dff]', cls: 'text-[#165dff]' },
  APPROVED: { text: '已批准执行', dot: 'bg-[#00b42a]', cls: 'text-[#009a29]' },
  RESOLVED: { text: '已完结', dot: 'bg-[#00b42a]', cls: 'text-[#009a29]' },
  REJECTED: { text: '已驳回', dot: 'bg-[#86909c]', cls: 'text-[#4e5969]' },
}

const TYPE_LABEL: Record<string, string> = {
  refund: '退租 / 退款申请',
  replacement: '配件补发 / 换机',
  address_change: '修改收货地址',
  logistics_exception: '闪送 / 物流异常',
  escalation: '客诉 / 定损复核',
  sales_lead: '企业团租大单',
}

export function TicketsView({ refreshSignal }: Props) {
  const [tickets, setTickets] = useState<TicketItem[]>([])
  const [filter, setFilter] = useState<'all' | 'pending' | 'done'>('all')
  const [kw, setKw] = useState('')
  const [loading, setLoading] = useState(false)
  const [toast, setToast] = useState<string | null>(null)
  const [bitable, setBitable] = useState<any>(null)
  const [syncingBitable, setSyncingBitable] = useState(false)
  const [botPanelOpen, setBotPanelOpen] = useState(false)
  const [webhookInput, setWebhookInput] = useState('')
  const [savingWebhook, setSavingWebhook] = useState(false)
  const [decisionModal, setDecisionModal] = useState<{
    ticket: TicketItem
    decision: 'approve' | 'reject' | 'resolve'
  } | null>(null)
  const [decisionNote, setDecisionNote] = useState('')
  const [submittingDecision, setSubmittingDecision] = useState(false)

  const handleSaveWebhook = async (sendTest: boolean) => {
    setSavingWebhook(true)
    try {
      const res = await api.saveFeishuWebhook(webhookInput.trim(), sendTest)
      setBitable(res.status)
      if (sendTest && res.test) {
        notify(res.test.ok ? '飞书群机器人配置已保存，并成功发送测试提醒卡片！' : `配置已保存，但测试推送失败：${res.test.message}`)
      } else {
        notify('飞书群机器人 Webhook 配置已更新')
      }
      if (res.status?.webhook_configured) setBotPanelOpen(false)
    } finally {
      setSavingWebhook(false)
    }
  }

  const load = async () => {
    setLoading(true)
    try {
      const [res, bt] = await Promise.all([api.listTickets(), api.bitableStatus()])
      setTickets(res.tickets)
      setBitable(bt)
    } finally {
      setLoading(false)
    }
  }

  const handleBitableSync = async () => {
    setSyncingBitable(true)
    try {
      const res = await api.bitableSync()
      notify(res.message || `已同步 ${res.synced} 条工单至飞书多维表格`)
    } finally {
      setSyncingBitable(false)
    }
  }

  useEffect(() => {
    load()
  }, [refreshSignal])

  const notify = (msg: string) => {
    setToast(msg)
    setTimeout(() => setToast(null), 3200)
  }

  const openDecisionModal = (ticket: TicketItem, decision: 'approve' | 'reject' | 'resolve') => {
    setDecisionModal({ ticket, decision })
    if (decision === 'reject') {
      setDecisionNote('设备已出库在途无法拦截，请拒收或签收后原样寄回验机再办理退款')
    } else if (decision === 'approve') {
      setDecisionNote('主管已核实订单与设备状态无误，同意退租并执行原路退款')
    } else {
      setDecisionNote('人工客服已跟进处理完毕')
    }
  }

  const submitDecisionModal = async () => {
    if (!decisionModal || submittingDecision) return
    setSubmittingDecision(true)
    try {
      await api.decideTicket(decisionModal.ticket.ticket_id, decisionModal.decision, decisionNote.trim())
      notify(`工单 ${decisionModal.ticket.ticket_id} 已处理并实时同步至订单库与飞书多维表格`)
      setDecisionModal(null)
      setDecisionNote('')
      load()
    } finally {
      setSubmittingDecision(false)
    }
  }

  const handleReflow = async (tk: TicketItem) => {
    await api.reflowTicket(tk.ticket_id)
    notify(`工单 ${tk.ticket_id} 的处理方案已沉淀至知识库`)
    load()
  }

  const pendingApproval = tickets.filter((t) => t.status === 'PENDING_APPROVAL').length
  const openCount = tickets.filter((t) => t.status === 'OPEN').length
  const doneCount = tickets.filter((t) => ['APPROVED', 'RESOLVED', 'REJECTED'].includes(t.status)).length
  const reflowedCount = tickets.filter((t) => t.reflowed_to_kb).length

  const visible = tickets.filter((t) => {
    if (filter === 'pending' && !(t.status === 'PENDING_APPROVAL' || t.status === 'OPEN')) return false
    if (filter === 'done' && !['APPROVED', 'RESOLVED', 'REJECTED'].includes(t.status)) return false
    const q = kw.trim().toLowerCase()
    if (!q) return true
    return (
      t.ticket_id.toLowerCase().includes(q) ||
      t.order_id.toLowerCase().includes(q) ||
      t.reason.toLowerCase().includes(q)
    )
  })

  return (
    <div className="flex h-full flex-1 flex-col overflow-y-auto p-5">
      {/* KPI Strip */}
      <div className="mb-4 grid grid-cols-2 gap-3.5 lg:grid-cols-4">
        <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
          <div className="text-[12px] text-[#86909c]">待店长审批</div>
          <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#d25f00]">{pendingApproval}</div>
          <div className="mt-1.5 text-[11px] text-[#86909c]">超 ¥500 退租与改址自动挂起</div>
        </div>
        <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
          <div className="text-[12px] text-[#86909c]">跟进处理中</div>
          <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#165dff]">{openCount}</div>
          <div className="mt-1.5 text-[11px] text-[#86909c]">含配送异常与团购询盘</div>
        </div>
        <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
          <div className="text-[12px] text-[#86909c]">已闭环工单</div>
          <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#009a29]">{doneCount}</div>
          <div className="mt-1.5 text-[11px] text-[#86909c]">已批准、完结或驳回</div>
        </div>
        <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
          <div className="text-[12px] text-[#86909c]">已沉淀至知识库</div>
          <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#1d2129]">{reflowedCount}</div>
          <div className="mt-1.5 text-[11px] text-[#86909c]">典型案例回流后即时生效</div>
        </div>
      </div>

      {toast && (
        <div className="mb-3.5 rounded-md border border-[#aff0b5] bg-[#e8ffea] px-3.5 py-2 text-[13px] text-[#009a29]">
          {toast}
        </div>
      )}

      {/* Main Table Card */}
      <div className="flex flex-1 flex-col overflow-hidden rounded-lg border border-[#e5e6eb] bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e5e6eb] px-4">
          <div className="flex items-center gap-5">
            {[
              { id: 'all', label: '全部工单', count: tickets.length },
              { id: 'pending', label: '待审批 / 处理中', count: pendingApproval + openCount },
              { id: 'done', label: '已闭环', count: doneCount },
            ].map((t) => {
              const active = filter === t.id
              return (
                <button
                  key={t.id}
                  onClick={() => setFilter(t.id as any)}
                  className={`relative py-3 text-[13px] transition-colors ${
                    active ? 'font-medium text-[#165dff]' : 'text-[#4e5969] hover:text-[#1d2129]'
                  }`}
                >
                  <span>{t.label}</span>
                  <span className="tabular-nums ml-1 text-[12px] text-[#86909c]">{t.count}</span>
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
                placeholder="搜索工单号 / 订单号 / 原因"
                className="h-8 w-56 rounded-md border border-[#e5e6eb] bg-[#f7f8fa] pl-8 pr-3 text-[12px] text-[#1d2129] outline-none focus:border-[#165dff] focus:bg-white"
              />
            </div>
            <button
              onClick={load}
              className="inline-flex h-8 items-center gap-1.5 rounded-md border border-[#e5e6eb] bg-white px-3 text-[12px] text-[#4e5969] hover:border-[#c9cdd4]"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} /> 刷新
            </button>
            <button
              onClick={() => setBotPanelOpen((v) => !v)}
              className={`inline-flex h-8 items-center gap-1.5 rounded-md border px-3 text-[12px] font-medium transition ${
                bitable?.webhook_configured
                  ? 'border-[#aff0b5] bg-[#e8ffea] text-[#009a29]'
                  : 'border-[#e5e6eb] bg-white text-[#4e5969] hover:border-[#3370FF] hover:text-[#3370FF]'
              }`}
            >
              <BellRing className="h-3.5 w-3.5" />
              {bitable?.webhook_configured ? '飞书机器人提醒已开启' : '配置飞书机器人提醒'}
            </button>
            <button
              disabled={syncingBitable || !bitable?.configured}
              onClick={handleBitableSync}
              className="inline-flex h-8 items-center gap-1.5 rounded-md bg-[#3370FF] px-3 text-[12px] font-medium text-white hover:bg-[#245BDB] disabled:opacity-50"
            >
              <Table2 className="h-3.5 w-3.5" />
              {syncingBitable ? '同步中…' : '同步飞书多维表格'}
            </button>
            {bitable?.url && (
              <a
                href={bitable.url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex h-8 items-center gap-1 rounded-md border border-[#e5e6eb] bg-white px-2.5 text-[12px] text-[#3370FF] hover:border-[#3370FF]"
              >
                打开台账 <ExternalLink className="h-3 w-3" />
              </a>
            )}
          </div>
        </div>

        {botPanelOpen && (
          <div className="border-b border-[#e5e6eb] bg-[#f7f8fa] px-4 py-3 text-[12px]">
            <div className="mb-2 flex items-center justify-between">
              <span className="font-medium text-[#1d2129]">
                飞书群机器人 Webhook 实时提醒（新工单写入多维表格 & 客户发起转人工时自动推送群卡片）
              </span>
              {bitable?.webhook_masked && (
                <span className="font-mono text-[11px] text-[#009a29]">当前已配置：{bitable.webhook_masked}</span>
              )}
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <input
                value={webhookInput}
                onChange={(e) => setWebhookInput(e.target.value)}
                placeholder="粘贴飞书群自定义机器人 Webhook：https://open.feishu.cn/open-apis/bot/v2/hook/..."
                className="h-8 min-w-[340px] flex-1 rounded-md border border-[#e5e6eb] bg-white px-3 text-[12px] outline-none focus:border-[#3370FF]"
              />
              <button
                disabled={savingWebhook || !webhookInput.trim()}
                onClick={() => handleSaveWebhook(true)}
                className="h-8 rounded-md bg-[#3370FF] px-3 text-[12px] font-medium text-white hover:bg-[#245BDB] disabled:opacity-50"
              >
                {savingWebhook ? '推送中…' : '保存并发送测试提醒'}
              </button>
              <button
                onClick={() => setBotPanelOpen(false)}
                className="h-8 rounded-md border border-[#e5e6eb] bg-white px-2.5 text-[12px] text-[#4e5969] hover:border-[#c9cdd4]"
              >
                收起
              </button>
            </div>
            <div className="mt-1.5 text-[11px] text-[#86909c]">
              提示：在飞书群 → 设置 → 群机器人 → 添加「自定义机器人」即可复制 Webhook；也可在飞书多维表格右上角「自动化」里设置「当新增记录时发送飞书消息」双重保障。
            </div>
          </div>
        )}

        <div className="flex-1 overflow-x-auto">
          <table className="w-full border-collapse text-left text-[13px]">
            <thead>
              <tr className="border-b border-[#e5e6eb] bg-[#f7f8fa] text-[12px] text-[#4e5969]">
                <th className="px-4 py-2.5 font-medium">工单号 / 关联订单</th>
                <th className="px-4 py-2.5 font-medium">工单类型</th>
                <th className="px-4 py-2.5 text-right font-medium">涉及金额</th>
                <th className="px-4 py-2.5 font-medium">状态</th>
                <th className="px-4 py-2.5 font-medium">诉求与备注</th>
                <th className="px-4 py-2.5 text-right font-medium">操作</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#f0f1f5]">
              {visible.map((tk) => {
                const st = STATUS_META[tk.status] || { text: tk.status, dot: 'bg-[#86909c]', cls: 'text-[#4e5969]' }
                return (
                  <tr key={tk.ticket_id} className="transition-colors hover:bg-[#f7f8fa]/70">
                    <td className="px-4 py-3">
                      <div className="font-mono text-[12px] font-medium text-[#1d2129]">{tk.ticket_id}</div>
                      <div className="mt-0.5 font-mono text-[11px] text-[#86909c]">
                        {tk.order_id} · {tk.created_at}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-[#1d2129]">{TYPE_LABEL[tk.ticket_type] || tk.ticket_type}</td>
                    <td className="tabular-nums px-4 py-3 text-right font-medium text-[#1d2129]">
                      ¥{tk.amount_usd.toFixed(0)}
                    </td>
                    <td className="px-4 py-3">
                      <span className={`inline-flex items-center gap-1.5 text-[12px] font-medium ${st.cls}`}>
                        <span className={`h-1.5 w-1.5 rounded-full ${st.dot}`} />
                        {st.text}
                      </span>
                    </td>
                    <td className="max-w-md px-4 py-3">
                      <div className="text-[#1d2129]">{tk.reason}</div>
                      {tk.resolution_note && (
                        <div className="mt-0.5 text-[12px] text-[#86909c]">处理备注：{tk.resolution_note}</div>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-3 text-[12px] font-medium">
                        {tk.status === 'PENDING_APPROVAL' && (
                          <>
                            <button
                              onClick={() => openDecisionModal(tk, 'approve')}
                              className="text-[#165dff] hover:underline"
                            >
                              同意
                            </button>
                            <button
                              onClick={() => openDecisionModal(tk, 'reject')}
                              className="text-[#f53f3f] hover:underline"
                            >
                              驳回
                            </button>
                          </>
                        )}
                        {tk.status === 'OPEN' && (
                          <button
                            onClick={() => openDecisionModal(tk, 'resolve')}
                            className="text-[#165dff] hover:underline"
                          >
                            标记完成
                          </button>
                        )}
                        {!tk.reflowed_to_kb ? (
                          <button
                            onClick={() => handleReflow(tk)}
                            className="text-[#4e5969] hover:text-[#165dff]"
                          >
                            沉淀FAQ
                          </button>
                        ) : (
                          <span className="font-normal text-[#c9cdd4]">已沉淀</span>
                        )}
                      </div>
                    </td>
                  </tr>
                )
              })}
              {visible.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-12 text-center text-[13px] text-[#86909c]">
                    暂无工单记录
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Approval / Rejection Opinion Modal */}
      {decisionModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/35 p-4">
          <div className="w-full max-w-md rounded-xl border border-[#e5e6eb] bg-white p-5 shadow-xl">
            <div className="text-[15px] font-semibold text-[#1d2129]">
              {decisionModal.decision === 'reject'
                ? '驳回工单申请 · 填写驳回意见'
                : decisionModal.decision === 'approve'
                  ? '同意工单申请 · 填写审批意见'
                  : '标记工单完成 · 填写处理结论'}
            </div>
            <div className="mt-1 font-mono text-[12px] text-[#86909c]">
              {decisionModal.ticket.ticket_id} · 订单 {decisionModal.ticket.order_id} · ¥{decisionModal.ticket.amount_usd.toFixed(0)}
            </div>

            <div className="mt-3 flex flex-wrap gap-1.5">
              {(decisionModal.decision === 'reject'
                ? [
                    '设备已出库在途无法拦截，请拒收或签收后原样寄回验机再办理退款',
                    '设备已签收启用，暂不支持全额退款，可按实际天数折算提前退租',
                    '需补充设备完好凭证照片后重新提交审核',
                  ]
                : [
                    '主管已核实订单与设备状态无误，同意退租并执行原路退款',
                    '已协调顺丰拦截成功，同意全额退款',
                    '已为客户补发配件并同步物流单号',
                  ]
              ).map((preset) => (
                <button
                  key={preset}
                  type="button"
                  onClick={() => setDecisionNote(preset)}
                  className="rounded-md border border-[#e5e6eb] bg-[#f7f8fa] px-2.5 py-1 text-left text-[11px] text-[#4e5969] hover:border-[#165dff] hover:text-[#165dff]"
                >
                  {preset}
                </button>
              ))}
            </div>

            <textarea
              rows={3}
              value={decisionNote}
              onChange={(e) => setDecisionNote(e.target.value)}
              placeholder="请输入审批/驳回意见（将同步回写飞书多维表格，并在客户查询工单时展示）"
              className="mt-3 w-full rounded-lg border border-[#e5e6eb] bg-white p-2.5 text-[13px] text-[#1d2129] outline-none focus:border-[#165dff]"
            />

            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                disabled={submittingDecision}
                onClick={() => setDecisionModal(null)}
                className="h-8 rounded-md border border-[#e5e6eb] bg-white px-3.5 text-[12px] text-[#4e5969] hover:bg-[#f7f8fa]"
              >
                取消
              </button>
              <button
                type="button"
                disabled={submittingDecision || !decisionNote.trim()}
                onClick={submitDecisionModal}
                className={`h-8 rounded-md px-4 text-[12px] font-medium text-white disabled:opacity-50 ${
                  decisionModal.decision === 'reject'
                    ? 'bg-[#f53f3f] hover:bg-[#d93030]'
                    : 'bg-[#165dff] hover:bg-[#0e42d2]'
                }`}
              >
                {submittingDecision ? '同步中…' : decisionModal.decision === 'reject' ? '确认驳回并同步飞书' : '确认提交并同步飞书'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
