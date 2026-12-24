import { validateTranscript } from '@/utils/validation'
import { estimateTokensLocally } from '@/utils/tokenEstimate'
import { formatWaitDuration } from '@/utils/formatters'

describe('validateTranscript', () => {
  it('отклоняет пустую строку', () => {
    const result = validateTranscript('', 0, 30000)
    expect(result.valid).toBe(false)
    expect(result.message).toContain('Введите текст')
  })

  it('отклоняет строку только из пробелов, табов и переносов', () => {
    const result = validateTranscript('   \t\n\r  ', 0, 30000)
    expect(result.valid).toBe(false)
    expect(result.message).toBeTruthy()
  })

  it('отклоняет превышение лимита токенов', () => {
    const result = validateTranscript('текст встречи', 30001, 30000)
    expect(result.valid).toBe(false)
    expect(result.message).toContain('лимит')
  })

  it('пропускает корректный текст в пределах лимита', () => {
    const result = validateTranscript('Аня сделает макет.', 12, 30000)
    expect(result.valid).toBe(true)
    expect(result.message).toBeNull()
  })
})

describe('estimateTokensLocally', () => {
  it('возвращает 0 для пустого ввода', () => {
    expect(estimateTokensLocally('   ')).toBe(0)
  })

  it('возвращает положительное число для кириллицы', () => {
    expect(estimateTokensLocally('Договорились выпустить версию в пятницу')).toBeGreaterThan(5)
  })
})

describe('formatWaitDuration', () => {
  it('форматирует секунды и минуты', () => {
    expect(formatWaitDuration(45)).toBe('45 сек.')
    expect(formatWaitDuration(120)).toBe('2 мин.')
    expect(formatWaitDuration(3660)).toBe('1 ч. 1 мин.')
  })
})
