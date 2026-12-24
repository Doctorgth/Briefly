export function formatNumber(value: number): string {
  return value.toLocaleString('ru-RU')
}

export function formatWaitDuration(seconds: number): string {
  if (seconds <= 0) {
    return 'меньше минуты'
  }
  if (seconds < 60) {
    return `${seconds} сек.`
  }
  const minutes = Math.ceil(seconds / 60)
  if (minutes < 60) {
    return `${minutes} мин.`
  }
  const hours = Math.floor(minutes / 60)
  const remMinutes = minutes % 60
  return remMinutes > 0 ? `${hours} ч. ${remMinutes} мин.` : `${hours} ч.`
}
