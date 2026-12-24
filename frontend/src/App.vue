<script setup lang="ts">
import { onBeforeUnmount, onMounted, watch } from 'vue'
import AppHeader from '@/components/layout/AppHeader.vue'
import LimitsBar from '@/components/limits/LimitsBar.vue'
import TranscriptForm from '@/components/input/TranscriptForm.vue'
import ResultsPanel from '@/components/results/ResultsPanel.vue'
import HistoryDrawer from '@/components/history/HistoryDrawer.vue'
import SettingsModal from '@/components/modals/SettingsModal.vue'
import { useHistory } from '@/composables/useHistory'
import { useLimits } from '@/composables/useLimits'
import { useMeetingAnalysis } from '@/composables/useMeetingAnalysis'
import { useSettings } from '@/composables/useSettings'
import type { HistoryItem, UserSettingsUpdatePayload } from '@/types/meeting'
import { downloadMarkdownFile } from '@/utils/exportMeeting'

const limitsState = useLimits()
const historyState = useHistory()
const settingsState = useSettings(() => {
  limitsState.refreshLimits()
})

async function onSaveSettings(payload: UserSettingsUpdatePayload) {
  const ok = await settingsState.save(payload)
  if (ok) {
    settingsState.close()
  }
}

async function onResetSettings() {
  await settingsState.resetToDemo()
}

const analysis = useMeetingAnalysis({
  getCurrentTokens: () => limitsState.currentTokens.value,
  getMaxTokens: () => limitsState.maxTokens.value,
  onLimitsUpdated: (snapshot) => limitsState.applyLimits(snapshot),
  onHistoryChanged: () => historyState.refreshHistory(),
})

function onDownloadMarkdown() {
  if (!analysis.result.value) return
  downloadMarkdownFile(analysis.result.value)
}

function onSelectHistoryItem(item: HistoryItem) {
  analysis.applyHistoryEntry({
    text: item.text,
    analysis: item.analysis,
    inputTokens: item.input_tokens,
    provider: item.provider,
    model: item.model,
    errorMessage: item.error_message,
  })
}

let activeJobPollTimer: ReturnType<typeof setInterval> | null = null

function stopActiveJobPolling() {
  if (activeJobPollTimer !== null) {
    clearInterval(activeJobPollTimer)
    activeJobPollTimer = null
  }
}

async function finishRecoveredJob(jobText: string) {
  stopActiveJobPolling()
  await historyState.refreshHistory()
  analysis.isLoading.value = false

  const matched =
    historyState.items.value.find((entry) => entry.text.trim() === jobText.trim()) ??
    historyState.items.value[0]

  if (matched) {
    onSelectHistoryItem(matched)
  }
}

function startActiveJobPolling(jobText: string) {
  if (activeJobPollTimer !== null) {
    return
  }

  if (!analysis.transcript.value.trim()) {
    analysis.transcript.value = jobText
  }
  analysis.isLoading.value = true

  activeJobPollTimer = setInterval(async () => {
    await limitsState.refreshLimits()
    if (limitsState.limitsError.value || !limitsState.limits.value) {
      return
    }
    if (!limitsState.limits.value.active_job) {
      await finishRecoveredJob(jobText)
    }
  }, 2000)
}

watch(analysis.transcript, (newText) => {
  analysis.clearValidationError()
  limitsState.updateTokensForText(newText)
})

onMounted(async () => {
  // Последовательно, чтобы первый запрос гарантированно выдал cookie до запроса истории
  await limitsState.refreshLimits()
  await Promise.all([historyState.refreshHistory(), settingsState.refreshSettings()])
  const runningJob = limitsState.limits.value?.active_job
  if (runningJob) {
    startActiveJobPolling(runningJob.text)
  }
})

onBeforeUnmount(() => {
  stopActiveJobPolling()
})
</script>

<template>
  <div class="app-shell">
    <AppHeader
      :history-count="historyState.items.value.length"
      :is-history-open="historyState.isOpen.value"
      :using-custom-key="Boolean(settingsState.settings.value?.using_custom_key)"
      @toggle-history="historyState.toggle"
      @open-settings="settingsState.open"
    />

    <main class="main-content">
      <div class="container--fluid">
        <div class="hero">
          <h1 class="hero__title">Превратите расшифровку встречи в понятный итог</h1>
          <p class="hero__desc">
            Вставьте текст разговора — сервис сформирует краткое резюме и выделит список задач.
          </p>
        </div>

        <LimitsBar
          :limits="limitsState.limits.value"
          :current-tokens="limitsState.currentTokens.value"
          :max-tokens="limitsState.maxTokens.value"
          :is-token-exact="limitsState.isTokenExact.value"
          :is-counting-tokens="limitsState.isCountingTokens.value"
          :limits-error="limitsState.limitsError.value"
        />

        <div class="workspace-grid">
          <TranscriptForm
            v-model="analysis.transcript.value"
            :is-loading="analysis.isLoading.value"
            :has-result="Boolean(analysis.result.value)"
            :validation-error="analysis.validationError.value"
            :server-error="analysis.serverError.value"
            :current-tokens="limitsState.currentTokens.value"
            :max-tokens="limitsState.maxTokens.value"
            @submit="analysis.submit"
            @clear="analysis.resetAll"
            @download="onDownloadMarkdown"
          />

          <ResultsPanel
            :result="analysis.result.value"
            :is-loading="analysis.isLoading.value"
            :meta="analysis.meta.value"
          />
        </div>
      </div>
    </main>

    <footer class="app-footer">
      <div class="container--fluid app-footer__inner">
        <span>&copy; Doctorgth</span>
        <a
          href="https://github.com/Doctorgth"
          target="_blank"
          rel="noopener noreferrer"
          class="footer-github"
          aria-label="GitHub профиль Doctorgth"
        >
          <svg
            class="footer-github__icon"
            viewBox="0 0 24 24"
            width="20"
            height="20"
            fill="currentColor"
            aria-hidden="true"
          >
            <path
              d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.53 1.032 1.53 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z"
            />
          </svg>
          <span>GitHub</span>
        </a>
      </div>
    </footer>

    <HistoryDrawer
      :open="historyState.isOpen.value"
      :items="historyState.items.value"
      :is-loading="historyState.isLoading.value"
      :error="historyState.error.value"
      @close="historyState.close"
      @select="onSelectHistoryItem"
      @delete-item="historyState.removeItem"
      @clear-all="historyState.clearAll"
    />

    <SettingsModal
      :open="settingsState.isOpen.value"
      :settings="settingsState.settings.value"
      :is-saving="settingsState.isSaving.value"
      :error="settingsState.error.value"
      @close="settingsState.close"
      @save="onSaveSettings"
      @reset="onResetSettings"
    />
  </div>
</template>