export interface TranscriptValidationResult {
  valid: boolean
  message: string | null
}

export function validateTranscript(
  rawText: string,
  currentTokens: number,
  maxTokens: number,
): TranscriptValidationResult {
  if (rawText.trim().length === 0) {
    return {
      valid: false,
      message: 'Введите текст расшифровки встречи — пустое поле или одни пробелы обработать нельзя.',
    }
  }

  if (maxTokens > 0 && currentTokens > maxTokens) {
    return {
      valid: false,
      message: `Текст превышает лимит ${maxTokens.toLocaleString('ru-RU')} токенов (сейчас ~${currentTokens.toLocaleString('ru-RU')}). Сократите текст перед отправкой.`,
    }
  }

  return { valid: true, message: null }
}
