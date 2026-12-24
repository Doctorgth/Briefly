<script setup lang="ts">
import { computed, ref } from 'vue'
import type { LimitsSnapshot } from '@/types/meeting'
import { formatNumber, formatWaitDuration } from '@/utils/formatters'

const props = defineProps<{
  limits: LimitsSnapshot | null
  currentTokens: number
  maxTokens: number
  isTokenExact: boolean
  isCountingTokens: boolean
  limitsError: string | null
}>()

const tokenPercent = computed(() => {
  if (props.maxTokens <= 0) return 0
  return Math.min(100, Math.round((props.currentTokens / props.maxTokens) * 100))
})

const tokenState = computed(() => {
  if (props.currentTokens > props.maxTokens) return 'danger'
  if (props.currentTokens >= props.maxTokens * 0.8) return 'warn'
  return 'ok'
})

const hourUsed = computed(() => props.limits?.used_this_hour ?? 0)
const hourMax = computed(() => props.limits?.max_requests_per_hour ?? 20)
const hourPercent = computed(() =>
  hourMax.value > 0 ? Math.min(100, Math.round((hourUsed.value / hourMax.value) * 100)) : 0,
)
const hourState = computed(() => {
  if (hourUsed.value >= hourMax.value) return 'danger'
  if (hourUsed.value >= hourMax.value * 0.8) return 'warn'
  return 'ok'
})
const usingCustomKey = computed(() => Boolean(props.limits?.using_custom_key))

const hourResetText = computed(() => {
  if (usingCustomKey.value) {
    return 'Свой ключ'
  }
  if (hourUsed.value > 0 && props.limits?.reset_hour_seconds) {
    return 'Сброс через ' + formatWaitDuration(props.limits.reset_hour_seconds)
  }
  return 'Окно: 1 ч'
})

const dayUsed = computed(() => props.limits?.used_today ?? 0)
const dayMax = computed(() => props.limits?.max_requests_per_day ?? 60)
const dayPercent = computed(() =>
  dayMax.value > 0 ? Math.min(100, Math.round((dayUsed.value / dayMax.value) * 100)) : 0,
)
const dayState = computed(() => {
  if (dayUsed.value >= dayMax.value) return 'danger'
  if (dayUsed.value >= dayMax.value * 0.8) return 'warn'
  return 'ok'
})
const dayResetText = computed(() => {
  if (usingCustomKey.value) {
    return 'Без лимита'
  }
  if (dayUsed.value > 0 && props.limits?.reset_day_seconds) {
    return 'Сброс через ' + formatWaitDuration(props.limits.reset_day_seconds)
  }
  return 'Окно: 24 ч'
})

const showGlobalTooltip = ref(false)
</script>

<template>
  <section class="limits-bar" aria-label="Текущие лимиты" data-testid="limits-bar">
    <article
      class="limit-card"
      :class="{
        'limit-card--warn': tokenState === 'warn',
        'limit-card--danger': tokenState === 'danger',
      }"
      data-testid="token-limit-card"
    >
      <div class="limit-card__top">
        <span class="limit-card__label">Токены в запросе</span>
        <span class="limit-card__tag">
          {{ isCountingTokens ? 'подсчёт…' : isTokenExact ? 'tiktoken' : 'оценка' }}
        </span>
      </div>
      <div class="limit-card__value" data-testid="token-counter-value">
        {{ formatNumber(currentTokens) }} / {{ formatNumber(maxTokens) }}
      </div>
      <div class="progress">
        <div
          class="progress__fill"
          :class="{
            'progress__fill--warn': tokenState === 'warn',
            'progress__fill--danger': tokenState === 'danger',
          }"
          :style="{ width: tokenPercent + '%' }"
        ></div>
      </div>
    </article>

    <article
      class="limit-card"
      :class="{
        'limit-card--warn': hourState === 'warn',
        'limit-card--danger': hourState === 'danger',
      }"
      data-testid="hour-limit-card"
    >
      <div class="limit-card__top">
        <span class="limit-card__label">Лимит в час</span>
        <span class="limit-card__tag" data-testid="hour-reset-tag">{{ hourResetText }}</span>
      </div>
      <div class="limit-card__value" data-testid="hour-counter-value">
        Использовано: {{ hourUsed }} из {{ hourMax }}
      </div>
      <div class="progress">
        <div
          class="progress__fill"
          :class="{
            'progress__fill--warn': hourState === 'warn',
            'progress__fill--danger': hourState === 'danger',
          }"
          :style="{ width: hourPercent + '%' }"
        ></div>
      </div>
    </article>

    <article
      class="limit-card"
      :class="{
        'limit-card--warn': dayState === 'warn',
        'limit-card--danger': dayState === 'danger',
      }"
      data-testid="day-limit-card"
    >
      <div class="limit-card__top">
        <span class="limit-card__label limit-card__label--with-hint">
          <span>Лимит в день</span>
          <span
            class="tooltip-wrap"
            @mouseenter="showGlobalTooltip = true"
            @mouseleave="showGlobalTooltip = false"
          >
            <button
              type="button"
              class="hint-icon"
              aria-label="Подсказка: общий лимит на всех пользователей"
              data-testid="global-limit-hint"
              @focus="showGlobalTooltip = true"
              @blur="showGlobalTooltip = false"
              @click.stop="showGlobalTooltip = !showGlobalTooltip"
            >
              ?
            </button>
            <span
              v-if="showGlobalTooltip"
              class="tooltip-bubble"
              role="tooltip"
              data-testid="global-limit-tooltip"
            >
              Общий дневной лимит на всех пользователей сервиса.
            </span>
          </span>
        </span>
        <span class="limit-card__tag" data-testid="day-reset-tag">{{ dayResetText }}</span>
      </div>
      <div class="limit-card__value" data-testid="day-counter-value">
        Использовано: {{ dayUsed }} из {{ dayMax }}
      </div>
      <div class="progress">
        <div
          class="progress__fill"
          :class="{
            'progress__fill--warn': dayState === 'warn',
            'progress__fill--danger': dayState === 'danger',
          }"
          :style="{ width: dayPercent + '%' }"
        ></div>
      </div>
    </article>
  </section>
</template>