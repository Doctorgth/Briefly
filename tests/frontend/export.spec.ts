import {
  buildMarkdownFilename,
  formatMeetingMarkdown,
  formatSummaryForCopy,
  formatTasksForCopy,
} from '@/utils/exportMeeting'
import type { MeetingAnalysis } from '@/types/meeting'

const sampleAnalysis: MeetingAnalysis = {
  summary: 'Команда договорилась выпустить первую версию в пятницу.',
  participants: [
    { name: 'Аня', role: 'дизайнер' },
    { name: 'Борис', role: null },
  ],
  tasks: [
    { title: 'Подготовить макет', assignee: 'Аня', deadline: null },
    { title: 'Проверить форму', assignee: 'Борис', deadline: 'четверг' },
  ],
  agreements: ['Выпустить первую версию в пятницу'],
}

describe('exportMeeting utilities', () => {
  it('formatSummaryForCopy включает резюме, действующих лиц и договорённости', () => {
    const text = formatSummaryForCopy(sampleAnalysis)
    expect(text).toContain('Команда договорилась выпустить первую версию в пятницу.')
    expect(text).toContain('- Аня (дизайнер)')
    expect(text).toContain('- Борис')
    expect(text).toContain('- Выпустить первую версию в пятницу')
  })

  it('formatTasksForCopy формирует задачи и не добавляет несуществующие сроки', () => {
    const text = formatTasksForCopy(sampleAnalysis.tasks)
    expect(text).toContain('- Подготовить макет (Ответственный: Аня)')
    expect(text).not.toContain('Подготовить макет (Ответственный: Аня, Срок:')
    expect(text).toContain('- Проверить форму (Ответственный: Борис, Срок: четверг)')
  })

  it('formatMeetingMarkdown добавляет дату, время, сводку, лица и задачи', () => {
    const fixedDate = new Date(2025, 3, 18, 14, 5) // 18.04.2025 14:05
    const md = formatMeetingMarkdown(sampleAnalysis, fixedDate)

    expect(md).toContain('# Итоги встречи')
    expect(md).toContain('- **Дата:** 18.04.2025')
    expect(md).toContain('- **Время:** 14:05')
    expect(md).toContain('## Краткая сводка')
    expect(md).toContain('## Действующие лица')
    expect(md).toContain('- **Аня** — дизайнер')
    expect(md).toContain('## Список задач')
    expect(md).toContain('- [ ] Подготовить макет _(ответственный: Аня)_')
    expect(md).toContain('- [ ] Проверить форму _(ответственный: Борис; срок: четверг)_')

    expect(buildMarkdownFilename(fixedDate)).toBe('meeting-summary-2025-04-18_14-05.md')
  })

  it('formatMeetingMarkdown корректно оформляет встречу без задач и участников', () => {
    const emptyAnalysis: MeetingAnalysis = {
      summary: 'Короткий разговор без задач.',
      participants: [],
      tasks: [],
      agreements: [],
    }
    const md = formatMeetingMarkdown(emptyAnalysis, new Date(2025, 0, 2, 9, 3))
    expect(md).toContain('Участники явно не упоминались')
    expect(md).toContain('На встрече не обсуждали конкретные задачи')
  })
})
