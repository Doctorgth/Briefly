import { mount } from '@vue/test-utils'
import ResultsPanel from '@/components/results/ResultsPanel.vue'
import HistoryDrawer from '@/components/history/HistoryDrawer.vue'
import ErrorBanner from '@/components/feedback/ErrorBanner.vue'

describe('XSS protection', () => {
  const xssScript = '<script>window.__xss = 1</script>'
  const xssImg = '<img src=x onerror="window.__xss = 2">'
  const xssSvg = '<svg onload="window.__xss = 3"></svg>'

  it('ResultsPanel рендерит потенциальные XSS-строки как обычный текст, не создавая DOM-теги', () => {
    const wrapper = mount(ResultsPanel, {
      props: {
        isLoading: false,
        meta: { inputTokens: 12, provider: 'mock', model: xssImg },
        result: {
          summary: `${xssScript} ${xssImg}`,
          participants: [{ name: xssSvg, role: xssImg }],
          tasks: [{ title: xssScript, assignee: xssImg, deadline: xssSvg }],
          agreements: [xssScript],
        },
      },
    })

    expect(wrapper.find('script').exists()).toBe(false)
    expect(wrapper.find('img').exists()).toBe(false)
    expect(wrapper.find('svg').exists()).toBe(false)
    expect(wrapper.text()).toContain('<script>window.__xss = 1</script>')
  })

  it('HistoryDrawer безопасно экранирует XSS в тексте встречи и причине ошибки', () => {
    const wrapper = mount(HistoryDrawer, {
      props: {
        open: true,
        isLoading: false,
        error: null,
        items: [
          {
            id: 'xss-1',
            created_at: '2025-01-01T10:00:00Z',
            text: `${xssScript} ${xssImg}`,
            status: 'error',
            error_code: 'TEST',
            error_message: `${xssSvg} ошибка`,
            analysis: null,
            input_tokens: 5,
            provider: null,
            model: null,
          },
        ],
      },
    })

    expect(wrapper.find('script').exists()).toBe(false)
    expect(wrapper.find('img').exists()).toBe(false)
    expect(wrapper.find('svg').exists()).toBe(false)
    expect(wrapper.text()).toContain('<script>window.__xss = 1</script>')
    expect(wrapper.text()).toContain('<svg onload="window.__xss = 3"></svg>')
  })

  it('ErrorBanner безопасно экранирует XSS внутри всплывающего тултипа', async () => {
    const wrapper = mount(ErrorBanner, {
      props: {
        message: `${xssScript} ${xssImg}`,
        canRetry: true,
      },
    })

    await wrapper.get('[data-testid="error-details-hint"]').trigger('click')
    expect(wrapper.find('script').exists()).toBe(false)
    expect(wrapper.find('img').exists()).toBe(false)
    expect(wrapper.get('[data-testid="error-details-tooltip"]').text()).toContain(
      '<script>window.__xss = 1</script>',
    )
  })
})
