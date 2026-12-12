import { useEffect, useState } from 'react'
import { CloudDownload, RefreshCw, Search, Trash2, Upload } from 'lucide-react'
import { api } from '../api'
import type { KnowledgeDocItem } from '../types'

const SOURCE_LABEL: Record<string, string> = {
  local_md: '官方手册',
  uploaded: '上传文档',
  feishu_wiki: '飞书 Wiki',
  reflow_faq: '人工沉淀',
}

type SubTab = 'gaps' | 'docs' | 'search' | 'vector' | 'faq'

export function KnowledgeStudio() {
  const [subTab, setSubTab] = useState<SubTab>('docs')
  const [gaps, setGaps] = useState<any[]>([])
  const [thresholdPct, setThresholdPct] = useState(21)
  const [editingGapKey, setEditingGapKey] = useState<string | null>(null)
  const [gapAnswer, setGapAnswer] = useState('')
  const [docs, setDocs] = useState<KnowledgeDocItem[]>([])
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null)
  const [chunks, setChunks] = useState<any[]>([])
  const [stats, setStats] = useState<any>(null)
  const [searchQuery, setSearchQuery] = useState('双面羊绒大衣可以机洗吗，身高165体重112斤选什么码？')
  const [searchResult, setSearchResult] = useState<any | null>(null)
  const [feishuInfo, setFeishuInfo] = useState<any | null>(null)
  const [syncingFeishu, setSyncingFeishu] = useState(false)
  const [reindexing, setReindexing] = useState(false)
  const [chunkChars, setChunkChars] = useState(420)
  const [embKey, setEmbKey] = useState('')
  const [embUrl, setEmbUrl] = useState('https://api.siliconflow.cn/v1')
  const [embModel, setEmbModel] = useState('BAAI/bge-m3')
  const [savingEmb, setSavingEmb] = useState(false)
  const [faqQ, setFaqQ] = useState('')
  const [faqA, setFaqA] = useState('')
  const [notice, setNotice] = useState<string | null>(null)

  const loadAll = async () => {
    const [d, f, g, st] = await Promise.all([
      api.listDocs(),
      api.feishuStatus(),
      api.listKnowledgeGaps(),
      api.getKnowledgeStats(),
    ])
    setDocs(d.docs)
    setFeishuInfo(f)
    setGaps(g.gaps || [])
    setThresholdPct(g.threshold_pct || 21)
    setStats(st)
    if (st?.embedding?.base_url) setEmbUrl(st.embedding.base_url)
    if (!selectedDocId && d.docs.length > 0) {
      handleSelectDoc(d.docs[0].doc_id)
    }
  }

  useEffect(() => {
    loadAll()
  }, [])

  const showNotice = (msg: string) => {
    setNotice(msg)
    setTimeout(() => setNotice(null), 4000)
  }

  const handleSelectDoc = async (docId: string) => {
    setSelectedDocId(docId)
    const res = await api.getDocChunks(docId)
    setChunks(res.chunks)
  }

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    const res = await api.uploadDoc(file)
    showNotice(`文档「${res.title}」已入库，共生成 ${res.chunk_count} 个检索分段`)
    e.target.value = ''
    loadAll()
  }

  const handleSearch = async (e?: React.FormEvent) => {
    e?.preventDefault()
    if (!searchQuery.trim()) return
    setSearchResult(await api.searchDebug(searchQuery, 5))
  }

  const handleReflowFaq = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!faqQ.trim() || !faqA.trim()) return
    await api.reflowFaq(faqQ, faqA)
    setFaqQ('')
    setFaqA('')
    showNotice('新 FAQ 条目已保存并完成实时索引')
    loadAll()
  }

  const handleResolveGap = async (gap: any) => {
    if (!gapAnswer.trim()) return
    await api.resolveKnowledgeGap(gap.source_type, gap.source_id, gap.question, gapAnswer.trim())
    setEditingGapKey(null)
    setGapAnswer('')
    showNotice(`已将「${gap.question.slice(0, 20)}…」补录至知识库并实时生效`)
    loadAll()
  }

  const handleFeishuSync = async () => {
    setSyncingFeishu(true)
    try {
      const res = await api.feishuSync()
      showNotice(res.ok ? res.message || `已从飞书知识库同步 ${res.synced} 篇文档` : res.message)
      if (res.ok) loadAll()
    } finally {
      setSyncingFeishu(false)
    }
  }

  const handleReindex = async () => {
    setReindexing(true)
    try {
      const res = await api.reindexKnowledge(chunkChars)
      showNotice(`全量重建完成：${res.docs_reindexed} 篇文档切分为 ${res.total_chunks} 段（向量引擎：${res.provider}）`)
      await loadAll()
      if (selectedDocId) handleSelectDoc(selectedDocId)
    } finally {
      setReindexing(false)
    }
  }

  const handleSaveEmbedding = async (e: React.FormEvent) => {
    e.preventDefault()
    setSavingEmb(true)
    try {
      const res = await api.saveEmbeddingConfig({
        embedding_api_key: embKey,
        embedding_base_url: embUrl,
        embedding_model: embModel,
      })
      setEmbKey('')
      showNotice(`向量引擎已切换为 ${res.active_provider}，并重算 ${res.reindex.total_chunks} 个分段向量`)
      loadAll()
    } finally {
      setSavingEmb(false)
    }
  }

  const handleDelete = async (docId: string) => {
    await api.deleteDoc(docId)
    if (selectedDocId === docId) {
      setSelectedDocId(null)
      setChunks([])
    }
    loadAll()
  }

  const selectedDoc = docs.find((d) => d.doc_id === selectedDocId) || null

  return (
    <div className="flex h-full flex-1 flex-col overflow-hidden p-5">
      {/* Live Vector & Feishu Wiki Status Strip */}
      <div className="mb-4 grid shrink-0 grid-cols-1 gap-3.5 md:grid-cols-3">
        <div className="rounded-xl border border-[#EAECF0] bg-white px-4 py-3 shadow-[0_1px_2px_rgba(16,24,40,0.03)]">
          <div className="text-[11px] text-[#667085]">当前向量引擎</div>
          <div className="mt-1 flex items-center gap-1.5 text-[13px] font-semibold text-[#1D2129]">
            <span className="h-2 w-2 rounded-full bg-[#00B42A]" />
            <span className="truncate font-mono">{stats?.embedding?.provider || 'local:domain-synonym-512'}</span>
          </div>
          <div className="mt-0.5 text-[11px] text-[#86909C]">BM25 + 向量 RRF 混合检索</div>
        </div>

        <div className="rounded-xl border border-[#EAECF0] bg-white px-4 py-3 shadow-[0_1px_2px_rgba(16,24,40,0.03)]">
          <div className="text-[11px] text-[#667085]">飞书 Wiki 知识空间</div>
          <div className="mt-1 flex items-center gap-1.5 text-[13px] font-semibold text-[#1D2129]">
            <span
              className={`h-2 w-2 rounded-full ${feishuInfo?.configured ? 'bg-[#00B42A]' : 'bg-[#FF7D00]'}`}
            />
            <span>{feishuInfo?.configured ? `已绑定 (${feishuInfo.mode})` : '未绑定空间'}</span>
          </div>
          <div className="tabular-nums mt-0.5 font-mono text-[11px] text-[#86909C]">
            {feishuInfo?.space_id ? `Space: ${feishuInfo.space_id} · 已同步 ${stats?.feishu_docs_count || 0} 篇` : '支持 CLI / OpenAPI'}
          </div>
        </div>

        <div className="rounded-xl border border-[#EAECF0] bg-white px-4 py-3 shadow-[0_1px_2px_rgba(16,24,40,0.03)]">
          <div className="text-[11px] text-[#667085]">知识切片索引规模</div>
          <div className="tabular-nums mt-1 text-[15px] font-semibold text-[#1D2129]">
            {stats?.docs_count ?? docs.length} 篇文档 · {stats?.chunks_count ?? 0} 个分段
          </div>
          <div className="mt-0.5 text-[11px] text-[#86909C]">标题路径 + 表格完整保留父子切片</div>
        </div>
      </div>

      {notice && (
        <div className="mb-3.5 shrink-0 rounded-lg border border-[#BEDAFF] bg-[#EEF4FF] px-3.5 py-2 text-[13px] text-[#3370FF]">
          {notice}
        </div>
      )}

      <div className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-xl border border-[#EAECF0] bg-white shadow-[0_1px_2px_rgba(16,24,40,0.04)]">
        {/* Top Sub-Navigation & Actions */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#EAECF0] px-5">
          <div className="flex items-center gap-6 overflow-x-auto">
            {[
              { id: 'docs', label: `文档与切片 (${docs.length})` },
              { id: 'gaps', label: `未知问题缺口 (${gaps.length})` },
              { id: 'search', label: '混合检索测试' },
              { id: 'vector', label: '向量模型与切片配置' },
              { id: 'faq', label: '快捷录入 FAQ' },
            ].map((t) => {
              const active = subTab === t.id
              return (
                <button
                  key={t.id}
                  onClick={() => setSubTab(t.id as SubTab)}
                  className={`relative shrink-0 py-3.5 text-[13px] transition-colors ${
                    active ? 'font-medium text-[#3370FF]' : 'text-[#4E5969] hover:text-[#1D2129]'
                  }`}
                >
                  {t.label}
                  {active && <span className="absolute right-0 bottom-0 left-0 h-[2px] bg-[#3370FF]" />}
                </button>
              )
            })}
          </div>

          <div className="flex items-center gap-2 py-2">
            <button
              disabled={syncingFeishu}
              onClick={handleFeishuSync}
              className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[#E4E7EC] bg-white px-3 text-[12px] font-medium text-[#344054] hover:border-[#3370FF] hover:text-[#3370FF] disabled:opacity-50"
            >
              <CloudDownload className={`h-3.5 w-3.5 ${syncingFeishu ? 'animate-pulse' : ''}`} />
              {syncingFeishu ? '正在同步飞书…' : '同步飞书 Wiki'}
            </button>
            <label className="inline-flex h-8 cursor-pointer items-center gap-1.5 rounded-lg bg-[#3370FF] px-3 text-[12px] font-medium text-white hover:bg-[#245BDB]">
              <Upload className="h-3.5 w-3.5" /> 上传文档
              <input type="file" accept=".md,.txt,.pdf" onChange={handleUpload} className="hidden" />
            </label>
          </div>
        </div>

        {/* Tab 1: Document & Chunks Explorer */}
        {subTab === 'docs' && (
          <div className="flex min-h-0 flex-1 overflow-hidden">
            <aside className="w-[340px] shrink-0 divide-y divide-[#F2F4F7] overflow-y-auto border-r border-[#EAECF0]">
              {docs.map((d) => {
                const selected = selectedDocId === d.doc_id
                return (
                  <div
                    key={d.doc_id}
                    onClick={() => handleSelectDoc(d.doc_id)}
                    className={`relative flex cursor-pointer items-center justify-between px-4 py-3 transition-colors ${
                      selected ? 'bg-[#F5F8FF]' : 'hover:bg-[#F9FAFB]'
                    }`}
                  >
                    {selected && <span className="absolute top-0 bottom-0 left-0 w-[3px] bg-[#3370FF]" />}
                    <div className="min-w-0 pr-2">
                      <div className="truncate text-[13px] font-medium text-[#1D2129]">{d.title}</div>
                      <div className="mt-1 flex items-center gap-2 text-[11px] text-[#86909C]">
                        <span
                          className={d.source_type === 'feishu_wiki' ? 'font-medium text-[#3370FF]' : ''}
                        >
                          {SOURCE_LABEL[d.source_type] || d.source_type}
                        </span>
                        <span>·</span>
                        <span className="tabular-nums">{d.chunk_count} 分段</span>
                        <span>·</span>
                        <span className="tabular-nums">{d.updated_at}</span>
                      </div>
                    </div>
                    {d.source_type !== 'local_md' && (
                      <button
                        onClick={(e) => {
                          e.stopPropagation()
                          handleDelete(d.doc_id)
                        }}
                        className="rounded p-1 text-[#86909C] hover:bg-[#FFECE8] hover:text-[#F53F3F]"
                        title="删除文档"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </div>
                )
              })}
            </aside>

            <div className="flex-1 overflow-y-auto bg-[#F9FAFB] p-5">
              {!selectedDoc ? (
                <div className="flex h-full items-center justify-center text-[13px] text-[#86909C]">
                  请选择左侧文档查看切片结构
                </div>
              ) : (
                <div className="mx-auto max-w-3xl">
                  <div className="mb-3">
                    <div className="text-[14px] font-semibold text-[#1D2129]">{selectedDoc.title}</div>
                    <div className="mt-0.5 text-[12px] text-[#86909C]">
                      标题与表格感知父子切片 · 共 {chunks.length} 段
                    </div>
                  </div>
                  <div className="space-y-2.5">
                    {chunks.map((c, idx) => (
                      <div key={c.chunk_id} className="rounded-lg border border-[#EAECF0] bg-white p-4">
                        <div className="mb-1.5 flex items-center justify-between text-[12px]">
                          <span className="font-medium text-[#1D2129]">
                            #{idx + 1} · {c.section_path}
                          </span>
                          <span className="tabular-nums font-mono text-[11px] text-[#86909C]">
                            ~{c.token_estimate} tokens
                          </span>
                        </div>
                        <pre className="whitespace-pre-wrap font-sans text-[12px] leading-relaxed text-[#4E5969]">
                          {c.content}
                        </pre>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Tab 2: Knowledge Gaps */}
        {subTab === 'gaps' && (
          <div className="flex-1 overflow-y-auto p-5">
            <div className="mb-3.5 text-[12px] text-[#667085]">
              自动聚合客户点踩反馈及知识置信度低于 <strong className="text-[#1D2129]">{thresholdPct}%</strong> 的未命中提问，补录标准答案后即时生效
            </div>
            {gaps.length === 0 ? (
              <div className="rounded-lg border border-dashed border-[#D0D5DD] py-14 text-center text-[13px] text-[#86909C]">
                当前暂无待补录的未知问题或点踩反馈，知识库覆盖度良好
              </div>
            ) : (
              <div className="space-y-3">
                {gaps.map((g) => {
                  const gKey = `${g.source_type}-${g.source_id}`
                  const isEditing = editingGapKey === gKey
                  return (
                    <div key={gKey} className="rounded-lg border border-[#EAECF0] bg-white p-4">
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center gap-2 text-[12px]">
                            <span
                              className={`inline-flex items-center gap-1.5 font-medium ${
                                g.source_type === 'feedback' ? 'text-[#F53F3F]' : 'text-[#D25F00]'
                              }`}
                            >
                              <span
                                className={`h-1.5 w-1.5 rounded-full ${
                                  g.source_type === 'feedback' ? 'bg-[#F53F3F]' : 'bg-[#FF7D00]'
                                }`}
                              />
                              {g.reason}
                            </span>
                            <span className="text-[#86909C]">· {g.customer_name}</span>
                            <span className="tabular-nums font-mono text-[11px] text-[#86909C]">{g.created_at}</span>
                          </div>
                          <div className="mt-1.5 text-[14px] font-medium text-[#1D2129]">{g.question}</div>
                          <div className="mt-1 line-clamp-2 text-[12px] text-[#86909C]">当时回复：{g.current_reply}</div>
                        </div>

                        {!isEditing && (
                          <button
                            onClick={() => {
                              setEditingGapKey(gKey)
                              setGapAnswer('')
                            }}
                            className="shrink-0 rounded-lg border border-[#3370FF] bg-white px-3 py-1.5 text-[12px] font-medium text-[#3370FF] hover:bg-[#F5F8FF]"
                          >
                            补录标准答案
                          </button>
                        )}
                      </div>

                      {isEditing && (
                        <div className="mt-3 space-y-2.5 border-t border-[#F2F4F7] pt-3">
                          <textarea
                            rows={3}
                            value={gapAnswer}
                            onChange={(e) => setGapAnswer(e.target.value)}
                            placeholder="输入运营审核后的标准答复口径，保存后立即写入知识库…"
                            className="w-full rounded-lg border border-[#D0D5DD] bg-[#F9FAFB] p-2.5 text-[13px] text-[#1D2129] outline-none focus:border-[#3370FF] focus:bg-white"
                          />
                          <div className="flex items-center gap-2">
                            <button
                              onClick={() => handleResolveGap(g)}
                              disabled={!gapAnswer.trim()}
                              className="h-8 rounded-lg bg-[#3370FF] px-4 text-[12px] font-medium text-white hover:bg-[#245BDB] disabled:opacity-50"
                            >
                              保存入库并消除缺口
                            </button>
                            <button
                              onClick={() => setEditingGapKey(null)}
                              className="h-8 rounded-lg border border-[#E4E7EC] px-3 text-[12px] text-[#4E5969] hover:bg-[#F9FAFB]"
                            >
                              取消
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        )}

        {/* Tab 3: Hybrid Search Debugger */}
        {subTab === 'search' && (
          <div className="flex-1 overflow-y-auto p-5">
            <div className="mx-auto max-w-3xl">
              <form onSubmit={handleSearch} className="flex gap-2">
                <div className="relative flex-1">
                  <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#86909C]" />
                  <input
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="输入客户真实提问，检验 BM25 + 向量 RRF 召回效果…"
                    className="h-9 w-full rounded-lg border border-[#E4E7EC] bg-[#F9FAFB] pl-9 pr-3 text-[13px] text-[#1D2129] outline-none focus:border-[#3370FF] focus:bg-white"
                  />
                </div>
                <button
                  type="submit"
                  className="h-9 rounded-lg bg-[#3370FF] px-4 text-[13px] font-medium text-white hover:bg-[#245BDB]"
                >
                  执行检索
                </button>
              </form>

              {searchResult && (
                <div className="mt-4 space-y-3">
                  <div className="flex items-center justify-between rounded-lg border border-[#EAECF0] bg-[#F9FAFB] px-3.5 py-2.5 text-[12px]">
                    <span className="flex items-center gap-2 font-medium text-[#1D2129]">
                      <span
                        className={`h-2 w-2 rounded-full ${
                          searchResult.confident ? 'bg-[#00B42A]' : 'bg-[#FF7D00]'
                        }`}
                      />
                      {searchResult.confident ? '达到答复阈值' : '低于置信度阈值（触发拒答）'}
                      <span className="tabular-nums font-mono text-[#3370FF]">
                        {(searchResult.max_confidence * 100).toFixed(1)}%
                      </span>
                    </span>
                    <span className="tabular-nums font-mono text-[#86909C]">{searchResult.latency_ms} ms</span>
                  </div>

                  {searchResult.hits.map((h: any, idx: number) => (
                    <div key={h.chunk_id} className="rounded-lg border border-[#EAECF0] bg-white p-3.5">
                      <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2 text-[12px]">
                        <span className="font-medium text-[#1D2129]">
                          Top {idx + 1} · {h.section_path}
                        </span>
                        <span className="tabular-nums font-mono text-[11px] text-[#86909C]">
                          BM25 {h.bm25_score.toFixed(2)} · Vec {h.vector_score.toFixed(3)} · 置信{' '}
                          {(h.confidence * 100).toFixed(1)}%
                        </span>
                      </div>
                      <p className="whitespace-pre-wrap text-[12px] leading-relaxed text-[#4E5969]">{h.content}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* Tab 4: Vector Model & Chunking Settings */}
        {subTab === 'vector' && (
          <div className="flex-1 overflow-y-auto p-6">
            <div className="mx-auto max-w-2xl space-y-6">
              <div className="rounded-lg border border-[#EAECF0] p-4">
                <div className="text-[14px] font-semibold text-[#1D2129]">切片参数与全量索引重建</div>
                <p className="mt-1 text-[12px] text-[#667085]">
                  采用 Markdown 标题层级 + 表格完整保留父子切片。调整单段最大字数后，可一键重新切片并重算全库向量。
                </p>
                <div className="mt-4 flex flex-wrap items-center gap-3">
                  {[
                    { val: 280, label: '精细切片 (280字)' },
                    { val: 420, label: '均衡推荐 (420字)' },
                    { val: 680, label: '长上下文 (680字)' },
                  ].map((opt) => (
                    <button
                      key={opt.val}
                      onClick={() => setChunkChars(opt.val)}
                      className={`rounded-lg px-3 py-1.5 text-[12px] font-medium transition ${
                        chunkChars === opt.val
                          ? 'bg-[#EEF4FF] text-[#3370FF] ring-1 ring-[#3370FF]'
                          : 'border border-[#E4E7EC] bg-white text-[#4E5969] hover:bg-[#F9FAFB]'
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                  <button
                    disabled={reindexing}
                    onClick={handleReindex}
                    className="ml-auto inline-flex h-8 items-center gap-1.5 rounded-lg bg-[#1D2129] px-3.5 text-[12px] font-medium text-white hover:bg-[#344054] disabled:opacity-50"
                  >
                    <RefreshCw className={`h-3.5 w-3.5 ${reindexing ? 'animate-spin' : ''}`} />
                    {reindexing ? '重建中…' : '立即重新切片与建索引'}
                  </button>
                </div>
              </div>

              <form onSubmit={handleSaveEmbedding} className="space-y-4 rounded-lg border border-[#EAECF0] p-4">
                <div>
                  <div className="text-[14px] font-semibold text-[#1D2129]">外部向量模型热配置（OpenAI 兼容协议）</div>
                  <p className="mt-1 text-[12px] text-[#667085]">
                    默认已内置 512 维服饰同义词语义向量（零额外费用、2C2G 友好）。如需更高精度语义召回，可填入硅基流动（免费 BAAI/bge-m3）或智谱 Embedding Key，保存后自动重算全部向量。
                  </p>
                </div>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-[12px] font-medium text-[#344054]">接口地址 (Base URL)</label>
                    <input
                      value={embUrl}
                      onChange={(e) => setEmbUrl(e.target.value)}
                      className="h-9 w-full rounded-lg border border-[#E4E7EC] bg-[#F9FAFB] px-3 font-mono text-[12px] outline-none focus:border-[#3370FF] focus:bg-white"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-[12px] font-medium text-[#344054]">向量模型名称</label>
                    <input
                      value={embModel}
                      onChange={(e) => setEmbModel(e.target.value)}
                      className="h-9 w-full rounded-lg border border-[#E4E7EC] bg-[#F9FAFB] px-3 font-mono text-[12px] outline-none focus:border-[#3370FF] focus:bg-white"
                    />
                  </div>
                </div>
                <div>
                  <label className="mb-1 block text-[12px] font-medium text-[#344054]">
                    Embedding API Key（留空保存将切回本地 512 维语义向量）
                  </label>
                  <input
                    type="password"
                    value={embKey}
                    onChange={(e) => setEmbKey(e.target.value)}
                    placeholder="sk-..."
                    className="h-9 w-full rounded-lg border border-[#E4E7EC] bg-[#F9FAFB] px-3 font-mono text-[12px] outline-none focus:border-[#3370FF] focus:bg-white"
                  />
                </div>
                <button
                  type="submit"
                  disabled={savingEmb}
                  className="h-9 rounded-lg bg-[#3370FF] px-4 text-[12px] font-medium text-white hover:bg-[#245BDB] disabled:opacity-50"
                >
                  {savingEmb ? '测试并重建向量中…' : '保存并全量重算向量'}
                </button>
              </form>
            </div>
          </div>
        )}

        {/* Tab 5: Quick FAQ Entry */}
        {subTab === 'faq' && (
          <div className="flex-1 overflow-y-auto p-6">
            <form onSubmit={handleReflowFaq} className="mx-auto max-w-xl space-y-4">
              <div>
                <label className="mb-1.5 block text-[13px] font-medium text-[#1D2129]">客户常见提问</label>
                <input
                  value={faqQ}
                  onChange={(e) => setFaqQ(e.target.value)}
                  placeholder="例如：黑金会员生日月有什么专属礼遇？"
                  className="h-9 w-full rounded-lg border border-[#E4E7EC] bg-[#F9FAFB] px-3 text-[13px] text-[#1D2129] outline-none focus:border-[#3370FF] focus:bg-white"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-[13px] font-medium text-[#1D2129]">标准答复与业务口径</label>
                <textarea
                  rows={5}
                  value={faqA}
                  onChange={(e) => setFaqA(e.target.value)}
                  placeholder="输入规范的回复内容，保存后将立即写入知识库并建立混合检索索引…"
                  className="w-full rounded-lg border border-[#E4E7EC] bg-[#F9FAFB] p-3 text-[13px] text-[#1D2129] outline-none focus:border-[#3370FF] focus:bg-white"
                />
              </div>
              <button
                type="submit"
                className="h-9 rounded-lg bg-[#3370FF] px-5 text-[13px] font-medium text-white hover:bg-[#245BDB]"
              >
                保存并立即生效
              </button>
            </form>
          </div>
        )}
      </div>
    </div>
  )
}
