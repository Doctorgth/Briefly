export interface ParticipantItem {
  name: string
  role: string | null
}

export interface TaskItem {
  title: string
  assignee: string | null
  deadline: string | null
}

export interface MeetingAnalysis {
  summary: string
  participants: ParticipantItem[]
  tasks: TaskItem[]
  agreements: string[]
}

export interface ActiveJobSnapshot {
  id: string
  started_at: string
  text: string
  input_tokens: number
}

export interface LimitsSnapshot {
  max_tokens_per_request: number
  max_requests_per_hour: number
  max_requests_per_day: number
  used_this_hour: number
  used_today: number
  remaining_this_hour: number
  remaining_today: number
  reset_hour_seconds: number
  reset_day_seconds: number
  tokenizer_encoding: string
  is_daily_global?: boolean
  using_custom_key?: boolean
  active_job?: ActiveJobSnapshot | null
}

export type LLMProviderType = 'gemini' | 'openai'

export interface UserSettingsResponse {
  provider: LLMProviderType
  has_custom_api_key: boolean
  api_key_masked: string | null
  model: string | null
  base_url: string | null
  proxy_target: string | null
  using_custom_key: boolean
  demo_provider: string
  demo_model: string
}

export interface UserSettingsUpdatePayload {
  provider: LLMProviderType
  api_key?: string | null
  model?: string | null
  base_url?: string | null
  proxy_target?: string | null
}

export interface HistoryItem {
  id: string
  created_at: string
  text: string
  status: 'success' | 'error'
  error_code: string | null
  error_message: string | null
  analysis: MeetingAnalysis | null
  input_tokens: number | null
  provider: string | null
  model: string | null
}

export interface HistoryListResponse {
  items: HistoryItem[]
}

export interface DeleteHistoryResponse {
  deleted: boolean
  remaining_count: number
}

export interface TokenCountResponse {
  tokens: number
  max_tokens_per_request: number
  exceeded: boolean
  encoding: string
  method: 'tiktoken' | 'fallback'
}

export interface SummarizeResponse {
  analysis: MeetingAnalysis
  input_tokens: number
  provider: string
  model: string
  limits: LimitsSnapshot
}

export interface ApiErrorDetail {
  code: string
  message: string
  limits?: LimitsSnapshot | null
  retry_after_seconds?: number | null
  input_tokens?: number | null
}

export interface ApiErrorEnvelope {
  error: ApiErrorDetail
}
