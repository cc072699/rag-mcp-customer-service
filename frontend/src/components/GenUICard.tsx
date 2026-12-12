import { useState } from 'react'
import { ArrowRight, Check, CheckCircle2, LocateFixed, MapPin, Truck, X } from 'lucide-react'
import { api } from '../api'
import type { UICard } from '../types'
import { AmapDeliveryCard } from './AmapDeliveryCard'

interface Props {
  card: UICard
  onTicketUpdated?: () => void
  onSendMessage?: (text: string) => void
}

function getProductImage(sku?: string): string {
  const s = (sku || '').toUpperCase()
  if (s.includes('POCKET')) return '/images/gear-pocket3.jpg'
  if (s.includes('A7M4')) return '/images/gear-a7m4.jpg'
  if (s.includes('X100')) return '/images/gear-x100vi.jpg'
  if (s.includes('S24')) return '/images/gear-s24u.jpg'
  if (s.includes('AIR3')) return '/images/gear-air3s.jpg'
  if (s.includes('MBP')) return '/images/gear-mbp14.jpg'
  if (s.includes('SIGMA')) return '/images/gear-sigma2470.jpg'
  if (s.includes('RS4')) return '/images/gear-rs4pro.jpg'
  if (s.includes('IPAD')) return '/images/gear-ipad13.jpg'
  if (s.includes('PS5')) return '/images/gear-ps5pro.jpg'
  if (s.includes('XGIMI')) return '/images/gear-xgimi.jpg'
  if (s.includes('QUEST')) return '/images/gear-quest3.jpg'
  return '/images/gear-pocket3.jpg'
}

const ORDER_STATUS_CN: Record<string, string> = {
  PROCESSING: '待发货',
  SHIPPED: '配送中',
  DELIVERED: '已签收',
  REFUNDED: '已退款',
}

export function GenUICard({ card, onTicketUpdated, onSendMessage }: Props) {
  const [deciding, setDeciding] = useState(false)
  const [localStatus, setLocalStatus] = useState<string | null>(null)
  const [locating, setLocating] = useState(false)
  const [locError, setLocError] = useState<string | null>(null)
  const [manualAddr, setManualAddr] = useState('')
  const [refundReason, setRefundReason] = useState<string>(
    card.type === 'refund_confirm_card' ? card.data?.reasons?.[0] || '临时改期/行程有变' : '临时改期/行程有变'
  )
  const [refundNote, setRefundNote] = useState('')
  const [refundSubmitting, setRefundSubmitting] = useState(false)
  const [refundResult, setRefundResult] = useState<{
    ticket_id?: string
    status?: string
    auto_refunded?: boolean
    message?: string
    cancelled?: boolean
  } | null>(null)
  const [copiedBooking, setCopiedBooking] = useState(false)

  if (card.type === 'booking_guide_card') {
    const d = card.data
    const copyConfig = () => {
      const summary = `深域租机预约配置：${d.product_name}（${d.sku}）｜租期 ${d.days} 天（${d.tier_label}）｜纯租金 ¥${d.rent_total}（含安心保 ¥${d.total_with_insurance}）｜取还门店：${d.warehouse}`
      navigator.clipboard?.writeText(summary).catch(() => {})
      setCopiedBooking(true)
      setTimeout(() => setCopiedBooking(false), 3500)
    }

    return (
      <div className="overflow-hidden rounded-2xl border border-blue-200 bg-white shadow-xs">
        <div className="flex items-center justify-between border-b border-blue-100 bg-blue-50/70 px-4 py-2.5">
          <div className="flex items-center gap-2 text-[14px] font-semibold text-blue-900">
            <span>官方小程序下单引导卡</span>
            <span className="rounded-full bg-white px-2 py-0.5 text-[11px] font-medium text-blue-700">
              {d.tier_label}
            </span>
          </div>
          <span className="text-[11px] text-blue-700">实名免押 · 官方收银台</span>
        </div>

        <div className="p-4">
          <div className="flex items-center gap-3 rounded-xl bg-gray-50 p-3">
            <img
              src={getProductImage(d.sku)}
              alt={d.product_name}
              className="h-12 w-12 shrink-0 rounded-lg border border-gray-200 object-cover"
            />
            <div className="min-w-0 flex-1">
              <div className="truncate text-[14px] font-medium text-gray-900">{d.product_name}</div>
              <div className="mt-0.5 text-xs text-gray-500">
                租期 {d.days} 天 · 推荐门店：{d.warehouse}
              </div>
            </div>
            <div className="text-right">
              <div className="text-[11px] text-gray-400">预估纯租金</div>
              <div className="tabular-nums text-[16px] font-semibold text-blue-700">¥{d.rent_total}</div>
            </div>
          </div>

          <div className="mt-2.5 flex items-center justify-between rounded-xl bg-emerald-50/60 px-3.5 py-2 text-xs text-emerald-900">
            <span>可选 15%「安心保」碎屏/磕碰免赔 80%：+¥{d.insurance_fee}</span>
            <span className="font-semibold">含保合计 ¥{d.total_with_insurance}</span>
          </div>

          <div className="mt-2.5 text-[11px] leading-relaxed text-gray-500">
            合规提示：因涉及本人实名认证、支付宝芝麻信用免押授权及电子租赁协议签署，客服窗口不代扣款，请前往官方小程序完成下单。
          </div>

          <div className="mt-3.5 flex flex-wrap items-center justify-end gap-2">
            <button
              type="button"
              onClick={() => onSendMessage?.(`帮我查下 ${d.product_name} 在各直营门店的实时现货库存`)}
              className="rounded-xl border border-gray-200 bg-white px-3.5 py-2 text-xs font-medium text-gray-600 transition hover:bg-gray-50"
            >
              查门店实时现货
            </button>
            <button
              type="button"
              onClick={copyConfig}
              className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-medium text-white transition hover:bg-blue-700"
            >
              {copiedBooking ? <CheckCircle2 className="h-3.5 w-3.5" /> : <ArrowRight className="h-3.5 w-3.5" />}
              {copiedBooking ? '已复制配置！打开微信/支付宝搜索「深域租机」下单' : '复制配置 · 前往官方小程序下单'}
            </button>
          </div>
        </div>
      </div>
    )
  }

  if (card.type === 'refund_confirm_card') {
    const d = card.data
    const reasons: string[] = d.reasons || ['临时改期/行程有变', '想换租其他机型', '物流配送较慢', '下单拍错/不需要了']

    const handleConfirmRefund = async () => {
      if (refundSubmitting) return
      setRefundSubmitting(true)
      try {
        const res = await api.confirmRefund({
          session_id: d.session_id || 'demo-session',
          order_id: d.order_id,
          reason: refundReason,
          note: refundNote,
          customer_name: d.customer_name || '在线顾客',
        })
        setRefundResult({
          ticket_id: res.ticket?.ticket_id,
          status: res.ticket?.status,
          auto_refunded: res.auto_refunded,
          message: res.message,
        })
        onTicketUpdated?.()
      } catch (err: any) {
        setRefundResult({ message: `提交失败：${err?.message || '请稍后重试'}` })
      } finally {
        setRefundSubmitting(false)
      }
    }

    return (
      <div className="overflow-hidden rounded-2xl border border-amber-200 bg-white shadow-xs">
        <div className="flex items-center justify-between border-b border-amber-100 bg-amber-50/70 px-4 py-2.5">
          <div className="flex items-center gap-2 text-[14px] font-semibold text-amber-900">
            <span>退租 / 退款申请确认单</span>
            <span className="rounded-full bg-white px-2 py-0.5 text-[11px] font-medium text-amber-700">
              {ORDER_STATUS_CN[d.status] || d.status}
            </span>
          </div>
          <span className="font-mono text-xs text-amber-700">{d.order_id}</span>
        </div>

        <div className="p-4">
          {/* Order summary */}
          <div className="flex items-center gap-3 rounded-xl bg-gray-50 p-3">
            <img
              src={getProductImage(d.sku)}
              alt={d.product_name}
              className="h-12 w-12 shrink-0 rounded-lg border border-gray-200 object-cover"
            />
            <div className="min-w-0 flex-1">
              <div className="truncate text-[14px] font-medium text-gray-900">{d.product_name}</div>
              <div className="mt-0.5 text-xs text-gray-500">
                发货门店：{d.warehouse} · 租客：{d.customer_name}
              </div>
            </div>
            <div className="text-right">
              <div className="text-[11px] text-gray-400">预计退款</div>
              <div className="tabular-nums text-[16px] font-semibold text-gray-900">
                ¥{Number(d.amount_cny || 0).toFixed(0)}
              </div>
            </div>
          </div>

          {/* Live status rule notice */}
          <div className="mt-3 rounded-xl border border-blue-100 bg-blue-50/50 px-3.5 py-2.5 text-[12px] leading-relaxed text-blue-900">
            <span className="font-semibold">处理规则：</span>
            {d.rule_text}
          </div>

          {refundResult ? (
            <div
              className={`mt-3.5 rounded-xl border px-3.5 py-3 text-[13px] ${
                refundResult.cancelled
                  ? 'border-gray-200 bg-gray-50 text-gray-600'
                  : 'border-emerald-200 bg-emerald-50/70 text-emerald-900'
              }`}
            >
              {refundResult.cancelled ? (
                <span>已取消本次退款申请，您可以直接咨询改期或换机方案。</span>
              ) : (
                <div className="space-y-1">
                  <div className="flex items-center justify-between font-semibold">
                    <span className="inline-flex items-center gap-1.5">
                      <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                      {refundResult.auto_refunded ? '全额秒退已完成' : '退款工单已正式提交'}
                    </span>
                    {refundResult.ticket_id && (
                      <span className="rounded bg-white px-2 py-0.5 font-mono text-xs text-emerald-700">
                        {refundResult.ticket_id}
                      </span>
                    )}
                  </div>
                  <p className="text-xs leading-relaxed text-emerald-800">{refundResult.message}</p>
                </div>
              )}
            </div>
          ) : (
            <>
              {/* Reason selector */}
              <div className="mt-3.5">
                <div className="mb-1.5 text-xs font-medium text-gray-600">请选择退款原因</div>
                <div className="flex flex-wrap gap-1.5">
                  {reasons.map((r) => (
                    <button
                      key={r}
                      type="button"
                      onClick={() => setRefundReason(r)}
                      className={`rounded-full border px-3 py-1 text-xs transition ${
                        refundReason === r
                          ? 'border-blue-500 bg-blue-50 font-medium text-blue-700'
                          : 'border-gray-200 bg-white text-gray-600 hover:border-gray-300'
                      }`}
                    >
                      {r}
                    </button>
                  ))}
                </div>
                <input
                  value={refundNote}
                  onChange={(e) => setRefundNote(e.target.value)}
                  placeholder="补充说明（选填，例如：希望改到下周末取机）"
                  className="mt-2.5 h-8 w-full rounded-lg border border-gray-200 bg-gray-50 px-3 text-xs text-gray-800 outline-none focus:border-blue-500 focus:bg-white"
                />
              </div>

              {/* Action buttons */}
              <div className="mt-4 flex items-center justify-end gap-2">
                <button
                  type="button"
                  disabled={refundSubmitting}
                  onClick={() => {
                    setRefundResult({ cancelled: true })
                    onSendMessage?.(`我暂不退单 ${d.order_id} 了，帮我看看能不能直接改期或换机型`)
                  }}
                  className="rounded-xl border border-gray-200 bg-white px-3.5 py-2 text-xs font-medium text-gray-600 transition hover:bg-gray-50"
                >
                  暂不退款 · 咨询改期换机
                </button>
                <button
                  type="button"
                  disabled={refundSubmitting}
                  onClick={handleConfirmRefund}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-medium text-white transition hover:bg-blue-700 disabled:opacity-50"
                >
                  <Check className="h-3.5 w-3.5" />
                  {refundSubmitting ? '正在生成工单…' : '确认提交退款申请'}
                </button>
              </div>
            </>
          )}
        </div>
      </div>
    )
  }

  if (card.type === 'location_request_card') {
    const requestBrowserLocation = () => {
      if (!navigator.geolocation) {
        setLocError('当前浏览器不支持定位，请直接输入地铁站或商圈名称。')
        return
      }
      setLocating(true)
      setLocError(null)
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          setLocating(false)
          const { latitude, longitude } = pos.coords
          onSendMessage?.(
            `已授权当前定位 [GPS:${latitude.toFixed(5)},${longitude.toFixed(5)}]，帮我查最近的深域租机门店距离和同城闪送时间`
          )
        },
        () => {
          setLocating(false)
          setLocError('未能获取定位权限，您可以在下方直接输入附近的地铁站或商圈（如“高新中地铁站”）。')
        },
        { enableHighAccuracy: true, timeout: 8000 }
      )
    }

    return (
      <div className="rounded-2xl border border-blue-200/80 bg-white p-4 shadow-2xs">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-blue-600">
            <LocateFixed className="h-5 w-5" />
          </div>
          <div className="flex-1">
            <div className="text-[15px] font-semibold text-gray-900">
              {card.data.title || '授权获取您的当前位置'}
            </div>
            <p className="mt-1 text-[13px] leading-relaxed text-gray-500">
              {card.data.desc || '授权后即可通过高德地图实时测算最近门店距离、骑行时长与同城 1 小时闪送资格。'}
            </p>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <button
                disabled={locating}
                onClick={requestBrowserLocation}
                className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-blue-700 disabled:opacity-50"
              >
                <LocateFixed className="h-4 w-4" />
                {locating ? '正在获取定位权限…' : '授权获取当前定位'}
              </button>
              <form
                onSubmit={(e) => {
                  e.preventDefault()
                  if (manualAddr.trim()) {
                    onSendMessage?.(manualAddr.trim())
                    setManualAddr('')
                  }
                }}
                className="flex flex-1 items-center gap-1.5"
              >
                <input
                  value={manualAddr}
                  onChange={(e) => setManualAddr(e.target.value)}
                  placeholder="或输入地铁站/商圈，如：高新中地铁站"
                  className="min-w-44 flex-1 rounded-xl border border-gray-200 bg-gray-50 px-3 py-2 text-sm outline-none focus:border-blue-500 focus:bg-white"
                />
                <button
                  type="submit"
                  disabled={!manualAddr.trim()}
                  className="rounded-xl border border-gray-200 bg-white px-3 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-40"
                >
                  测距
                </button>
              </form>
            </div>
            {locError && <div className="mt-2 text-xs text-amber-700">{locError}</div>}
          </div>
        </div>
      </div>
    )
  }

  if (card.type === 'amap_delivery_card') {
    return <AmapDeliveryCard data={card.data as any} />
  }

  if (card.type === 'order_card') {
    const o = card.data.order
    if (!o) return null
    return (
      <div className="overflow-hidden rounded-2xl border border-gray-200/90 bg-white p-4 shadow-2xs">
        <div className="flex items-center gap-4">
          <img
            src={getProductImage(o.sku)}
            alt={o.product_name}
            className="h-18 w-18 shrink-0 rounded-xl border border-gray-100 bg-gray-50 object-cover"
          />
          <div className="min-w-0 flex-1">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[13px] text-gray-400">
                订单 {o.order_id} · {o.channel}
              </span>
              <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-medium text-blue-700">
                {ORDER_STATUS_CN[o.status] || o.status}
              </span>
            </div>
            <div className="mt-1 truncate text-[15px] font-semibold text-gray-900">{o.product_name}</div>
            <div className="mt-1 flex items-center justify-between text-sm">
              <span className="text-gray-500">
                数量 {o.quantity} · {o.warehouse} 发货
              </span>
              <span className="font-semibold text-gray-900">¥{Number(o.amount_cny ?? o.amount_usd).toFixed(0)}</span>
            </div>
          </div>
        </div>
        <div className="mt-3 flex items-center gap-1.5 border-t border-gray-100 pt-2.5 text-[13px] text-gray-500">
          <MapPin className="h-4 w-4 shrink-0 text-gray-400" />
          <span className="truncate">
            {o.customer_name} · {o.shipping_address}
          </span>
        </div>
      </div>
    )
  }

  if (card.type === 'shipment_card') {
    const s = card.data
    const isAbnormal = s.status === 'CUSTOMS_DELAY' || s.status === 'DELIVERY_FAILED'
    return (
      <div className="overflow-hidden rounded-2xl border border-gray-200/90 bg-white p-4 shadow-2xs">
        <div className="mb-3 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-sm font-semibold text-gray-900">
            <Truck className="h-4 w-4 text-blue-600" />
            <span>{s.carrier}</span>
            <span className="font-mono text-[13px] font-normal text-gray-400">{s.tracking_no}</span>
          </div>
          <span
            className={`rounded-full px-3 py-0.5 text-xs font-medium ${
              isAbnormal ? 'bg-red-50 text-red-600' : 'bg-emerald-50 text-emerald-700'
            }`}
          >
            {s.status === 'CUSTOMS_DELAY'
              ? `同城超时 ${s.delay_minutes ?? s.delay_hours} 分钟`
              : s.status === 'DELIVERY_FAILED'
                ? '派送未果'
                : s.status === 'DELIVERED'
                  ? '已签收'
                  : '配送中'}
          </span>
        </div>

        {s.compensation_eligible && (
          <div className="mb-3 rounded-xl bg-amber-50 px-3.5 py-2 text-[13px] text-amber-800">
            可享延误补偿：{s.recommended_compensation}
          </div>
        )}

        <div className="space-y-3 border-l-2 border-gray-100 pl-4">
          {(s.events || []).map((ev: any, i: number) => {
            const isLatest = i === (s.events || []).length - 1
            return (
              <div key={i} className="relative">
                <span
                  className={`absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full ${
                    isLatest && isAbnormal ? 'bg-red-500' : isLatest ? 'bg-blue-600' : 'bg-gray-300'
                  }`}
                />
                <div className="text-xs text-gray-400">
                  {ev.time} · {ev.location}
                </div>
                <div className={`mt-0.5 text-sm ${isLatest ? 'font-medium text-gray-900' : 'text-gray-600'}`}>
                  {ev.desc}
                </div>
              </div>
            )
          })}
        </div>
      </div>
    )
  }

  if (card.type === 'inventory_card') {
    const items = (card.data.items || []).slice(0, 5)
    const firstSku = items[0]?.sku
    return (
      <div className="overflow-hidden rounded-2xl border border-gray-200/90 bg-white p-4 shadow-2xs">
        <div className="mb-3 flex items-center gap-3">
          <img
            src={getProductImage(firstSku)}
            alt={items[0]?.product_name || '商品'}
            className="h-12 w-12 rounded-xl border border-gray-100 bg-gray-50 object-cover"
          />
          <div>
            <div className="text-[15px] font-semibold text-gray-900">
              {items[0]?.product_name || '门店现货情况'}
            </div>
            <div className="text-[13px] text-gray-400">直营门店实时可租档期</div>
          </div>
        </div>
        <div className="divide-y divide-gray-100">
          {items.map((it: any, idx: number) => (
            <div key={idx} className="flex items-center justify-between py-2.5 text-sm">
              <div>
                <span className="font-medium text-gray-900">{it.warehouse}</span>
                <span className="ml-2 text-[13px] text-gray-400">{it.restock_eta}</span>
              </div>
              <div className="flex items-center gap-3">
                <span className="font-mono font-semibold text-gray-900">{it.available_qty} 台</span>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                    it.stock_status === 'OUT_OF_STOCK'
                      ? 'bg-red-50 text-red-600'
                      : it.stock_status === 'LOW_STOCK'
                        ? 'bg-amber-50 text-amber-700'
                        : 'bg-emerald-50 text-emerald-700'
                  }`}
                >
                  {it.stock_status === 'OUT_OF_STOCK'
                    ? '暂时缺货'
                    : it.stock_status === 'LOW_STOCK'
                      ? '库存偏紧'
                      : '现货充足'}
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>
    )
  }

  if (card.type === 'handoff_card' || card.type === 'hitl_approval_card') {
    const t = card.data
    const isSalesLead = card.type === 'handoff_card' || t.ticket_type === 'sales_lead'
    const status = localStatus || t.status
    const isPending = status === 'PENDING_APPROVAL'
    const fields: { label: string; value: string }[] = t.fields || [
      { label: '关联订单', value: t.order_id || '-' },
      { label: '服务类型', value: t.ticket_type || '-' },
      { label: '涉及金额', value: `$${Number(t.amount_usd || 0).toFixed(2)}` },
      { label: '当前进度', value: status },
    ]

    const handleDecision = async (decision: 'approve' | 'reject') => {
      setDeciding(true)
      try {
        const res = await api.decideTicket(
          t.ticket_id,
          decision,
          decision === 'approve'
            ? isSalesLead
              ? '外贸主管已接管高意向询盘并安排发送正式报价单'
              : '售后主管已批准高风险申请并完成业务落库'
            : '主管复核后暂缓处理'
        )
        setLocalStatus(res.status)
        onTicketUpdated?.()
      } finally {
        setDeciding(false)
      }
    }

    return (
      <div className="relative overflow-hidden rounded-2xl border border-gray-200 bg-white p-5 shadow-xs">
        <div className="mb-4 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <img
              src={isSalesLead ? '/images/customer-hans.jpg' : '/images/agent-avatar.jpg'}
              alt="负责人"
              className="h-10 w-10 rounded-full object-cover ring-2 ring-gray-100"
            />
            <div>
              <div className="text-[15px] font-semibold text-gray-900">
                {t.title || (isSalesLead ? '高意向客户交付单' : '主管确认单')}
              </div>
              <div className="text-[13px] text-gray-400">转交负责人：{t.owner || '专属主管'}</div>
            </div>
          </div>
          <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-700">
            {t.badge || '4/4 项已确认'}
          </span>
        </div>

        {/* Clean 2x2 Confirmed Fields */}
        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
          {fields.map((f, idx) => (
            <div
              key={idx}
              className="flex items-start justify-between gap-2 rounded-xl bg-gray-50 px-3.5 py-2.5"
            >
              <div>
                <div className="text-xs text-gray-400">{f.label}</div>
                <div className="mt-0.5 text-sm font-medium text-gray-900">{f.value}</div>
              </div>
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-blue-500" />
            </div>
          ))}
        </div>

        {/* Recommendation Strip */}
        <div className="mt-3.5 rounded-xl bg-[#faf8f4] px-4 py-3 text-[13px] leading-relaxed text-gray-700">
          <span className="mr-1.5 font-semibold text-gray-900">处理建议：</span>
          {t.recommendation || t.hitl_reason || t.reason}
        </div>

        {/* Action Footer */}
        <div className="mt-4 flex items-center justify-end gap-2.5">
          {isPending ? (
            <>
              <button
                disabled={deciding}
                onClick={() => handleDecision('reject')}
                className="inline-flex items-center gap-1 rounded-xl border border-gray-200 bg-white px-4 py-2 text-sm font-medium text-gray-600 transition hover:bg-gray-50 disabled:opacity-50"
              >
                <X className="h-4 w-4" /> 暂不处理
              </button>
              <button
                disabled={deciding}
                onClick={() => handleDecision('approve')}
                className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-sm font-medium text-white transition disabled:opacity-50 ${
                  isSalesLead ? 'bg-emerald-600 hover:bg-emerald-700' : 'bg-blue-600 hover:bg-blue-700'
                }`}
              >
                <Check className="h-4 w-4" />
                <span>{t.cta_label || '同意并执行'}</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </>
          ) : (
            <div className="inline-flex items-center gap-1.5 text-sm font-medium text-emerald-700">
              <CheckCircle2 className="h-4 w-4" />
              <span>{status === 'APPROVED' ? '已确认并同步业务系统' : `状态：${status}`}</span>
            </div>
          )}
        </div>
      </div>
    )
  }

  if (card.type === 'ticket_card') {
    const t = card.data
    const st = String(t.status || '')
    const isRejected = st === 'REJECTED'
    const isApproved = st === 'APPROVED' || st === 'RESOLVED'
    const isPending = st === 'PENDING_APPROVAL' || st === 'OPEN'
    const statusLabel =
      t.status_cn ||
      (isRejected ? '已驳回' : isApproved ? '已批准执行' : st === 'PENDING_APPROVAL' ? '待主管审批' : '处理中')
    return (
      <div
        className={`rounded-2xl border px-4 py-3 text-sm ${
          isRejected
            ? 'border-red-200 bg-red-50/60'
            : isApproved
              ? 'border-emerald-200 bg-emerald-50/60'
              : 'border-amber-200 bg-amber-50/60'
        }`}
      >
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2 font-medium text-gray-900">
            <span>售后工单（订单 {t.order_id} · ¥{Number(t.amount_cny ?? t.amount_usd ?? 0).toFixed(0)}）</span>
            <span
              className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                isRejected
                  ? 'bg-red-100 text-red-700'
                  : isApproved
                    ? 'bg-emerald-100 text-emerald-700'
                    : isPending
                      ? 'bg-amber-100 text-amber-800'
                      : 'bg-gray-100 text-gray-700'
              }`}
            >
              {statusLabel}
            </span>
          </div>
          <span className="font-mono text-xs text-gray-500">{t.ticket_id}</span>
        </div>
        {t.resolution_note && (
          <div className="mt-1.5 text-xs leading-relaxed text-gray-700">
            <span className="font-semibold">处理意见：</span>
            {t.resolution_note}
          </div>
        )}
      </div>
    )
  }

  return null
}
