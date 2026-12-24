<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue'
import AgreementsSection from '@/components/results/AgreementsSection.vue'
import ParticipantsChips from '@/components/results/ParticipantsChips.vue'
import SummarySection from '@/components/results/SummarySection.vue'
import TasksSection from '@/components/results/TasksSection.vue'
import LoadingState from '@/components/feedback/LoadingState.vue'
import type { MeetingAnalysis } from '@/types/meeting'
import { formatNumber } from '@/utils/formatters'
import {
  copyTextToClipboard,
  formatSummaryForCopy,
  formatTasksForCopy,
} from '@/utils/exportMeeting'

const props = defineProps<{
  result: MeetingAnalysis | null
  isLoading: boolean
  meta: { inputTokens: number; provider: string; model: string } | null
}>()

const summaryCopied = ref(false)
const tasksCopied = ref(false)
let summaryTimer: ReturnType<typeof setTimeout> | null = null
let tasksTimer: ReturnType<typeof setTimeout> | null = null

async function copySummary() {
  if (!props.result) return
  const ok = await copyTextToClipboard(formatSummaryForCopy(props.result))
  if (!ok) return
  summaryCopied.value = true
  if (summaryTimer) clearTimeout(summaryTimer)
  summaryTimer = setTimeout(() => {
    summaryCopied.value = false
  }, 2000)
}

async function copyTasks() {
  if (!props.result) return
  const ok = await copyTextToClipboard(formatTasksForCopy(props.result.tasks))
  if (!ok) return
  tasksCopied.value = true
  if (tasksTimer) clearTimeout(tasksTimer)
  tasksTimer = setTimeout(() => {
    tasksCopied.value = false
  }, 2000)
}

onBeforeUnmount(() => {
  if (summaryTimer) clearTimeout(summaryTimer)
  if (tasksTimer) clearTimeout(tasksTimer)
})
</script>

<template>
  <!-- Плашка 2: Краткое резюме -->
  <section class="card panel-card" aria-labelledby="summary-window-heading">
    <div class="card__header">
      <h2 id="summary-window-heading" class="card__title">Краткое резюме встречи</h2>
      <div v-if="result && !isLoading" class="card__header-actions">
        <span v-if="meta && meta.model" class="limit-card__tag">
          {{ meta.model }}
        </span>
        <button
          type="button"
          class="btn btn--ghost btn--sm"
          :class="{ 'btn--copied': summaryCopied }"
          data-testid="copy-summary-button"
          @click="copySummary"
        >
          {{ summaryCopied ? 'Скопировано ✓' : 'Копировать' }}
        </button>
      </div>
    </div>

    <LoadingState v-if="isLoading" />

    <div v-else-if="result" class="results-stack" data-testid="summary-content">
      <SummarySection :summary="result.summary" />
      <ParticipantsChips :participants="result.participants" />
      <AgreementsSection :agreements="result.agreements" />

      <div v-if="meta && meta.provider" class="result-footer">
        <span>Входных токенов: {{ formatNumber(meta.inputTokens) }}</span>
        <span>Провайдер: {{ meta.provider }}</span>
      </div>
    </div>

    <div v-else class="empty-state" data-testid="empty-summary-state">
      <div class="empty-state__icon" aria-hidden="true">✦</div>
      <p class="empty-state__title">Здесь появится краткое резюме</p>
      <p class="empty-state__desc">
        После отправки текста встречи здесь будет сформирован сжатый итог обсуждения и ключевые договорённости.
      </p>
    </div>
  </section>

  <!-- Плашка 3: Список задач -->
  <section class="card panel-card" aria-labelledby="tasks-window-heading">
    <div class="card__header">
      <h2 id="tasks-window-heading" class="card__title">Список задач</h2>
      <div
        v-if="result && !isLoading && result.tasks.length > 0"
        class="card__header-actions"
      >
        <span class="limit-card__tag">
          {{ result.tasks.length }}
        </span>
        <button
          type="button"
          class="btn btn--ghost btn--sm"
          :class="{ 'btn--copied': tasksCopied }"
          data-testid="copy-tasks-button"
          @click="copyTasks"
        >
          {{ tasksCopied ? 'Скопировано ✓' : 'Копировать' }}
        </button>
      </div>
    </div>

    <LoadingState v-if="isLoading" />

    <div v-else-if="result" data-testid="tasks-content">
      <TasksSection :tasks="result.tasks" />
    </div>

    <div v-else class="empty-state" data-testid="empty-tasks-state">
      <div class="empty-state__icon" aria-hidden="true">✓</div>
      <p class="empty-state__title">Здесь появится список задач</p>
      <p class="empty-state__desc">
        Задачи будут аккуратно структурированы с указанием ответственных и сроков, если они назывались на встрече.
      </p>
    </div>
  </section>
</template>