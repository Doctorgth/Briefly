import { ref } from 'vue'
import { ApiRequestError } from '@/api/httpClient'
import { summarizeTranscript } from '@/api/meetingApi'
import type { LimitsSnapshot, MeetingAnalysis } from '@/types/meeting'
import { validateTranscript } from '@/utils/validation'

export interface UseMeetingAnalysisOptions {
  getCurrentTokens: () => number
  getMaxTokens: () => number
  onLimitsUpdated: (snapshot: LimitsSnapshot | null | undefined) => void
  onHistoryChanged?: () => void
}

export function useMeetingAnalysis(options: UseMeetingAnalysisOptions) {
  const transcript = ref('')
  const validationError = ref<string | null>(null)
  const serverError = ref<string | null>(null)
  const serverErrorCode = ref<string | null>(null)
  const isLoading = ref(false)
  const result = ref<MeetingAnalysis | null>(null)
  const meta = ref<{ inputTokens: number; provider: string; model: string } | null>(null)

  function clearValidationError() {
    if (validationError.value) {
      validationError.value = null
    }
  }

  async function submit(): Promise<boolean> {
    if (isLoading.value) {
      return false
    }

    const validation = validateTranscript(
      transcript.value,
      options.getCurrentTokens(),
      options.getMaxTokens(),
    )

    if (!validation.valid) {
      validationError.value = validation.message
      serverError.value = null
      serverErrorCode.value = null
      return false
    }

    validationError.value = null
    serverError.value = null
    serverErrorCode.value = null
    isLoading.value = true

    try {
      const response = await summarizeTranscript(transcript.value)
      result.value = response.analysis
      meta.value = {
        inputTokens: response.input_tokens,
        provider: response.provider,
        model: response.model,
      }
      options.onLimitsUpdated(response.limits)
      options.onHistoryChanged?.()
      return true
    } catch (error) {
      // Сбрасываем старый результат, чтобы при сбое нового запроса не показывать чужие карточки
      result.value = null
      meta.value = null
      // Введённый текст намеренно НЕ очищается — пользователь может сразу повторить запрос
      if (error instanceof ApiRequestError) {
        serverError.value = error.message
        serverErrorCode.value = error.code
        if (error.detail?.limits) {
          options.onLimitsUpdated(error.detail.limits)
        }
      } else {
        serverError.value = 'Не удалось обработать встречу. Попробуйте повторить запрос.'
        serverErrorCode.value = 'UNKNOWN_ERROR'
      }
      options.onHistoryChanged?.()
      return false
    } finally {
      isLoading.value = false
    }
  }

  function applyHistoryEntry(payload: {
    text: string
    analysis: MeetingAnalysis | null
    inputTokens: number | null
    provider: string | null
    model: string | null
    errorMessage?: string | null
  }) {
    transcript.value = payload.text
    validationError.value = null
    if (payload.analysis) {
      result.value = payload.analysis
      meta.value = {
        inputTokens: payload.inputTokens ?? 0,
        provider: payload.provider ?? '',
        model: payload.model ?? '',
      }
      serverError.value = null
      serverErrorCode.value = null
    } else {
      result.value = null
      meta.value = null
      serverError.value = payload.errorMessage ?? null
      serverErrorCode.value = null
    }
  }

  function resetAll() {
    transcript.value = ''
    validationError.value = null
    serverError.value = null
    serverErrorCode.value = null
    result.value = null
    meta.value = null
  }

  return {
    transcript,
    validationError,
    serverError,
    serverErrorCode,
    isLoading,
    result,
    meta,
    clearValidationError,
    submit,
    applyHistoryEntry,
    resetAll,
  }
}
