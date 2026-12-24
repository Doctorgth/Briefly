import { requestJson } from '@/api/httpClient'
import type {
  DeleteHistoryResponse,
  HistoryListResponse,
  LimitsSnapshot,
  SummarizeResponse,
  TokenCountResponse,
  UserSettingsResponse,
  UserSettingsUpdatePayload,
} from '@/types/meeting'

export function fetchLimits(): Promise<LimitsSnapshot> {
  return requestJson<LimitsSnapshot>('/api/limits', {
    method: 'GET',
  })
}

export function fetchTokenCount(text: string): Promise<TokenCountResponse> {
  return requestJson<TokenCountResponse>('/api/tokens', {
    method: 'POST',
    body: JSON.stringify({ text }),
  })
}

export function summarizeTranscript(text: string): Promise<SummarizeResponse> {
  // На сервер отправляем строго одно поле text — все лимиты и промпты контролируются бэкендом
  return requestJson<SummarizeResponse>('/api/summarize', {
    method: 'POST',
    body: JSON.stringify({ text }),
  })
}

export function fetchHistory(): Promise<HistoryListResponse> {
  return requestJson<HistoryListResponse>('/api/history', {
    method: 'GET',
  })
}

export function deleteHistoryItem(itemId: string): Promise<DeleteHistoryResponse> {
  return requestJson<DeleteHistoryResponse>(`/api/history/${encodeURIComponent(itemId)}`, {
    method: 'DELETE',
  })
}

export function clearAllHistory(): Promise<DeleteHistoryResponse> {
  return requestJson<DeleteHistoryResponse>('/api/history', {
    method: 'DELETE',
  })
}

export function fetchUserSettings(): Promise<UserSettingsResponse> {
  return requestJson<UserSettingsResponse>('/api/settings', {
    method: 'GET',
  })
}

export function saveUserSettings(
  payload: UserSettingsUpdatePayload,
): Promise<UserSettingsResponse> {
  return requestJson<UserSettingsResponse>('/api/settings', {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
}

export function resetUserSettings(): Promise<UserSettingsResponse> {
  return requestJson<UserSettingsResponse>('/api/settings', {
    method: 'DELETE',
  })
}
