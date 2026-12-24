/**
 * Быстрая клиентская оценка количества токенов до получения точного ответа
 * от OpenAI tiktoken на сервере (POST /api/tokens).
 */
export function estimateTokensLocally(text: string): number {
  const trimmed = text.trim()
  if (!trimmed) {
    return 0
  }
  // Для кириллицы/смешанного текста cl100k_base даёт примерно 1 токен на 2.5–3 символа
  const cyrillicMatches = trimmed.match(/[\u0400-\u04FF]/g)
  const cyrillicCount = cyrillicMatches ? cyrillicMatches.length : 0
  const otherCount = trimmed.length - cyrillicCount
  return Math.max(1, Math.ceil(cyrillicCount / 2.2 + otherCount / 3.8))
}
