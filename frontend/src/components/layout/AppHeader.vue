<script setup lang="ts">
defineProps<{
  historyCount: number
  isHistoryOpen: boolean
  usingCustomKey?: boolean
}>()

const emit = defineEmits<{
  toggleHistory: []
  openSettings: []
}>()
</script>

<template>
  <header class="app-header">
    <div class="container--fluid app-header__inner">
      <div class="brand">
        <div class="brand__logo" aria-hidden="true">B</div>
        <div>
          <p class="brand__title">Briefly</p>
          <p class="brand__subtitle">Резюме встреч и список задач</p>
        </div>
      </div>

      <div class="header-actions">
        <button
          type="button"
          class="btn btn--ghost history-toggle-btn"
          :class="{ 'history-toggle-btn--active': usingCustomKey }"
          aria-label="Настройки API и модели"
          title="Настройки API-ключа и провайдера"
          data-testid="open-settings-button"
          @click="emit('openSettings')"
        >
          <svg
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
            stroke-linecap="round"
            stroke-linejoin="round"
            aria-hidden="true"
          >
            <circle cx="12" cy="12" r="3" />
            <path
              d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h.09a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.09a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"
            />
          </svg>
          <span class="settings-btn-text">{{ usingCustomKey ? 'Свой ключ' : 'Настройки' }}</span>
        </button>

        <button
          type="button"
          class="btn btn--ghost history-toggle-btn"
          :class="{ 'history-toggle-btn--active': isHistoryOpen }"
          data-testid="toggle-history-button"
          @click="emit('toggleHistory')"
        >
          <svg
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
            stroke-linecap="round"
            stroke-linejoin="round"
            aria-hidden="true"
          >
            <path d="M3 12a9 9 0 1 0 3-6.7L3 8" />
            <path d="M3 3v5h5" />
            <path d="M12 7v5l3 2" />
          </svg>
          <span>История</span>
          <span v-if="historyCount > 0" class="history-count-badge">{{ historyCount }}</span>
        </button>
      </div>
    </div>
  </header>
</template>