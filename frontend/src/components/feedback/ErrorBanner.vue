<script setup lang="ts">
import { ref } from 'vue'

defineProps<{
  message: string
  canRetry: boolean
  disabled?: boolean
}>()

const emit = defineEmits<{
  retry: []
}>()

const showTooltip = ref(false)
</script>

<template>
  <div class="error-banner" role="alert" data-testid="error-banner">
    <div class="error-banner__header-wrap">
      <p class="error-banner__title">Не удалось обработать встречу</p>

      <span
        class="tooltip-wrap"
        @mouseenter="showTooltip = true"
        @mouseleave="showTooltip = false"
      >
        <button
          type="button"
          class="hint-icon hint-icon--error"
          aria-label="Подробнее о причине ошибки"
          data-testid="error-details-hint"
          @focus="showTooltip = true"
          @blur="showTooltip = false"
          @click.stop="showTooltip = !showTooltip"
        >
          ?
        </button>

        <span
          v-if="showTooltip"
          class="tooltip-bubble tooltip-bubble--error"
          role="tooltip"
          data-testid="error-details-tooltip"
        >
          {{ message }}
        </span>
      </span>
    </div>

    <button
      v-if="canRetry"
      type="button"
      class="btn btn--danger-outline btn--sm"
      :disabled="disabled"
      data-testid="retry-button"
      @click="emit('retry')"
    >
      Повторить
    </button>
  </div>
</template>