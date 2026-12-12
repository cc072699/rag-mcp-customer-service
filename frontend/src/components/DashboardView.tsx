import { useEffect, useState } from 'react'
import { ArrowRight, RefreshCw } from 'lucide-react'
import { api } from '../api'

interface Props {
  refreshSignal: number
  onNavigate: (tab: 'sessions' | 'tickets' | 'knowledge' | 'eval' | 'data') => void
}

const SKILL_NAME_CN: Record<string, string> = {
  'presales-inquiry': '器材选型 / 租金免押 / 团租',
  'logistics-exception': '同城闪送 / 物流轨迹 / 改址',
  'aftersales-refund': '退租风控 / 安心保 / 故障排查',
  'inventory-ops': '门店可用档期 / 现货查询',
  'general-qa': '通用租赁与门店咨询',
}

const ALERT_BADGE: Record<string, { label: string; dot: string; text: string }> = {
  knowledge_gap: { label: '知识未命中', dot: 'bg-[#FF7D00]', text: 'text-[#D25F00]' },
  sentiment: { label: '负向情绪', dot: 'bg-[#F53F3F]', text: 'text-[#F53F3F]' },
  injection: { label: '安全拦截', dot: 'bg-[#722ED1]', text: 'text-[#722ED1]' },
}

function RingGauge({ value, color, label, sub }: { value: number; color: string; label: string; sub: string }) {
  const r = 34
  const c = 2 * Math.PI * r
  const clamped = Math.max(0, Math.min(100, value))
  const offset = c - (clamped / 100) * c
  return (
    <div className="flex items-center gap-4">
      <div className="relative h-20 w-20 shrink-0">
        <svg className="h-20 w-20 -rotate-90" viewBox="0 0 84 84">
          <circle cx="42" cy="42" r={r} fill="none" stroke="#F0F2F5" strokeWidth="7" />
          <circle
            cx="42"
            cy="42"
            r={r}
            fill="none"
            stroke={color}
            strokeWidth="7"
            strokeLinecap="round"
            strokeDasharray={c}
            strokeDashoffset={offset}
          />
        </svg>
        <div className="tabular-nums absolute inset-0 flex items-center justify-center text-[15px] font-semibold text-[#1D2129]">
          {clamped.toFixed(0)}%
        </div>
      </div>
      <div>
        <div className="text-[13px] font-medium text-[#1D2129]">{label}</div>
        <div className="mt-0.5 text-[12px] text-[#86909C]">{sub}</div>
      </div>
    </div>
  )
}

export function DashboardView({ refreshSignal, onNavigate }: Props) {
  const [data, setData] = useState<any>(null)
  const [loading, setLoading] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      setData(await api.getAdminDashboard())
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [refreshSignal])

  const k = data?.kpis
  const skillDist: { skill: string; count: number }[] = data?.skill_distribution || []
  const maxSkill = Math.max(1, ...skillDist.map((s) => s.count))
  const sentDist: { label: string; count: number }[] = data?.sentiment_distribution || []
  const maxSent = Math.max(1, ...sentDist.map((s) => s.count))
  const alerts: any[] = data?.recent_alerts || []

  return (
    <div className="flex h-full flex-1 flex-col overflow-y-auto p-6">
      <div className="mx-auto w-full max-w-[1360px] space-y-5">
        {/* Header Row */}
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-[16px] font-semibold text-[#1D2129]">客服运营总览</h1>
            <p className="mt-0.5 text-[12px] text-[#86909C]">
              实时汇总线上接待会话、知识库命中率、工单风控审批与单次响应成本
            </p>
          </div>
          <button
            onClick={load}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[#E4E7EC] bg-white px-3 text-[12px] font-medium text-[#344054] shadow-2xs hover:bg-[#F9FAFB]"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} /> 刷新数据
          </button>
        </div>

        {/* Primary KPI Strip */}
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <div className="rounded-xl border border-[#EAECF0] bg-white p-4 shadow-[0_1px_2px_rgba(16,24,40,0.04)]">
            <div className="text-[12px] text-[#667085]">累计接待会话 / 轮次</div>
            <div className="tabular-nums mt-2 text-[24px] font-semibold leading-none text-[#101828]">
              {k ? k.total_sessions : 0}
              <span className="ml-1.5 text-[13px] font-normal text-[#667085]">会话 · {k ? k.total_turns : 0} 轮</span>
            </div>
            <div className="mt-2 text-[11px] text-[#86909C]">人工坐席接管 {k ? k.human_takeover_turns : 0} 次</div>
          </div>

          <div className="rounded-xl border border-[#EAECF0] bg-white p-4 shadow-[0_1px_2px_rgba(16,24,40,0.04)]">
            <div className="text-[12px] text-[#667085]">待人工审批 / 知识缺口</div>
            <div className="tabular-nums mt-2 flex items-baseline gap-4">
              <button
                onClick={() => onNavigate('tickets')}
                className="text-[24px] font-semibold leading-none text-[#D25F00] hover:underline"
              >
                {k ? k.pending_hitl : 0}
                <span className="ml-1 text-[12px] font-normal text-[#667085]">审批</span>
              </button>
              <button
                onClick={() => onNavigate('knowledge')}
                className="text-[24px] font-semibold leading-none text-[#3370FF] hover:underline"
              >
                {k ? k.knowledge_gaps_count : 0}
                <span className="ml-1 text-[12px] font-normal text-[#667085]">缺口</span>
              </button>
            </div>
            <div className="mt-2 text-[11px] text-[#86909C]">安全护栏累计拦截 {k ? k.blocked_injections : 0} 次</div>
          </div>

          <div className="rounded-xl border border-[#EAECF0] bg-white p-4 shadow-[0_1px_2px_rgba(16,24,40,0.04)]">
            <div className="text-[12px] text-[#667085]">知识库索引规模</div>
            <div className="tabular-nums mt-2 text-[24px] font-semibold leading-none text-[#101828]">
              {k ? k.docs_count : 0}
              <span className="ml-1 text-[13px] font-normal text-[#667085]">篇 · {k ? k.chunks_count : 0} 分段</span>
            </div>
            <div className="mt-2 text-[11px] text-[#86909C]">支持本地手册 + 飞书 Wiki 同步</div>
          </div>

          <div className="rounded-xl border border-[#EAECF0] bg-white p-4 shadow-[0_1px_2px_rgba(16,24,40,0.04)]">
            <div className="text-[12px] text-[#667085]">平均响应耗时 / 单次成本</div>
            <div className="tabular-nums mt-2 flex items-baseline gap-2.5">
              <span className="text-[24px] font-semibold leading-none text-[#101828]">
                {k ? k.avg_latency_ms : 0}
                <span className="ml-0.5 text-[12px] font-normal text-[#667085]">ms</span>
              </span>
              <span className="text-[13px] font-medium text-[#009A29]">
                ¥{k ? Number(k.avg_cost_cny).toFixed(4) : '0.0000'}
              </span>
            </div>
            <div className="mt-2 text-[11px] text-[#86909C]">人工接待基准 ¥{k ? k.human_cost_benchmark_cny : 8.5}/单</div>
          </div>
        </div>

        {/* Middle Visual Analytics Row (SVG Gauges + Skill Bars) */}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="flex flex-col justify-between rounded-xl border border-[#EAECF0] bg-white p-5 shadow-[0_1px_2px_rgba(16,24,40,0.04)] lg:col-span-5">
            <div className="mb-4 flex items-center justify-between">
              <span className="text-[14px] font-semibold text-[#1D2129]">核心服务效能</span>
              <button
                onClick={() => onNavigate('eval')}
                className="inline-flex items-center gap-0.5 text-[12px] text-[#3370FF] hover:underline"
              >
                调整策略 <ArrowRight className="h-3 w-3" />
              </button>
            </div>

            <div className="space-y-5">
              <RingGauge
                value={k ? Number(k.auto_resolve_rate) : 100}
                color="#00B42A"
                label="智能自主解决率"
                sub="无需人工干预直接闭环答复的轮次占比"
              />
              <RingGauge
                value={k ? Number(k.tool_closure_rate) : 0}
                color="#3370FF"
                label="业务工具闭环率（MCP）"
                sub="调用查单、同城闪送、查库存或建单的占比"
              />
            </div>

            {data?.policy && (
              <div className="mt-5 grid grid-cols-2 gap-3 border-t border-[#F2F4F7] pt-4 text-[12px]">
                <div className="rounded-lg bg-[#F9FAFB] px-3 py-2">
                  <div className="text-[11px] text-[#667085]">退款审批红线</div>
                  <div className="tabular-nums mt-0.5 font-semibold text-[#1D2129]">
                    &gt; ¥{Number(data.policy.hitl_refund_threshold_cny).toFixed(0)}
                  </div>
                </div>
                <div className="rounded-lg bg-[#F9FAFB] px-3 py-2">
                  <div className="text-[11px] text-[#667085]">知识拒答置信线</div>
                  <div className="tabular-nums mt-0.5 font-semibold text-[#1D2129]">
                    {(Number(data.policy.rag_confidence_threshold) * 100).toFixed(0)}%
                  </div>
                </div>
              </div>
            )}
          </div>

          <div className="rounded-xl border border-[#EAECF0] bg-white p-5 shadow-[0_1px_2px_rgba(16,24,40,0.04)] lg:col-span-7">
            <div className="mb-4 flex items-center justify-between">
              <span className="text-[14px] font-semibold text-[#1D2129]">咨询意图分布与情绪监控</span>
              <span className="text-[11px] text-[#86909C]">基于真实历史对话实时统计</span>
            </div>

            {skillDist.length === 0 ? (
              <div className="py-12 text-center text-[13px] text-[#86909C]">
                暂无接待记录，在客户前台发起咨询后将实时生成统计图表
              </div>
            ) : (
              <div className="space-y-3.5">
                {skillDist.map((item) => {
                  const pct = Math.round((item.count / maxSkill) * 100)
                  return (
                    <div key={item.skill}>
                      <div className="mb-1 flex items-center justify-between text-[12px]">
                        <span className="font-medium text-[#344054]">
                          {SKILL_NAME_CN[item.skill] || item.skill}
                          <span className="ml-2 font-mono text-[11px] font-normal text-[#98A2B3]">{item.skill}</span>
                        </span>
                        <span className="tabular-nums font-medium text-[#1D2129]">{item.count} 次</span>
                      </div>
                      <div className="h-2 w-full overflow-hidden rounded-full bg-[#F2F4F7]">
                        <div className="h-full rounded-full bg-[#3370FF] transition-all" style={{ width: `${pct}%` }} />
                      </div>
                    </div>
                  )
                })}
              </div>
            )}

            {sentDist.length > 0 && (
              <div className="mt-5 border-t border-[#F2F4F7] pt-4">
                <div className="mb-2.5 text-[12px] font-medium text-[#667085]">客户情绪分布</div>
                <div className="flex flex-wrap gap-2">
                  {sentDist.map((s) => (
                    <div
                      key={s.label}
                      className="inline-flex items-center gap-2 rounded-lg bg-[#F9FAFB] px-3 py-1.5 text-[12px] ring-1 ring-[#EAECF0]"
                    >
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          s.label.includes('不满') || s.label.includes('愤怒') ? 'bg-[#F53F3F]' : 'bg-[#00B42A]'
                        }`}
                      />
                      <span className="text-[#344054]">{s.label}</span>
                      <span className="tabular-nums font-mono font-semibold text-[#1D2129]">{s.count}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Bottom Actionable Alerts Table */}
        <div className="overflow-hidden rounded-xl border border-[#EAECF0] bg-white shadow-[0_1px_2px_rgba(16,24,40,0.04)]">
          <div className="flex items-center justify-between border-b border-[#EAECF0] px-5 py-3.5">
            <span className="text-[14px] font-semibold text-[#1D2129]">近期异常预警（知识缺口 / 负向情绪 / 安全拦截）</span>
            <button
              onClick={() => onNavigate('knowledge')}
              className="inline-flex items-center gap-0.5 text-[12px] font-medium text-[#3370FF] hover:underline"
            >
              前往知识缺口补录 <ArrowRight className="h-3 w-3" />
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-[12px]">
              <thead>
                <tr className="border-b border-[#EAECF0] bg-[#F9FAFB] text-[#667085]">
                  <th className="w-28 px-5 py-2.5 font-medium">预警类型</th>
                  <th className="w-28 px-4 py-2.5 font-medium">客户</th>
                  <th className="px-4 py-2.5 font-medium">客户提问原文</th>
                  <th className="w-28 px-4 py-2.5 text-right font-medium">知识置信度</th>
                  <th className="w-28 px-5 py-2.5 text-right font-medium">发生时间</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F2F4F7]">
                {alerts.map((a) => {
                  const badge = ALERT_BADGE[a.alert_type] || ALERT_BADGE.knowledge_gap
                  return (
                    <tr key={a.id} className="hover:bg-[#F9FAFB]">
                      <td className="px-5 py-3">
                        <span className={`inline-flex items-center gap-1.5 font-medium ${badge.text}`}>
                          <span className={`h-1.5 w-1.5 rounded-full ${badge.dot}`} />
                          {badge.label}
                        </span>
                      </td>
                      <td className="px-4 py-3 font-medium text-[#1D2129]">{a.customer_name}</td>
                      <td className="max-w-md truncate px-4 py-3 text-[#4E5969]">{a.user_message}</td>
                      <td className="tabular-nums px-4 py-3 text-right font-mono text-[#667085]">{a.rag_confidence}%</td>
                      <td className="tabular-nums px-5 py-3 text-right font-mono text-[#667085]">{a.created_at}</td>
                    </tr>
                  )
                })}
                {alerts.length === 0 && (
                  <tr>
                    <td colSpan={5} className="py-10 text-center text-[#86909C]">
                      当前无异常预警，客服回答置信度与风控状态良好
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  )
}
