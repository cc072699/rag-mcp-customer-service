export interface CitationItem {
  index: number
  citation: string
  doc_title: string
  section_path: string
  confidence: number
  snippet: string
}

export interface ToolCallLog {
  tool: string
  server?: string
  ok: boolean
  latency_ms: number
  arguments: Record<string, unknown>
  result: Record<string, unknown>
}

export interface UICard {
  type:
    | 'order_card'
    | 'shipment_card'
    | 'inventory_card'
    | 'hitl_approval_card'
    | 'ticket_card'
    | 'handoff_card'
    | 'amap_delivery_card'
    | 'location_request_card'
    | 'refund_confirm_card'
    | 'booking_guide_card'
  data: Record<string, any>
}

export interface TracePayload {
  model_used: string
  tier: string
  fallback_triggered?: boolean
  cache_hit?: boolean
  active_skill?: {
    name: string
    title: string
    risk_level: string
    tools: string[]
  } | null
  saved_prompt_tokens?: number
  check_steps?: string[]
  tool_calls: ToolCallLog[]
  rag_confident: boolean
  rag_max_confidence: number
  prompt_tokens?: number
  completion_tokens?: number
  cost_cny: number
  latency_ms: number
  guardrail_event?: string
}

export interface TakeoverState {
  active: boolean
  started_by: string
  operator_name: string
  remaining_seconds: number
  timeout_seconds: number
  auto_expired?: boolean
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant' | 'system'
  content: string
  is_human?: boolean
  is_system?: boolean
  sentiment?: string
  sentiment_label?: string
  citations?: CitationItem[]
  ui_cards?: UICard[]
  trace?: TracePayload
  blocked_injection?: boolean
  refused_low_confidence?: boolean
  feedback?: 'helpful' | 'unhelpful' | null
  streaming?: boolean
}

export interface TicketItem {
  ticket_id: string
  order_id: string
  ticket_type: string
  priority: string
  status: string
  risk_level: string
  requires_hitl: boolean
  amount_usd: number
  reason: string
  resolution_note: string
  reflowed_to_kb: boolean
  created_at: string
}

export interface KnowledgeDocItem {
  doc_id: string
  title: string
  source_type: string
  source_ref: string
  chunk_count: number
  updated_at: string
}
