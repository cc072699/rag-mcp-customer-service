import type { ChatMessage, KnowledgeDocItem, TakeoverState, TicketItem } from './types'

const TOKEN_KEY = 'sy_admin_token'
const MY_SESSIONS_KEY = 'sy_my_sessions'

export const auth = {
  getToken: () => localStorage.getItem(TOKEN_KEY) || '',
  setToken: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

/** Session ids owned by this browser (customer side never lists other visitors' conversations). */
export const mySessions = {
  list: (): string[] => {
    try {
      return JSON.parse(localStorage.getItem(MY_SESSIONS_KEY) || '[]')
    } catch {
      return []
    }
  },
  add: (id: string) => {
    const cur = mySessions.list()
    if (!cur.includes(id)) localStorage.setItem(MY_SESSIONS_KEY, JSON.stringify([id, ...cur].slice(0, 50)))
  },
  remove: (id: string) =>
    localStorage.setItem(MY_SESSIONS_KEY, JSON.stringify(mySessions.list().filter((x) => x !== id))),
}

function friendlyError(txt: string, status: number): string {
  try {
    const j = JSON.parse(txt)
    if (typeof j?.detail === 'string') return j.detail
  } catch {
    // not json
  }
  return txt || `HTTP ${status}`
}

async function req<T>(url: string, init?: RequestInit): Promise<T> {
  const token = auth.getToken()
  const headers = new Headers(init?.headers || {})
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const res = await fetch(url, { ...init, headers })
  if (!res.ok) {
    const txt = await res.text()
    if (res.status === 401 && url.startsWith('/api/') && !url.startsWith('/api/auth')) {
      auth.clear()
      window.dispatchEvent(new Event('sy-auth-required'))
    }
    throw new Error(friendlyError(txt, res.status))
  }
  return res.json() as Promise<T>
}

export const api = {
  health: () => req<Record<string, any>>('/api/health'),

  chatSync: (message: string, sessionId: string, history: { role: string; content: string }[]) =>
    req<any>('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, session_id: sessionId, history }),
    }),

  async chatStream(
    message: string,
    sessionId: string,
    history: { role: string; content: string }[],
    handlers: {
      onMeta?: (data: any) => void
      onSkill?: (data: any) => void
      onToolCall?: (data: any) => void
      onCard?: (data: any) => void
      onToken?: (delta: string) => void
      onDone?: (payload: any) => void
    },
    customerName = '在线客户'
  ) {
    const res = await fetch('/api/chat/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, session_id: sessionId, customer_name: customerName, history }),
    })
    if (!res.ok || !res.body) {
      throw new Error(`Stream error: HTTP ${res.status}`)
    }
    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    let currentEvent = 'message'

    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split(/\r?\n/)
      buffer = lines.pop() ?? ''

      for (const line of lines) {
        if (line.startsWith('event:')) {
          currentEvent = line.slice(6).trim()
        } else if (line.startsWith('data:')) {
          const raw = line.slice(5).trim()
          if (!raw) continue
          try {
            const parsed = JSON.parse(raw)
            if (currentEvent === 'meta') handlers.onMeta?.(parsed)
            else if (currentEvent === 'skill') handlers.onSkill?.(parsed)
            else if (currentEvent === 'tool_call') handlers.onToolCall?.(parsed)
            else if (currentEvent === 'ui_card') handlers.onCard?.(parsed)
            else if (currentEvent === 'token') handlers.onToken?.(parsed.delta || '')
            else if (currentEvent === 'done') handlers.onDone?.(parsed)
          } catch {
            // ignore malformed sse frame
          }
        }
      }
    }
  },

  listTickets: () => req<{ tickets: TicketItem[] }>('/api/tickets'),
  decideTicket: (ticketId: string, decision: 'approve' | 'reject' | 'resolve', resolutionNote = '') =>
    req<any>(`/api/tickets/${ticketId}/decision`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ decision, resolution_note: resolutionNote }),
    }),
  reflowTicket: (ticketId: string, question = '', answer = '') =>
    req<any>(`/api/tickets/${ticketId}/reflow`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, answer }),
    }),

  listDocs: () => req<{ docs: KnowledgeDocItem[] }>('/api/knowledge/docs'),
  getDocChunks: (docId: string) => req<{ doc_id: string; chunks: any[] }>(`/api/knowledge/docs/${docId}/chunks`),
  uploadDoc: async (file: File, title = '') => {
    const fd = new FormData()
    fd.append('file', file)
    if (title) fd.append('title', title)
    return req<any>('/api/knowledge/upload', { method: 'POST', body: fd })
  },
  deleteDoc: (docId: string) => req<any>(`/api/knowledge/docs/${docId}`, { method: 'DELETE' }),
  reflowFaq: (question: string, answer: string) =>
    req<any>('/api/knowledge/reflow', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, answer, source_ref: 'kb_studio_reflow' }),
    }),
  searchDebug: (query: string, topK = 5) =>
    req<any>('/api/knowledge/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query, top_k: topK }),
    }),
  feishuStatus: () => req<any>('/api/knowledge/feishu/status'),
  feishuSync: () => req<any>('/api/knowledge/feishu/sync', { method: 'POST' }),

  listMcpServers: () => req<any>('/api/mcp/servers'),
  testMcpTool: (toolName: string, args: Record<string, unknown>) =>
    req<any>('/api/mcp/test', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ tool_name: toolName, arguments: args }),
    }),

  submitFeedback: (msg: ChatMessage, userQuery: string, sessionId: string, rating: 'helpful' | 'unhelpful') =>
    req<any>('/api/feedback', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        session_id: sessionId,
        user_query: userQuery,
        assistant_reply: msg.content,
        rating,
      }),
    }),

  analyticsOverview: () => req<any>('/api/analytics/overview'),
  getEvalReport: () => req<any>('/api/eval/report'),
  runEval: () => req<any>('/api/eval/run', { method: 'POST' }),
  listChatSessions: () =>
    req<{ sessions: any[] }>(`/api/chat/sessions?ids=${encodeURIComponent(mySessions.list().join(','))}`),
  authStatus: () => req<{ auth_enabled: boolean }>('/api/auth/status'),
  login: (password: string) =>
    req<{ ok: boolean; token: string; auth_enabled: boolean }>('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ password }),
    }),
  deepHealth: () => req<any>('/api/health/deep'),
  runBackup: () => req<any>('/api/admin/backup', { method: 'POST' }),
  listCatalog: () => req<{ products: any[] }>('/api/catalog'),
  getChatHistory: (sessionId: string) =>
    req<{ session_id: string; messages: any[]; takeover?: TakeoverState }>(
      `/api/chat/history/${encodeURIComponent(sessionId)}`
    ),
  deleteChatHistory: (sessionId: string) =>
    req<any>(`/api/chat/history/${encodeURIComponent(sessionId)}`, { method: 'DELETE' }),
  listConversationLogs: (limit = 30) => req<{ logs: any[] }>(`/api/logs/conversations?limit=${limit}`),
  getIntegrations: () => req<any>('/api/settings/integrations'),
  saveAmapKey: (amapApiKey: string) =>
    req<any>('/api/settings/amap', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ amap_api_key: amapApiKey }),
    }),
  listAdminCustomers: () => req<{ customers: any[] }>('/api/admin/customers'),
  listAdminOrders: () => req<{ orders: any[] }>('/api/admin/orders'),
  createAdminOrder: (payload: {
    customer_name: string
    customer_phone: string
    sku: string
    days: number
    warehouse: string
    shipping_address: string
    include_insurance: boolean
  }) =>
    req<any>('/api/admin/orders', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  updateAdminOrderStatus: (orderId: string, status: string) =>
    req<any>(`/api/admin/orders/${encodeURIComponent(orderId)}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status }),
    }),
  listAdminProducts: () => req<{ products: any[] }>('/api/admin/products'),
  updateAdminInventory: (invId: number, availableQty: number) =>
    req<any>(`/api/admin/inventory/${invId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ available_qty: availableQty }),
    }),
  getAdminDashboard: () => req<any>('/api/admin/dashboard'),
  listAdminSessions: (limit = 40) => req<{ sessions: any[] }>(`/api/admin/sessions?limit=${limit}`),
  sendHumanReply: (sessionId: string, reply: string, operatorName = '人工客服坐席') =>
    req<any>(`/api/admin/sessions/${encodeURIComponent(sessionId)}/reply`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ reply, operator_name: operatorName }),
    }),
  listKnowledgeGaps: () => req<{ gaps: any[]; threshold_pct: number }>('/api/admin/knowledge-gaps'),
  resolveKnowledgeGap: (sourceType: 'log' | 'feedback', sourceId: number, question: string, answer: string) =>
    req<any>('/api/admin/knowledge-gaps/resolve', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ source_type: sourceType, source_id: sourceId, question, answer }),
    }),
  getAdminPolicy: () => req<{ policy: any }>('/api/admin/policy'),
  updateAdminPolicy: (payload: Record<string, any>) =>
    req<{ ok: boolean; policy: any }>('/api/admin/policy', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  getKnowledgeStats: () => req<any>('/api/knowledge/stats'),
  reindexKnowledge: (maxChunkChars = 420) =>
    req<any>('/api/knowledge/reindex', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ max_chunk_chars: maxChunkChars }),
    }),
  saveEmbeddingConfig: (payload: { embedding_api_key: string; embedding_base_url: string; embedding_model: string }) =>
    req<any>('/api/settings/embedding', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  bitableStatus: () => req<any>('/api/integrations/bitable/status'),
  bitableSync: () => req<any>('/api/integrations/bitable/sync', { method: 'POST' }),
  listRemoteMcp: () => req<{ servers: any[] }>('/api/mcp/remote/servers'),
  registerRemoteMcp: (payload: { name: string; url: string; description?: string; api_token?: string }) =>
    req<any>('/api/mcp/remote/servers', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  deleteRemoteMcp: (name: string) =>
    req<any>(`/api/mcp/remote/servers/${encodeURIComponent(name)}`, { method: 'DELETE' }),
  callRemoteMcp: (serverName: string, toolName: string, args: Record<string, any>) =>
    req<any>('/api/mcp/remote/call', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ server_name: serverName, tool_name: toolName, arguments: args }),
    }),

  startHumanTakeover: (
    sessionId: string,
    actor: 'customer' | 'agent' = 'customer',
    operatorName = '客服主管',
    customerName = '在线顾客',
    reason = ''
  ) =>
    req<any>(`/api/chat/takeover/${encodeURIComponent(sessionId)}/start`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        actor,
        operator_name: operatorName,
        customer_name: customerName,
        reason,
      }),
    }),

  stopHumanTakeover: (
    sessionId: string,
    actor: 'customer' | 'agent' = 'customer',
    customerName = '在线顾客'
  ) =>
    req<any>(`/api/chat/takeover/${encodeURIComponent(sessionId)}/stop`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ actor, customer_name: customerName }),
    }),

  saveFeishuWebhook: (webhookUrl: string, sendTest = true) =>
    req<any>('/api/integrations/feishu-webhook', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ webhook_url: webhookUrl, send_test: sendTest }),
    }),

  confirmRefund: (payload: {
    session_id: string
    order_id: string
    reason: string
    note?: string
    customer_name?: string
  }) =>
    req<any>('/api/chat/refund/confirm', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
}
