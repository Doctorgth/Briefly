import { useMeetingAnalysis } from '@/composables/useMeetingAnalysis'
import type { LimitsSnapshot } from '@/types/meeting'

const sampleLimits: LimitsSnapshot = {
  max_tokens_per_request: 30000,
  max_requests_per_hour: 20,
  max_requests_per_day: 60,
  used_this_hour: 1,
  used_today: 1,
  remaining_this_hour: 19,
  remaining_today: 59,
  reset_hour_seconds: 0,
  reset_day_seconds: 0,
  tokenizer_encoding: 'cl100k_base',
}

describe('useMeetingAnalysis', () => {
  it('НЕ отправляет запрос на сервер, если поле пустое или содержит одни пробелы', async () => {
    const fetchMock = vi.fn()
    vi.stubGlobal('fetch', fetchMock)

    const analysis = useMeetingAnalysis({
      getCurrentTokens: () => 0,
      getMaxTokens: () => 30000,
      onLimitsUpdated: vi.fn(),
    })

    analysis.transcript.value = '   \n\t  '
    const ok = await analysis.submit()

    expect(ok).toBe(false)
    expect(fetchMock).not.toHaveBeenCalled()
    expect(analysis.validationError.value).toContain('Введите текст')
  })

  it('отправляет строго { text } (без служебных полей) и обновляет лимиты', async () => {
    const onLimitsUpdated = vi.fn()
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          analysis: {
            summary: 'Итог',
            participants: [],
            tasks: [],
            agreements: [],
          },
          input_tokens: 10,
          provider: 'mock',
          model: 'mock-xml-v1',
          limits: sampleLimits,
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    )
    vi.stubGlobal('fetch', fetchMock)

    const analysis = useMeetingAnalysis({
      getCurrentTokens: () => 10,
      getMaxTokens: () => 30000,
      onLimitsUpdated,
    })

    analysis.transcript.value = 'Договорились созвониться завтра.'
    const ok = await analysis.submit()

    expect(ok).toBe(true)
    expect(fetchMock).toHaveBeenCalledTimes(1)
    const sentBody = JSON.parse(fetchMock.mock.calls[0][1].body as string)
    expect(Object.keys(sentBody)).toEqual(['text'])
    expect(onLimitsUpdated).toHaveBeenCalledWith(sampleLimits)
  })

  it('при ошибке 429 сохраняет введённый текст и обновляет счётчик лимитов', async () => {
    const exhaustedLimits: LimitsSnapshot = {
      ...sampleLimits,
      used_this_hour: 20,
      remaining_this_hour: 0,
      reset_hour_seconds: 1200,
    }
    const onLimitsUpdated = vi.fn()

    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            error: {
              code: 'HOURLY_RATE_LIMIT_EXCEEDED',
              message: 'Превышен часовой лимит запросов (20 в час).',
              limits: exhaustedLimits,
              retry_after_seconds: 1200,
            },
          }),
          { status: 429, headers: { 'Content-Type': 'application/json' } },
        ),
      ),
    )

    const analysis = useMeetingAnalysis({
      getCurrentTokens: () => 12,
      getMaxTokens: () => 30000,
      onLimitsUpdated,
    })

    const originalText = 'Важный текст встречи, который нельзя потерять'
    analysis.transcript.value = originalText
    const ok = await analysis.submit()

    expect(ok).toBe(false)
    expect(analysis.transcript.value).toBe(originalText)
    expect(analysis.serverError.value).toContain('часовой лимит')
    expect(onLimitsUpdated).toHaveBeenCalledWith(exhaustedLimits)
  })

  it('при сбое нового запроса очищает предыдущий результат, но сохраняет введённый текст', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            analysis: {
              summary: 'Старое резюме',
              participants: [],
              tasks: [{ title: 'Старая задача', assignee: 'Илья', deadline: null }],
              agreements: [],
            },
            input_tokens: 10,
            provider: 'mock',
            model: 'mock-xml-v1',
            limits: sampleLimits,
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            error: {
              code: 'PROVIDER_OVERLOADED',
              message: 'Модель перегружена.',
            },
          }),
          { status: 503, headers: { 'Content-Type': 'application/json' } },
        ),
      )
    vi.stubGlobal('fetch', fetchMock)

    const analysis = useMeetingAnalysis({
      getCurrentTokens: () => 10,
      getMaxTokens: () => 30000,
      onLimitsUpdated: vi.fn(),
    })

    analysis.transcript.value = 'Первая встреча'
    expect(await analysis.submit()).toBe(true)
    expect(analysis.result.value).not.toBeNull()

    analysis.transcript.value = 'Вторая встреча (сбой)'
    expect(await analysis.submit()).toBe(false)
    expect(analysis.transcript.value).toBe('Вторая встреча (сбой)')
    expect(analysis.result.value).toBeNull()
    expect(analysis.meta.value).toBeNull()
    expect(analysis.serverError.value).toContain('перегружена')
  })

  it('при сетевой ошибке сохраняет текст и показывает понятное сообщение', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))

    const analysis = useMeetingAnalysis({
      getCurrentTokens: () => 8,
      getMaxTokens: () => 30000,
      onLimitsUpdated: vi.fn(),
    })

    analysis.transcript.value = 'Текст встречи'
    const ok = await analysis.submit()

    expect(ok).toBe(false)
    expect(analysis.transcript.value).toBe('Текст встречи')
    expect(analysis.serverError.value).toContain('Не удалось подключиться к серверу')
  })
})
