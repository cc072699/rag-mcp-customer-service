import { useEffect, useState } from 'react'
import { CloudDownload, Search, Trash2, Upload } from 'lucide-react'
import { api } from '../api'
import type { KnowledgeDocItem } from '../types'

const SOURCE_LABEL: Record<string, string> = {
  local_md: '官方手册',
  uploaded: '上传文档',
  feishu_wiki: '飞书知识库',
  reflow_faq: '人工沉淀',
}

type SubTab = 'gaps' | 'docs' | 'search' | 'faq'

export function KnowledgeStudio() {
  const [subTab, setSubTab] = useState<SubTab>('gaps')
  const [gaps, setGaps] = useState<any[]>([])
  const [thresholdPct, setThresholdPct] = useState(21)
  const [editingGapKey, setEditingGapKey] = useState<string | null>(null)
  const [gapAnswer, setGapAnswer] = useState('')
  const [docs, setDocs] = useState<KnowledgeDocItem[]>([])
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null)
  const [chunks, setChunks] = useState<any[]>([])
  const [searchQuery, setSearchQuery] = useState('双面羊绒大衣可以机洗吗，身高165体重112斤选什么码？')
  const [searchResult, setSearchResult] = useState<any | null>(null)
  const [feishuInfo, setFeishuInfo] = useState<any | null>(null)
  const [faqQ, setFaqQ] = useState('')
  const [faqA, setFaqA] = useState('')
  const [notice, setNotice] = useState<string | null>(null)

  const loadAll = async () => {
    const [d, f, g] = await Promise.all([api.listDocs(), api.feishuStatus(), api.listKnowledgeGaps()])
    setDocs(d.docs)
    setFeishuInfo(f)
    setGaps(g.gaps || [])
    setThresholdPct(g.threshold_pct || 21)
    if (!selectedDocId && d.docs.length > 0) {
      handleSelectDoc(d.docs[0].doc_id)
    }
  }

  useEffect(() => {
    loadAll()
  }, [])

  const showNotice = (msg: string) => {
    setNotice(msg)
    setTimeout(() => setNotice(null), 3500)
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
    const res = await api.feishuSync()
    showNotice(res.ok ? `已从飞书知识库同步 ${res.synced} 篇文档` : res.message)
    if (res.ok) loadAll()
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
      {notice && (
        <div className="mb-3.5 shrink-0 rounded-md border border-[#bedaff] bg-[#e8f3ff] px-3.5 py-2 text-[13px] text-[#165dff]">
          {notice}
        </div>
      )}

      <div className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-lg border border-[#e5e6eb] bg-white">
        {/* Top Sub-Navigation & Actions */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e5e6eb] px-5">
          <div className="flex items-center gap-6">
            {[
              { id: 'gaps', label: `未知问题与知识缺口 (${gaps.length})` },
              { id: 'docs', label: `文档与切片 (${docs.length})` },
              { id: 'search', label: '混合检索测试' },
              { id: 'faq', label: '快捷录入 FAQ' },
            ].map((t) => {
              const active = subTab === t.id
              return (
                <button
                  key={t.id}
                  onClick={() => setSubTab(t.id as SubTab)}
                  className={`relative py-3.5 text-[13px] transition-colors ${
                    active ? 'font-medium text-[#165dff]' : 'text-[#4e5969] hover:text-[#1d2129]'
                  }`}
                >
                  {t.label}
                  {active && <span className="absolute right-0 bottom-0 left-0 h-[2px] bg-[#165dff]" />}
                </button>
              )
            })}
          </div>

          <div className="flex items-center gap-2 py-2">
            <button
              onClick={handleFeishuSync}
              className="inline-flex h-8 items-center gap-1.5 rounded-md border border-[#e5e6eb] bg-white px-3 text-[12px] text-[#4e5969] hover:border-[#c9cdd4]"
            >
              <CloudDownload className="h-3.5 w-3.5" />
              同步飞书 Wiki{feishuInfo?.configured ? '' : '（未配置）'}
            </button>
            <label className="inline-flex h-8 cursor-pointer items-center gap-1.5 rounded-md bg-[#165dff] px-3 text-[12px] font-medium text-white hover:bg-[#0e42d2]">
              <Upload className="h-3.5 w-3.5" /> 上传文档
              <input type="file" accept=".md,.txt,.pdf" onChange={handleUpload} className="hidden" />
            </label>
          </div>
        </div>

        {/* Tab 1: Knowledge Gaps & Self-Learning */}
        {subTab === 'gaps' && (
          <div className="flex-1 overflow-y-auto p-5">
            <div className="mb-3.5 flex items-center justify-between text-[12px] text-[#86909c]">
              <span>
                自动收集客户点踩反馈及知识置信度低于 <strong className="text-[#1d2129]">{thresholdPct}%</strong> 的未命中提问，补录标准答案后立即重建索引生效
              </span>
            </div>

            {gaps.length === 0 ? (
              <div className="rounded-md border border-dashed border-[#d9dce2] py-14 text-center text-[13px] text-[#86909c]">
                当前暂无待补录的未知问题或点踩反馈，知识库覆盖度良好
              </div>
            ) : (
              <div className="space-y-3">
                {gaps.map((g) => {
                  const gKey = `${g.source_type}-${g.source_id}`
                  const isEditing = editingGapKey === gKey
                  return (
                    <div key={gKey} className="rounded-md border border-[#e5e6eb] bg-white p-4">
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center gap-2 text-[12px]">
                            <span
                              className={`inline-flex items-center gap-1.5 font-medium ${
                                g.source_type === 'feedback' ? 'text-[#f53f3f]' : 'text-[#d25f00]'
                              }`}
                            >
                              <span
                                className={`h-1.5 w-1.5 rounded-full ${
                                  g.source_type === 'feedback' ? 'bg-[#f53f3f]' : 'bg-[#ff7d00]'
                                }`}
                              />
                              {g.reason}
                            </span>
                            <span className="text-[#86909c]">· {g.customer_name}</span>
                            <span className="tabular-nums font-mono text-[11px] text-[#86909c]">{g.created_at}</span>
                          </div>
                          <div className="mt-1.5 text-[14px] font-medium text-[#1d2129]">{g.question}</div>
                          <div className="mt-1 line-clamp-2 text-[12px] text-[#86909c]">
                            当时回复：{g.current_reply}
                          </div>
                        </div>

                        {!isEditing && (
                          <button
                            onClick={() => {
                              setEditingGapKey(gKey)
                              setGapAnswer('')
                            }}
                            className="shrink-0 rounded-md border border-[#165dff] bg-white px-3 py-1.5 text-[12px] font-medium text-[#165dff] hover:bg-[#f2f6ff]"
                          >
                            补录标准答案
                          </button>
                        )}
                      </div>

                      {isEditing && (
                        <div className="mt-3 space-y-2.5 border-t border-[#f0f1f5] pt-3">
                          <textarea
                            rows={3}
                            value={gapAnswer}
                            onChange={(e) => setGapAnswer(e.target.value)}
                            placeholder="输入运营审核后的标准答复口径，保存后立即写入知识库…"
                            className="w-full rounded-md border border-[#e5e6eb] bg-[#f7f8fa] p-2.5 text-[13px] text-[#1d2129] outline-none focus:border-[#165dff] focus:bg-white"
                          />
                          <div className="flex items-center gap-2">
                            <button
                              onClick={() => handleResolveGap(g)}
                              disabled={!gapAnswer.trim()}
                              className="h-8 rounded-md bg-[#165dff] px-4 text-[12px] font-medium text-white hover:bg-[#0e42d2] disabled:opacity-50"
                            >
                              保存入库并消除缺口
                            </button>
                            <button
                              onClick={() => setEditingGapKey(null)}
                              className="h-8 rounded-md border border-[#e5e6eb] px-3 text-[12px] text-[#4e5969] hover:bg-[#f7f8fa]"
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

        {/* Tab 2: Document & Chunks Explorer */}
        {subTab === 'docs' && (
          <div className="flex min-h-0 flex-1 overflow-hidden">
            <aside className="w-[340px] shrink-0 divide-y divide-[#f0f1f5] overflow-y-auto border-r border-[#e5e6eb]">
              {docs.map((d) => {
                const selected = selectedDocId === d.doc_id
                return (
                  <div
                    key={d.doc_id}
                    onClick={() => handleSelectDoc(d.doc_id)}
                    className={`relative flex cursor-pointer items-center justify-between px-4 py-3 transition-colors ${
                      selected ? 'bg-[#f2f6ff]' : 'hover:bg-[#f7f8fa]'
                    }`}
                  >
                    {selected && <span className="absolute top-0 bottom-0 left-0 w-[3px] bg-[#165dff]" />}
                    <div className="min-w-0 pr-2">
                      <div className="truncate text-[13px] font-medium text-[#1d2129]">{d.title}</div>
                      <div className="mt-1 flex items-center gap-2 text-[11px] text-[#86909c]">
                        <span>{SOURCE_LABEL[d.source_type] || d.source_type}</span>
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
                        className="rounded p-1 text-[#86909c] hover:bg-[#ffece8] hover:text-[#f53f3f]"
                        title="删除文档"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </div>
                )
              })}
            </aside>

            <div className="flex-1 overflow-y-auto bg-[#fafbfc] p-5">
              {!selectedDoc ? (
                <div className="flex h-full items-center justify-center text-[13px] text-[#86909c]">
                  请选择左侧文档查看切片结构
                </div>
              ) : (
                <div className="mx-auto max-w-3xl">
                  <div className="mb-3">
                    <div className="text-[14px] font-medium text-[#1d2129]">{selectedDoc.title}</div>
                    <div className="mt-0.5 text-[12px] text-[#86909c]">
                      标题与表格感知父子切片 · 共 {chunks.length} 段
                    </div>
                  </div>
                  <div className="space-y-2.5">
                    {chunks.map((c, idx) => (
                      <div key={c.chunk_id} className="rounded-md border border-[#e5e6eb] bg-white p-3.5">
                        <div className="mb-1.5 flex items-center justify-between text-[12px]">
                          <span className="font-medium text-[#1d2129]">
                            #{idx + 1} · {c.section_path}
                          </span>
                          <span className="tabular-nums font-mono text-[11px] text-[#86909c]">
                            ~{c.token_estimate} tokens
                          </span>
                        </div>
                        <pre className="whitespace-pre-wrap font-sans text-[12px] leading-relaxed text-[#4e5969]">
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

        {/* Tab 3: Hybrid Search Debugger */}
        {subTab === 'search' && (
          <div className="flex-1 overflow-y-auto p-5">
            <div className="mx-auto max-w-3xl">
              <form onSubmit={handleSearch} className="flex gap-2">
                <div className="relative flex-1">
                  <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#86909c]" />
                  <input
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="输入客户真实提问，检验 BM25 + 向量 RRF 召回效果…"
                    className="h-9 w-full rounded-md border border-[#e5e6eb] bg-[#f7f8fa] pl-9 pr-3 text-[13px] text-[#1d2129] outline-none focus:border-[#165dff] focus:bg-white"
                  />
                </div>
                <button
                  type="submit"
                  className="h-9 rounded-md bg-[#165dff] px-4 text-[13px] font-medium text-white hover:bg-[#0e42d2]"
                >
                  执行检索
                </button>
              </form>

              {searchResult && (
                <div className="mt-4 space-y-3">
                  <div className="flex items-center justify-between rounded-md border border-[#e5e6eb] bg-[#f7f8fa] px-3.5 py-2.5 text-[12px]">
                    <span className="flex items-center gap-2 font-medium text-[#1d2129]">
                      <span
                        className={`h-2 w-2 rounded-full ${
                          searchResult.confident ? 'bg-[#00b42a]' : 'bg-[#ff7d00]'
                        }`}
                      />
                      {searchResult.confident ? '达到答复阈值' : '低于置信度阈值（触发拒答）'}
                      <span className="tabular-nums font-mono text-[#165dff]">
                        {(searchResult.max_confidence * 100).toFixed(1)}%
                      </span>
                    </span>
                    <span className="tabular-nums font-mono text-[#86909c]">{searchResult.latency_ms} ms</span>
                  </div>

                  {searchResult.hits.map((h: any, idx: number) => (
                    <div key={h.chunk_id} className="rounded-md border border-[#e5e6eb] bg-white p-3.5">
                      <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2 text-[12px]">
                        <span className="font-medium text-[#1d2129]">
                          Top {idx + 1} · {h.section_path}
                        </span>
                        <span className="tabular-nums font-mono text-[11px] text-[#86909c]">
                          BM25 {h.bm25_score.toFixed(2)} · Vec {h.vector_score.toFixed(3)} · 置信{' '}
                          {(h.confidence * 100).toFixed(1)}%
                        </span>
                      </div>
                      <p className="whitespace-pre-wrap text-[12px] leading-relaxed text-[#4e5969]">{h.content}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* Tab 4: Quick FAQ Entry */}
        {subTab === 'faq' && (
          <div className="flex-1 overflow-y-auto p-6">
            <form onSubmit={handleReflowFaq} className="mx-auto max-w-xl space-y-4">
              <div>
                <label className="mb-1.5 block text-[13px] font-medium text-[#1d2129]">客户常见提问</label>
                <input
                  value={faqQ}
                  onChange={(e) => setFaqQ(e.target.value)}
                  placeholder="例如：黑金会员生日月有什么专属礼遇？"
                  className="h-9 w-full rounded-md border border-[#e5e6eb] bg-[#f7f8fa] px-3 text-[13px] text-[#1d2129] outline-none focus:border-[#165dff] focus:bg-white"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-[13px] font-medium text-[#1d2129]">标准答复与业务口径</label>
                <textarea
                  rows={5}
                  value={faqA}
                  onChange={(e) => setFaqA(e.target.value)}
                  placeholder="输入规范的回复内容，保存后将立即写入知识库并建立混合检索索引…"
                  className="w-full rounded-md border border-[#e5e6eb] bg-[#f7f8fa] p-3 text-[13px] text-[#1d2129] outline-none focus:border-[#165dff] focus:bg-white"
                />
              </div>
              <button
                type="submit"
                className="h-9 rounded-md bg-[#165dff] px-5 text-[13px] font-medium text-white hover:bg-[#0e42d2]"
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
