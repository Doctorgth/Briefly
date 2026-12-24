import { mount } from '@vue/test-utils'
import LimitsBar from '@/components/limits/LimitsBar.vue'
import TranscriptForm from '@/components/input/TranscriptForm.vue'
import ResultsPanel from '@/components/results/ResultsPanel.vue'
import ErrorBanner from '@/components/feedback/ErrorBanner.vue'
import ExamplesModal from '@/components/modals/ExamplesModal.vue'
import HistoryDrawer from '@/components/history/HistoryDrawer.vue'
import ConfirmModal from '@/components/modals/ConfirmModal.vue'

describe('LimitsBar', () => {
  it('отображает текущие токены и остаток часового/дневного лимитов', () => {
    const wrapper = mount(LimitsBar, {
      props: {
        limits: {
          max_tokens_per_request: 30000,
          max_requests_per_hour: 20,
          max_requests_per_day: 60,
          used_this_hour: 5,
          used_today: 12,
          remaining_this_hour: 15,
          remaining_today: 48,
          reset_hour_seconds: 0,
          reset_day_seconds: 0,
          tokenizer_encoding: 'cl100k_base',
        },
        currentTokens: 250,
        maxTokens: 30000,
        isTokenExact: true,
        isCountingTokens: false,
        limitsError: null,
      },
    })

    expect(wrapper.get('[data-testid="token-counter-value"]').text()).toContain('250')
    expect(wrapper.get('[data-testid="hour-counter-value"]').text()).toContain('5 из 20')
    expect(wrapper.get('[data-testid="day-counter-value"]').text()).toContain('12 из 60')
  })

  it('показывает таймер сброса при использованных лимитах и подсказку общего дневного лимита', async () => {
    const wrapper = mount(LimitsBar, {
      props: {
        limits: {
          max_tokens_per_request: 30000,
          max_requests_per_hour: 20,
          max_requests_per_day: 60,
          used_this_hour: 1,
          used_today: 4,
          remaining_this_hour: 19,
          remaining_today: 56,
          reset_hour_seconds: 3420,
          reset_day_seconds: 7200,
          tokenizer_encoding: 'cl100k_base',
          is_daily_global: true,
        },
        currentTokens: 10,
        maxTokens: 30000,
        isTokenExact: true,
        isCountingTokens: false,
        limitsError: null,
      },
    })

    expect(wrapper.get('[data-testid="hour-reset-tag"]').text()).toContain('Сброс через 57 мин.')
    await wrapper.get('[data-testid="global-limit-hint"]').trigger('click')
    expect(wrapper.get('[data-testid="global-limit-tooltip"]').text().toLowerCase()).toContain('общий')
  })

  it('подсвечивает карточку красным при превышении лимита токенов', () => {
    const wrapper = mount(LimitsBar, {
      props: {
        limits: null,
        currentTokens: 35000,
        maxTokens: 30000,
        isTokenExact: true,
        isCountingTokens: false,
        limitsError: null,
      },
    })
    expect(wrapper.get('[data-testid="token-limit-card"]').classes()).toContain('limit-card--danger')
  })
})

describe('TranscriptForm', () => {
  it('блокирует кнопку отправки и скачивания во время загрузки', () => {
    const wrapper = mount(TranscriptForm, {
      props: {
        modelValue: 'Текст встречи',
        isLoading: true,
        hasResult: false,
        validationError: null,
        serverError: null,
        currentTokens: 10,
        maxTokens: 30000,
      },
    })

    expect(wrapper.get('[data-testid="submit-button"]').attributes('disabled')).toBeDefined()
    expect(wrapper.get('[data-testid="download-markdown-button"]').attributes('disabled')).toBeDefined()
    expect(wrapper.get('[data-testid="submit-button"]').text()).toContain('Обрабатываем')
  })

  it('разблокирует и эмитит download при наличии результата', async () => {
    const wrapper = mount(TranscriptForm, {
      props: {
        modelValue: 'Текст встречи',
        isLoading: false,
        hasResult: true,
        validationError: null,
        serverError: null,
        currentTokens: 10,
        maxTokens: 30000,
      },
    })

    const downloadBtn = wrapper.get('[data-testid="download-markdown-button"]')
    expect(downloadBtn.attributes('disabled')).toBeUndefined()
    await downloadBtn.trigger('click')
    expect(wrapper.emitted('download')).toHaveLength(1)
  })

  it('показывает ошибку валидации и кнопку повтора при ошибке сервера со скрытой подсказкой', async () => {
    const wrapper = mount(TranscriptForm, {
      props: {
        modelValue: 'Сохраняемый текст',
        isLoading: false,
        hasResult: false,
        validationError: 'Введите текст расшифровки',
        serverError: 'Превышен часовой лимит запросов',
        currentTokens: 15,
        maxTokens: 30000,
      },
    })

    expect(wrapper.get('[data-testid="validation-error"]').text()).toContain('Введите текст')
    expect(wrapper.get('[data-testid="error-banner"]').text()).toContain('Не удалось обработать встречу')

    // Детали ошибки спрятаны под вопросиком
    await wrapper.get('[data-testid="error-details-hint"]').trigger('click')
    expect(wrapper.get('[data-testid="error-details-tooltip"]').text()).toContain('часовой лимит')

    await wrapper.get('[data-testid="retry-button"]').trigger('click')
    expect(wrapper.emitted('submit')).toHaveLength(1)
  })
})

describe('ResultsPanel', () => {
  it('корректно отображает резюме и задачи в двух окнах', () => {
    const wrapper = mount(ResultsPanel, {
      props: {
        isLoading: false,
        meta: { inputTokens: 25, provider: 'mock', model: 'mock-xml-v1' },
        result: {
          summary: 'Команда договорилась выпустить первую версию в пятницу.',
          participants: [{ name: 'Аня', role: null }],
          tasks: [
            { title: 'Подготовить макет', assignee: 'Аня', deadline: null },
            { title: 'Проверить форму', assignee: 'Борис', deadline: 'четверг' },
          ],
          agreements: ['Выпустить первую версию в пятницу'],
        },
      },
    })

    expect(wrapper.get('[data-testid="summary-content"]').text()).toContain('первую версию')
    const taskItems = wrapper.findAll('.task-item')
    expect(taskItems).toHaveLength(2)
    expect(taskItems[0].text()).toContain('Ответственный: Аня')
    expect(taskItems[0].text()).not.toContain('Срок:')
    expect(taskItems[1].text()).toContain('Срок: четверг')
  })

  it('прямо сообщает, когда на встрече не обсуждали задачи', () => {
    const wrapper = mount(ResultsPanel, {
      props: {
        isLoading: false,
        meta: null,
        result: {
          summary: 'Пообщались о новостях.',
          participants: [],
          tasks: [],
          agreements: [],
        },
      },
    })

    expect(wrapper.get('[data-testid="empty-tasks-message"]').text()).toContain(
      'не обсуждали конкретные задачи',
    )
  })

  it('показывает индикатор загрузки в обоих окнах', () => {
    const wrapper = mount(ResultsPanel, {
      props: {
        isLoading: true,
        meta: null,
        result: null,
      },
    })
    expect(wrapper.findAll('[data-testid="loading-state"]')).toHaveLength(2)
  })

  it('копирует резюме с лицами и список задач по нажатию кнопок Копировать', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined)
    vi.stubGlobal('navigator', { clipboard: { writeText } })

    const wrapper = mount(ResultsPanel, {
      props: {
        isLoading: false,
        meta: { inputTokens: 25, provider: 'mock', model: 'mock-xml-v1' },
        result: {
          summary: 'Выпуск в пятницу.',
          participants: [{ name: 'Аня', role: null }],
          tasks: [{ title: 'Подготовить макет', assignee: 'Аня', deadline: null }],
          agreements: [],
        },
      },
    })

    await wrapper.get('[data-testid="copy-summary-button"]').trigger('click')
    expect(writeText).toHaveBeenNthCalledWith(
      1,
      expect.stringContaining('Выпуск в пятницу.'),
    )
    expect(writeText.mock.calls[0][0]).toContain('- Аня')
    expect(wrapper.get('[data-testid="copy-summary-button"]').text()).toContain('Скопировано')

    await wrapper.get('[data-testid="copy-tasks-button"]').trigger('click')
    expect(writeText.mock.calls[1][0]).toContain('Подготовить макет')
    expect(wrapper.get('[data-testid="copy-tasks-button"]').text()).toContain('Скопировано')
  })
})

describe('ErrorBanner', () => {
  it('эмитит событие retry по клику и показывает детали по тултипу', async () => {
    const wrapper = mount(ErrorBanner, {
      props: { message: 'Ошибка сети', canRetry: true },
    })
    expect(wrapper.find('[data-testid="error-details-tooltip"]').exists()).toBe(false)
    await wrapper.get('[data-testid="error-details-hint"]').trigger('click')
    expect(wrapper.get('[data-testid="error-details-tooltip"]').text()).toContain('Ошибка сети')

    await wrapper.get('[data-testid="retry-button"]').trigger('click')
    expect(wrapper.emitted('retry')).toHaveLength(1)
  })
})

describe('ExamplesModal', () => {
  it('показывает 6 примеров, раскрывает текст и вставляет выбранный', async () => {
    const wrapper = mount(ExamplesModal, {
      props: { open: true },
    })

    expect(wrapper.findAll('.example-item')).toHaveLength(6)
    expect(wrapper.find('[data-testid="example-item-off-topic-long"]').exists()).toBe(true)
    await wrapper.find('[data-testid="example-item-no-tasks"] .example-item__header').trigger('click')
    expect(wrapper.find('[data-testid="example-text-no-tasks"]').exists()).toBe(true)

    await wrapper.get('[data-testid="use-example-no-tasks"]').trigger('click')
    expect(wrapper.emitted('select')).toHaveLength(1)
    expect(wrapper.emitted('close')).toHaveLength(1)
  })
})

describe('HistoryDrawer & ConfirmModal', () => {
  it('показывает успех и ошибку, требует подтверждения перед удалением и очисткой', async () => {
    const wrapper = mount(HistoryDrawer, {
      props: {
        open: true,
        isLoading: false,
        error: null,
        items: [
          {
            id: 'ok-1',
            created_at: '2025-01-01T10:00:00Z',
            text: 'Успешный текст',
            status: 'success',
            error_code: null,
            error_message: null,
            analysis: {
              summary: 'Резюме',
              participants: [],
              tasks: [],
              agreements: [],
            },
            input_tokens: 10,
            provider: 'mock',
            model: 'mock-xml-v1',
          },
          {
            id: 'err-1',
            created_at: '2025-01-01T10:05:00Z',
            text: 'Неудачный текст',
            status: 'error',
            error_code: 'PROVIDER_TIMEOUT',
            error_message: 'Таймаут модели',
            analysis: null,
            input_tokens: 10,
            provider: null,
            model: null,
          },
        ],
      },
    })

    expect(wrapper.get('[data-testid="history-item-error"]').text()).toContain('Таймаут модели')

    // Удаление отдельной записи требует подтверждения в модалке
    await wrapper.get('[data-testid="delete-history-ok-1"]').trigger('click')
    expect(wrapper.emitted('deleteItem')).toBeUndefined()
    await wrapper.get('[data-testid="confirm-accept-button"]').trigger('click')
    expect(wrapper.emitted('deleteItem')).toEqual([['ok-1']])

    // Очистка всей истории требует подтверждения; отмена не эмитит clearAll
    await wrapper.get('[data-testid="clear-history-button"]').trigger('click')
    await wrapper.get('[data-testid="confirm-cancel-button"]').trigger('click')
    expect(wrapper.emitted('clearAll')).toBeUndefined()

    await wrapper.get('[data-testid="clear-history-button"]').trigger('click')
    await wrapper.get('[data-testid="confirm-accept-button"]').trigger('click')
    expect(wrapper.emitted('clearAll')).toHaveLength(1)

    // Клик на успешную запись передаёт её для подстановки в плашки
    await wrapper.get('[data-testid="apply-history-ok-1"]').trigger('click')
    expect(wrapper.emitted('select')).toHaveLength(1)
  })

  it('ConfirmModal корректно эмитит confirm и cancel', async () => {
    const wrapper = mount(ConfirmModal, {
      props: { open: true, title: 'Точно?', message: 'Проверка' },
    })
    await wrapper.get('[data-testid="confirm-cancel-button"]').trigger('click')
    expect(wrapper.emitted('cancel')).toHaveLength(1)
    await wrapper.get('[data-testid="confirm-accept-button"]').trigger('click')
    expect(wrapper.emitted('confirm')).toHaveLength(1)
  })
})
