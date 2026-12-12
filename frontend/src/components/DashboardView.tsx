import { useEffect, useState } from 'react'
import { ArrowRight, RefreshCw } from 'lucide-react'
import { api } from '../api'

interface Props {
  refreshSignal: number
  onNavigate: (tab: 'sessions' | 'tickets' | 'knowledge' | 'eval' | 'data') => void
}

const SKILL_NAME_CN: Record<string, string> = {
  'presales-inquiry': '售前选码 / 面料 / 团购',
  'logistics-exception': '同城闪送 / 物流轨迹',
  'aftersales-refund': '退换货 / 退款风控',
  'inventory-ops': '门店现货 / 调拨查询',
  'general-qa': '通用品牌与门店咨询',
}

const ALERT_BADGE: Record<string, { label: string; dot: string; text: string }> = {
  knowledge_gap: { label: '知识未命中', dot: 'bg-[#ff7d00]', text: 'text-[#d25f00]' },
  sentiment: { label: '负向情绪', dot: 'bg-[#f53f3f]', text: 'text-[#f53f3f]' },
  injection: { label: '安全拦截', dot: 'bg-[#722ed1]', text: 'text-[#722ed1]' },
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
    <div className="flex h-full flex-1 flex-col overflow-y-auto p-5">
      {/* Header Row */}
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h1 className="text-[15px] font-semibold text-[#1d2129]">客服运营概览</h1>
          <p className="mt-0.5 text-[12px] text-[#86909c]">
            以下所有指标均实时聚合自线上对话日志、人工工单、知识库检索与客户评价表
          </p>
        </div>
        <button
          onClick={load}
          className="inline-flex h-8 items-center gap-1.5 rounded-md border border-[#e5e6eb] bg-white px-3 text-[12px] text-[#4e5969] hover:border-[#c9cdd4]"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} /> 刷新数据
        </button>
      </div>

      {/* Primary KPI Strip */}
      <div className="mb-4 grid grid-cols-2 gap-3.5 lg:grid-cols-4">
        <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
          <div className="text-[12px] text-[#86909c]">累计接待会话 / 轮次</div>
          <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#1d2129]">
            {k ? k.total_sessions : 0}
            <span className="ml-1.5 text-[13px] font-normal text-[#86909c]">会话 · {k ? k.total_turns : 0} 轮</span>
          </div>
          <div className="mt-1.5 text-[11px] text-[#86909c]">
            人工坐席接管 {k ? k.human_takeover_turns : 0} 次
          </div>
        </div>

        <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
          <div className="text-[12px] text-[#86909c]">智能自主解决率</div>
          <div className="tabular-nums mt-1.5 text-[22px] font-semibold leading-none text-[#009a29]">
            {k ? `${k.auto_resolve_rate}%` : '--'}
          </div>
          <div className="mt-1.5 text-[11px] text-[#86909c]">
            业务工具闭环率 {k ? `${k.tool_closure_rate}%` : '--'}
          </div>
        </div>

        <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
          <div className="text-[12px] text-[#86909c]">待处理事项（审批 / 知识缺口）</div>
          <div className="tabular-nums mt-1.5 flex items-baseline gap-3">
            <button
              onClick={() => onNavigate('tickets')}
              className="text-[22px] font-semibold leading-none text-[#d25f00] hover:underline"
            >
              {k ? k.pending_hitl : 0}
              <span className="ml-1 text-[12px] font-normal text-[#86909c]">待审批</span>
            </button>
            <button
              onClick={() => onNavigate('knowledge')}
              className="text-[22px] font-semibold leading-none text-[#165dff] hover:underline"
            >
              {k ? k.knowledge_gaps_count : 0}
              <span className="ml-1 text-[12px] font-normal text-[#86909c]">待补知识</span>
            </button>
          </div>
          <div className="mt-1.5 text-[11px] text-[#86909c]">安全护栏累计拦截 {k ? k.blocked_injections : 0} 次</div>
        </div>

        <div className="rounded-lg border border-[#e5e6eb] bg-white px-4 py-3.5">
          <div className="text-[12px] text-[#86909c]">平均响应耗时 / 单次成本</div>
          <div className="tabular-nums mt-1.5 flex items-baseline gap-2">
            <span className="text-[22px] font-semibold leading-none text-[#1d2129]">
              {k ? k.avg_latency_ms : 0}
              <span className="ml-0.5 text-[12px] font-normal text-[#86909c]">ms</span>
            </span>
            <span className="text-[12px] font-medium text-[#009a29]">
              ¥{k ? Number(k.avg_cost_cny).toFixed(4) : '0.0000'}
            </span>
          </div>
          <div className="mt-1.5 text-[11px] text-[#86909c]">
            对比人工均值 ¥{k ? k.human_cost_benchmark_cny : 8.5}/单
          </div>
        </div>
      </div>

      {/* Middle Analytics Grid */}
      <div className="mb-4 grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* Intent / Skill Distribution */}
        <div className="rounded-lg border border-[#e5e6eb] bg-white p-4 lg:col-span-7">
          <div className="mb-3 flex items-center justify-between">
            <span className="text-[13px] font-medium text-[#1d2129]">咨询场景分布（按命中技能统计）</span>
            <span className="text-[11px] text-[#86909c]">实时统计全部线上轮次</span>
          </div>
          {skillDist.length === 0 ? (
            <div className="py-10 text-center text-[12px] text-[#86909c]">
              暂无接待数据，在客户前台发起咨询后将自动汇总
            </div>
          ) : (
            <div className="space-y-3">
              {skillDist.map((item) => {
                const pct = Math.round((item.count / maxSkill) * 100)
                return (
                  <div key={item.skill}>
                    <div className="mb-1 flex items-center justify-between text-[12px]">
                      <span className="text-[#1d2129]">
                        {SKILL_NAME_CN[item.skill] || item.skill}
                        <span className="ml-2 font-mono text-[11px] text-[#86909c]">{item.skill}</span>
                      </span>
                      <span className="tabular-nums font-medium text-[#4e5969]">{item.count} 次</span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-[#f2f3f5]">
                      <div className="h-full rounded-full bg-[#165dff]" style={{ width: `${pct}%` }} />
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </div>

        {/* Sentiment & Service Health */}
        <div className="rounded-lg border border-[#e5e6eb] bg-white p-4 lg:col-span-5">
          <div className="mb-3 flex items-center justify-between">
            <span className="text-[13px] font-medium text-[#1d2129]">客户情绪与策略阈值</span>
            <button
              onClick={() => onNavigate('eval')}
              className="inline-flex items-center gap-0.5 text-[12px] text-[#165dff] hover:underline"
            >
              调整策略 <ArrowRight className="h-3 w-3" />
            </button>
          </div>

          <div className="space-y-2.5">
            {sentDist.length === 0 ? (
              <div className="py-6 text-center text-[12px] text-[#86909c]">暂无情绪分布记录</div>
            ) : (
              sentDist.map((s) => (
                <div key={s.label} className="flex items-center justify-between text-[12px]">
                  <span className="text-[#4e5969]">{s.label}</span>
                  <div className="flex items-center gap-2.5">
                    <div className="h-1.5 w-28 overflow-hidden rounded-full bg-[#f2f3f5]">
                      <div
                        className={`h-full rounded-full ${
                          s.label.includes('不满') || s.label.includes('愤怒') ? 'bg-[#f53f3f]' : 'bg-[#00b42a]'
                        }`}
                        style={{ width: `${Math.round((s.count / maxSent) * 100)}%` }}
                      />
                    </div>
                    <span className="tabular-nums w-8 text-right font-mono text-[#1d2129]">{s.count}</span>
                  </div>
                </div>
              ))
            )}
          </div>

          {data?.policy && (
            <div className="mt-4 grid grid-cols-2 gap-2.5 border-t border-[#f0f1f5] pt-3.5 text-[12px]">
              <div className="rounded bg-[#f7f8fa] px-3 py-2">
                <div className="text-[11px] text-[#86909c]">退款人工审批线</div>
                <div className="tabular-nums mt-0.5 font-medium text-[#1d2129]">
                  &gt; ¥{Number(data.policy.hitl_refund_threshold_cny).toFixed(0)}
                </div>
              </div>
              <div className="rounded bg-[#f7f8fa] px-3 py-2">
                <div className="text-[11px] text-[#86909c]">知识拒答置信线</div>
                <div className="tabular-nums mt-0.5 font-medium text-[#1d2129]">
                  {(Number(data.policy.rag_confidence_threshold) * 100).toFixed(0)}%
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Bottom Actionable Alerts Table */}
      <div className="overflow-hidden rounded-lg border border-[#e5e6eb] bg-white">
        <div className="flex items-center justify-between border-b border-[#e5e6eb] px-4 py-3">
          <span className="text-[13px] font-medium text-[#1d2129]">近期异常预警（未命中 / 负向情绪 / 安全拦截）</span>
          <button
            onClick={() => onNavigate('knowledge')}
            className="inline-flex items-center gap-0.5 text-[12px] text-[#165dff] hover:underline"
          >
            前往知识缺口补录 <ArrowRight className="h-3 w-3" />
          </button>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-[12px]">
            <thead>
              <tr className="border-b border-[#e5e6eb] bg-[#f7f8fa] text-[#4e5969]">
                <th className="w-28 px-4 py-2 font-medium">预警类型</th>
                <th className="w-28 px-4 py-2 font-medium">客户</th>
                <th className="px-4 py-2 font-medium">客户提问原文</th>
                <th className="w-24 px-4 py-2 text-right font-medium">知识置信度</th>
                <th className="w-28 px-4 py-2 text-right font-medium">发生时间</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#f0f1f5]">
              {alerts.map((a) => {
                const badge = ALERT_BADGE[a.alert_type] || ALERT_BADGE.knowledge_gap
                return (
                  <tr key={a.id} className="hover:bg-[#f7f8fa]/70">
                    <td className="px-4 py-2.5">
                      <span className={`inline-flex items-center gap-1.5 font-medium ${badge.text}`}>
                        <span className={`h-1.5 w-1.5 rounded-full ${badge.dot}`} />
                        {badge.label}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 text-[#1d2129]">{a.customer_name}</td>
                    <td className="max-w-md truncate px-4 py-2.5 text-[#4e5969]">{a.user_message}</td>
                    <td className="tabular-nums px-4 py-2.5 text-right font-mono text-[#86909c]">{a.rag_confidence}%</td>
                    <td className="tabular-nums px-4 py-2.5 text-right font-mono text-[#86909c]">{a.created_at}</td>
                  </tr>
                )
              })}
              {alerts.length === 0 && (
                <tr>
                  <td colSpan={5} className="py-8 text-center text-[#86909c]">
                    当前无异常预警，客服回答置信度与风控状态良好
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
