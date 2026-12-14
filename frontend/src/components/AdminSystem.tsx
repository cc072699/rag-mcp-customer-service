import { useEffect, useState } from 'react'
import { Activity, DatabaseBackup, LogOut, X } from 'lucide-react'
import { api, auth } from '../api'

const CHECK_LABEL: Record<string, string> = {
  database: '业务数据库',
  knowledge_base: '知识库索引',
  llm: '大模型通道',
  amap: '高德地图 MCP',
  feishu: '飞书多维表格 / 机器人',
  storage: '磁盘与数据文件',
  backup: '数据库备份',
}

function describe(key: string, c: any): string {
  switch (key) {
    case 'database':
      return c.ok ? `连接正常 ${c.latency_ms}ms` : `异常：${c.error}`
    case 'knowledge_base':
      return `${c.chunks} 个检索切片`
    case 'llm':
      return c.mode === 'live' ? '真实大模型在线' : '本地确定性模式（未配置 Key）'
    case 'amap':
      return c.ok ? '已配置' : '未配置（使用内置门店坐标）'
    case 'feishu':
      return `多维表格${c.bitable ? '已绑定' : '未绑定'} · 机器人直推${c.bot_dm ? '就绪' : '未就绪'}`
    case 'storage':
      return `数据文件 ${c.db_size_mb}MB · 磁盘剩余 ${c.disk_free_gb}GB`
    case 'backup':
      return c.latest ? `最近备份 ${c.latest}（共 ${c.count} 份）` : '暂无备份'
    default:
      return ''
  }
}

export function SystemStatusModal({ onClose, onLogout }: { onClose: () => void; onLogout: () => void }) {
  const [health, setHealth] = useState<any>(null)
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState('')

  const load = () => api.deepHealth().then(setHealth).catch(() => setHealth(null))
  useEffect(() => {
    load()
  }, [])

  const backup = async () => {
    setBusy(true)
    setMsg('')
    try {
      const res = await api.runBackup()
      setMsg(res.ok ? `备份完成：${res.file}（${res.size_mb}MB）` : res.message)
      await load()
    } finally {
      setBusy(false)
    }
  }

  const fmtUptime = (s: number) => `${Math.floor(s / 3600)} 小时 ${Math.floor((s % 3600) / 60)} 分钟`

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/35 p-4" onClick={onClose}>
      <div
        className="w-full max-w-lg rounded-xl border border-[#E5E6EB] bg-white p-5 shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-[15px] font-semibold text-[#1D2129]">
            <Activity className="h-4 w-4 text-[#3370FF]" /> 系统运行状态
            {health && (
              <span
                className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                  health.status === 'ok' ? 'bg-[#E8FFEA] text-[#009A29]' : 'bg-[#FFF3E8] text-[#D25F00]'
                }`}
              >
                {health.status === 'ok' ? '运行正常' : '部分降级'}
              </span>
            )}
          </div>
          <button onClick={onClose} className="rounded p-1 text-[#86909C] hover:bg-[#F2F3F5]">
            <X className="h-4 w-4" />
          </button>
        </div>

        {health ? (
          <>
            <div className="mt-1 text-[12px] text-[#86909C]">
              已连续运行 {fmtUptime(health.uptime_seconds)} · 运营后台登录保护{health.auth_enabled ? '已开启' : '未开启'}
            </div>
            <div className="mt-3 divide-y divide-[#F0F1F5] rounded-lg border border-[#E5E6EB]">
              {Object.entries(health.checks).map(([k, c]: [string, any]) => (
                <div key={k} className="flex items-center justify-between gap-3 px-3.5 py-2.5 text-[13px]">
                  <div className="flex items-center gap-2 text-[#1D2129]">
                    <span className={`h-2 w-2 rounded-full ${c.ok ? 'bg-[#00B42A]' : 'bg-[#FF7D00]'}`} />
                    {CHECK_LABEL[k] || k}
                  </div>
                  <div className="text-right text-[12px] text-[#4E5969]">{describe(k, c)}</div>
                </div>
              ))}
            </div>
          </>
        ) : (
          <div className="py-10 text-center text-[13px] text-[#86909C]">正在检测各依赖服务…</div>
        )}

        {msg && <div className="mt-3 rounded-md bg-[#E8FFEA] px-3 py-2 text-[12px] text-[#009A29]">{msg}</div>}

        <div className="mt-4 flex items-center justify-between">
          <button
            onClick={backup}
            disabled={busy}
            className="inline-flex h-8 items-center gap-1.5 rounded-md border border-[#E5E6EB] bg-white px-3 text-[12px] text-[#1D2129] hover:border-[#3370FF] hover:text-[#3370FF] disabled:opacity-50"
          >
            <DatabaseBackup className="h-3.5 w-3.5" />
            {busy ? '备份中…' : '立即备份数据库'}
          </button>
          {health?.auth_enabled && (
            <button
              onClick={() => {
                auth.clear()
                onLogout()
              }}
              className="inline-flex h-8 items-center gap-1.5 rounded-md px-3 text-[12px] text-[#F53F3F] hover:bg-[#FFECE8]"
            >
              <LogOut className="h-3.5 w-3.5" /> 退出登录
            </button>
          )}
        </div>
      </div>
    </div>
  )
}

export function AdminLogin({ onSuccess }: { onSuccess: () => void }) {
  const [pwd, setPwd] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setErr('')
    try {
      const res = await api.login(pwd)
      auth.setToken(res.token)
      onSuccess()
    } catch (ex: any) {
      setErr(ex?.message || '登录失败')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex h-dvh w-screen items-center justify-center bg-[#F4F6FA] px-4">
      <form onSubmit={submit} className="w-full max-w-[360px] rounded-2xl border border-[#E5E6EB] bg-white p-6 shadow-sm sm:p-8">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#1D2129] text-[15px] font-bold text-white">
            深
          </div>
          <div>
            <div className="text-[16px] font-semibold text-[#1D2129]">深域智服 · Agentic 服务中枢</div>
            <div className="text-[12px] text-[#86909C]">运营后台 · 仅限授权人员</div>
          </div>
        </div>
        <input
          type="password"
          autoFocus
          value={pwd}
          onChange={(e) => setPwd(e.target.value)}
          placeholder="请输入运营后台访问密码"
          className="mt-6 h-10 w-full rounded-lg border border-[#E5E6EB] px-3 text-[14px] outline-none focus:border-[#3370FF]"
        />
        {err && <div className="mt-2 text-[12px] text-[#F53F3F]">{err}</div>}
        <button
          type="submit"
          disabled={busy || !pwd}
          className="mt-4 h-10 w-full rounded-lg bg-[#3370FF] text-[14px] font-medium text-white hover:bg-[#245BDB] disabled:opacity-50"
        >
          {busy ? '验证中…' : '登 录'}
        </button>
      </form>
    </div>
  )
}
