import type { MeetingAnalysis, TaskItem } from '@/types/meeting'

function pad2(value: number): string {
  return String(value).padStart(2, '0')
}

export function formatDateTimeRu(date: Date = new Date()): { dateStr: string; timeStr: string } {
  const day = pad2(date.getDate())
  const month = pad2(date.getMonth() + 1)
  const year = date.getFullYear()
  const hours = pad2(date.getHours())
  const minutes = pad2(date.getMinutes())
  return {
    dateStr: `${day}.${month}.${year}`,
    timeStr: `${hours}:${minutes}`,
  }
}

export function buildMarkdownFilename(date: Date = new Date()): string {
  const year = date.getFullYear()
  const month = pad2(date.getMonth() + 1)
  const day = pad2(date.getDate())
  const hours = pad2(date.getHours())
  const minutes = pad2(date.getMinutes())
  return `meeting-summary-${year}-${month}-${day}_${hours}-${minutes}.md`
}

export function formatSummaryForCopy(analysis: MeetingAnalysis): string {
  const lines: string[] = ['Резюме встречи:', analysis.summary]

  if (analysis.participants.length > 0) {
    lines.push('', 'Действующие лица:')
    for (const person of analysis.participants) {
      lines.push(person.role ? `- ${person.name} (${person.role})` : `- ${person.name}`)
    }
  }

  if (analysis.agreements.length > 0) {
    lines.push('', 'Ключевые договорённости:')
    for (const agreement of analysis.agreements) {
      lines.push(`- ${agreement}`)
    }
  }

  return lines.join('\n')
}

export function formatTasksForCopy(tasks: TaskItem[]): string {
  if (tasks.length === 0) {
    return 'На встрече не обсуждали конкретные задачи.'
  }

  const lines: string[] = ['Список задач:']
  for (const task of tasks) {
    const meta: string[] = []
    if (task.assignee) meta.push(`Ответственный: ${task.assignee}`)
    if (task.deadline) meta.push(`Срок: ${task.deadline}`)
    lines.push(meta.length > 0 ? `- ${task.title} (${meta.join(', ')})` : `- ${task.title}`)
  }
  return lines.join('\n')
}

export function formatMeetingMarkdown(
  analysis: MeetingAnalysis,
  date: Date = new Date(),
): string {
  const { dateStr, timeStr } = formatDateTimeRu(date)
  const lines: string[] = [
    '# Итоги встречи',
    '',
    `- **Дата:** ${dateStr}`,
    `- **Время:** ${timeStr}`,
    '',
    '## Краткая сводка',
    '',
    analysis.summary,
  ]

  lines.push('', '## Действующие лица', '')
  if (analysis.participants.length > 0) {
    for (const person of analysis.participants) {
      lines.push(person.role ? `- **${person.name}** — ${person.role}` : `- **${person.name}**`)
    }
  } else {
    lines.push('_Участники явно не упоминались._')
  }

  if (analysis.agreements.length > 0) {
    lines.push('', '## Ключевые договорённости', '')
    for (const agreement of analysis.agreements) {
      lines.push(`- ${agreement}`)
    }
  }

  lines.push('', '## Список задач', '')
  if (analysis.tasks.length > 0) {
    for (const task of analysis.tasks) {
      const meta: string[] = []
      if (task.assignee) meta.push(`ответственный: ${task.assignee}`)
      if (task.deadline) meta.push(`срок: ${task.deadline}`)
      lines.push(meta.length > 0 ? `- [ ] ${task.title} _(${meta.join('; ')})_` : `- [ ] ${task.title}`)
    }
  } else {
    lines.push('_На встрече не обсуждали конкретные задачи._')
  }

  lines.push('')
  return lines.join('\n')
}

export async function copyTextToClipboard(text: string): Promise<boolean> {
  if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text)
      return true
    } catch {
      // Переходим к запасному способу через временный textarea
    }
  }

  if (typeof document === 'undefined') {
    return false
  }

  try {
    const textarea = document.createElement('textarea')
    textarea.value = text
    textarea.setAttribute('readonly', '')
    textarea.style.position = 'fixed'
    textarea.style.opacity = '0'
    document.body.appendChild(textarea)
    textarea.select()
    const copied = document.execCommand('copy')
    document.body.removeChild(textarea)
    return copied
  } catch {
    return false
  }
}

export function downloadMarkdownFile(
  analysis: MeetingAnalysis,
  date: Date = new Date(),
): void {
  const markdown = formatMeetingMarkdown(analysis, date)
  const filename = buildMarkdownFilename(date)
  const blob = new Blob([markdown], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)

  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.style.display = 'none'
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)

  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
