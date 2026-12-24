import { computed, onBeforeUnmount, ref } from 'vue'
import { fetchLimits, fetchTokenCount } from '@/api/meetingApi'
import { DEFAULT_MAX_TOKENS, TOKEN_DEBOUNCE_MS } from '@/config/env'
import type { LimitsSnapshot } from '@/types/meeting'
import { estimateTokensLocally } from '@/utils/tokenEstimate'

export function useLimits() {
  const limits = ref<LimitsSnapshot | null>(null)
  const limitsLoading = ref(false)
  const limitsError = ref<string | null>(null)

  const currentTokens = ref(0)
  const isTokenExact = ref(true)
  const isCountingTokens = ref(false)

  let debounceTimer: ReturnType<typeof setTimeout> | null = null
  let tokenRequestSeq = 0

  const maxTokens = computed(() => limits.value?.max_tokens_per_request ?? DEFAULT_MAX_TOKENS)
  const isTokenExceeded = computed(() => currentTokens.value > maxTokens.value)
  const isRateLimited = computed(() => {
    if (!limits.value) return false
    return limits.value.remaining_this_hour <= 0 || limits.value.remaining_today <= 0
  })

  function applyLimits(snapshot: LimitsSnapshot | null | undefined) {
    if (snapshot) {
      limits.value = snapshot
      limitsError.value = null
    }
  }

  async function refreshLimits() {
    limitsLoading.value = true
    try {
      const snapshot = await fetchLimits()
      applyLimits(snapshot)
    } catch {
      limitsError.value = 'Не удалось загрузить счётчик лимитов'
    } finally {
      limitsLoading.value = false
    }
  }

  function updateTokensForText(text: string) {
    if (debounceTimer) {
      clearTimeout(debounceTimer)
      debounceTimer = null
    }

    if (!text.trim()) {
      tokenRequestSeq += 1
      currentTokens.value = 0
      isTokenExact.value = true
      isCountingTokens.value = false
      return
    }

    // Мгновенная локальная оценка, чтобы пользователь не ждал ответа сервера
    currentTokens.value = estimateTokensLocally(text)
    isTokenExact.value = false

    const seq = ++tokenRequestSeq
    debounceTimer = setTimeout(async () => {
      isCountingTokens.value = true
      try {
        const result = await fetchTokenCount(text)
        if (seq === tokenRequestSeq) {
          currentTokens.value = result.tokens
          isTokenExact.value = result.method === 'tiktoken'
          if (limits.value && limits.value.max_tokens_per_request !== result.max_tokens_per_request) {
            limits.value = {
              ...limits.value,
              max_tokens_per_request: result.max_tokens_per_request,
            }
          }
        }
      } catch {
        // При временной ошибке оставляем локальную оценку
        if (seq === tokenRequestSeq) {
          isTokenExact.value = false
        }
      } finally {
        if (seq === tokenRequestSeq) {
          isCountingTokens.value = false
        }
      }
    }, TOKEN_DEBOUNCE_MS)
  }

  function cleanup() {
    if (debounceTimer) {
      clearTimeout(debounceTimer)
      debounceTimer = null
    }
  }

  onBeforeUnmount(cleanup)

  return {
    limits,
    limitsLoading,
    limitsError,
    currentTokens,
    isTokenExact,
    isCountingTokens,
    maxTokens,
    isTokenExceeded,
    isRateLimited,
    applyLimits,
    refreshLimits,
    updateTokensForText,
    cleanup,
  }
}
