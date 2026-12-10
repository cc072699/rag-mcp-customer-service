import { useEffect, useState } from 'react'
import { CloudDownload, FileText, Plus, Search, Trash2, Upload } from 'lucide-react'
import { api } from '../api'
import type { KnowledgeDocItem } from '../types'

const SOURCE_LABEL: Record<string, string> = {
  local_md: '品牌官方手册',
  uploaded: '上传文档',
  feishu_wiki: '飞书知识库',
  reflow_faq: '人工沉淀问答',
}

export function KnowledgeStudio() {
  const [docs, setDocs] = useState<KnowledgeDocItem[]>([])
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null)
  const [chunks, setChunks] = useState<any[]>([])
  const [searchQuery, setSearchQuery] = useState('双面羊绒大衣可以机洗吗，身高165体重112斤选什么码？')
  const [searchResult, setSearchResult] = useState<any | null>(null)
  const [feishuInfo, setFeishuInfo] = useState<any | null>(null)
  const [faqQ, setFaqQ] = useState('')
  const [faqA, setFaqA] = useState('')
  const [notice, setNotice] = useState<string | null>(null)

  const loadDocs = async () => {
    const [d, f] = await Promise.all([api.listDocs(), api.feishuStatus()])
    setDocs(d.docs)
    setFeishuInfo(f)
  }

  useEffect(() => {
    loadDocs()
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
    showNotice(`文档「${res.title}」已入库，共切分 ${res.chunk_count} 个分段`)
    e.target.value = ''
    loadDocs()
  }

  const handleSearch = async (e?: React.FormEvent) => {
    e?.preventDefault()
    if (!searchQuery.trim()) return
    const res = await api.searchDebug(searchQuery, 5)
    setSearchResult(res)
  }

  const handleReflowFaq = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!faqQ.trim() || !faqA.trim()) return
    await api.reflowFaq(faqQ, faqA)
    setFaqQ('')
    setFaqA('')
    showNotice('新 FAQ 已写入知识中心并完成索引更新')
    loadDocs()
  }

  const handleFeishuSync = async () => {
    const res = await api.feishuSync()
    showNotice(res.ok ? `已从飞书知识库同步 ${res.synced} 篇文档` : res.message)
    if (res.ok) loadDocs()
  }

  const handleDelete = async (docId: string) => {
    await api.deleteDoc(docId)
    if (selectedDocId === docId) {
      setSelectedDocId(null)
      setChunks([])
    }
    loadDocs()
  }

  return (
    <div className="flex h-full flex-1 flex-col overflow-y-auto bg-[#f5f7fa] p-6">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-gray-900">企业知识中心</h1>
          <p className="mt-0.5 text-xs text-gray-500">
            维护售后政策、产品手册与常见 FAQ，支持本地文档上传、飞书 Wiki 同步与混合检索命中测试
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleFeishuSync}
            className="inline-flex items-center gap-1.5 rounded-md border border-gray-200 bg-white px-3 py-1.5 text-xs font-medium text-gray-700 hover:bg-gray-50"
          >
            <CloudDownload className="h-3.5 w-3.5 text-gray-500" />
            同步飞书 Wiki {feishuInfo?.configured ? '' : '(未配置)'}
          </button>
          <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-md bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700">
            <Upload className="h-3.5 w-3.5" /> 上传文档
            <input type="file" accept=".md,.txt,.pdf" onChange={handleUpload} className="hidden" />
          </label>
        </div>
      </div>

      {notice && (
        <div className="mb-4 rounded-lg border border-blue-200 bg-blue-50 px-4 py-2 text-xs text-blue-800">
          {notice}
        </div>
      )}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="space-y-5 lg:col-span-5">
          <div className="rounded-lg border border-gray-200 bg-white p-4">
            <div className="mb-3 flex items-center justify-between">
              <span className="text-xs font-semibold text-gray-900">知识文档列表 ({docs.length})</span>
              <span className="text-[11px] text-gray-400">点击查看分段</span>
            </div>
            <div className="divide-y divide-gray-100">
              {docs.map((d) => (
                <div
                  key={d.doc_id}
                  onClick={() => handleSelectDoc(d.doc_id)}
                  className={`flex cursor-pointer items-center justify-between py-2.5 px-2 transition first:pt-1 ${
                    selectedDocId === d.doc_id ? 'rounded-md bg-blue-50/70' : 'hover:bg-gray-50'
                  }`}
                >
                  <div className="min-w-0 pr-2">
                    <div className="truncate text-xs font-medium text-gray-900">{d.title}</div>
                    <div className="mt-0.5 flex items-center gap-2 text-[11px] text-gray-400">
                      <span>{SOURCE_LABEL[d.source_type] || d.source_type}</span>
                      <span>·</span>
                      <span>{d.chunk_count} 分段</span>
                      <span>·</span>
                      <span>{d.updated_at}</span>
                    </div>
                  </div>
                  {d.source_type !== 'local_md' && (
                    <button
                      onClick={(e) => {
                        e.stopPropagation()
                        handleDelete(d.doc_id)
                      }}
                      className="rounded p-1 text-gray-400 hover:bg-red-50 hover:text-red-600"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>

          <form onSubmit={handleReflowFaq} className="rounded-lg border border-gray-200 bg-white p-4">
            <div className="mb-3 flex items-center gap-1.5 text-xs font-semibold text-gray-900">
              <Plus className="h-3.5 w-3.5 text-blue-600" /> 新增问答条目（知识回流）
            </div>
            <div className="space-y-2.5">
              <input
                value={faqQ}
                onChange={(e) => setFaqQ(e.target.value)}
                placeholder="客户常见提问…"
                className="w-full rounded-md border border-gray-200 bg-gray-50 px-3 py-2 text-xs outline-none focus:border-blue-500 focus:bg-white"
              />
              <textarea
                rows={3}
                value={faqA}
                onChange={(e) => setFaqA(e.target.value)}
                placeholder="标准答复与处理规则…"
                className="w-full rounded-md border border-gray-200 bg-gray-50 px-3 py-2 text-xs outline-none focus:border-blue-500 focus:bg-white"
              />
              <button
                type="submit"
                className="w-full rounded-md bg-blue-600 py-2 text-xs font-medium text-white hover:bg-blue-700"
              >
                保存并立即生效
              </button>
            </div>
          </form>
        </div>

        <div className="space-y-5 lg:col-span-7">
          <div className="rounded-lg border border-gray-200 bg-white p-4">
            <div className="mb-3 flex items-center gap-1.5 text-xs font-semibold text-gray-900">
              <Search className="h-3.5 w-3.5 text-blue-600" /> 检索命中测试（BM25 + 向量混合检索）
            </div>
            <form onSubmit={handleSearch} className="flex gap-2">
              <input
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="输入客户问题测试知识库召回…"
                className="flex-1 rounded-md border border-gray-200 bg-gray-50 px-3 py-2 text-xs outline-none focus:border-blue-500 focus:bg-white"
              />
              <button
                type="submit"
                className="rounded-md bg-blue-600 px-4 py-2 text-xs font-medium text-white hover:bg-blue-700"
              >
                检索
              </button>
            </form>

            {searchResult && (
              <div className="mt-4 space-y-3">
                <div className="flex items-center justify-between rounded-md bg-gray-50 px-3 py-2 text-xs">
                  <span className={searchResult.confident ? 'font-medium text-emerald-700' : 'font-medium text-amber-700'}>
                    {searchResult.confident ? '命中可答复' : '低于置信度阈值（将触发拒答转人工）'} · 置信度{' '}
                    {(searchResult.max_confidence * 100).toFixed(1)}%
                  </span>
                  <span className="font-mono text-[11px] text-gray-400">{searchResult.latency_ms}ms</span>
                </div>

                {searchResult.hits.map((h: any, idx: number) => (
                  <div key={h.chunk_id} className="rounded-md border border-gray-200 p-3 text-xs">
                    <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
                      <span className="font-medium text-gray-900">
                        #{idx + 1} {h.section_path}
                      </span>
                      <span className="font-mono text-[10px] text-gray-500">
                        BM25 {h.bm25_score.toFixed(2)} · Vec {h.vector_score.toFixed(3)} · 置信{' '}
                        {(h.confidence * 100).toFixed(1)}%
                      </span>
                    </div>
                    <p className="whitespace-pre-wrap text-[11px] leading-relaxed text-gray-600">{h.content}</p>
                  </div>
                ))}
              </div>
            )}
          </div>

          {selectedDocId && (
            <div className="rounded-lg border border-gray-200 bg-white p-4">
              <div className="mb-3 flex items-center gap-1.5 text-xs font-semibold text-gray-900">
                <FileText className="h-3.5 w-3.5 text-blue-600" /> 文档分段预览 ({chunks.length})
              </div>
              <div className="max-h-96 space-y-2.5 overflow-y-auto pr-1">
                {chunks.map((c, idx) => (
                  <div key={c.chunk_id} className="rounded-md border border-gray-100 bg-gray-50 p-3 text-xs">
                    <div className="mb-1 flex items-center justify-between text-[11px]">
                      <span className="font-medium text-gray-800">
                        #{idx + 1} · {c.section_path}
                      </span>
                      <span className="font-mono text-gray-400">~{c.token_estimate} tok</span>
                    </div>
                    <pre className="whitespace-pre-wrap font-sans text-[11px] text-gray-600">{c.content}</pre>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
