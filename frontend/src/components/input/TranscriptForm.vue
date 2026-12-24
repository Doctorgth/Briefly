<script setup lang="ts">
import { computed, ref } from 'vue'
import ErrorBanner from '@/components/feedback/ErrorBanner.vue'
import ExamplesModal from '@/components/modals/ExamplesModal.vue'
import { formatNumber } from '@/utils/formatters'

const props = defineProps<{
  modelValue: string
  isLoading: boolean
  hasResult: boolean
  validationError: string | null
  serverError: string | null
  currentTokens: number
  maxTokens: number
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string]
  submit: []
  clear: []
  download: []
}>()

const isExamplesOpen = ref(false)
const charCount = computed(() => props.modelValue.length)

function onInput(event: Event) {
  const target = event.target as HTMLTextAreaElement
  emit('update:modelValue', target.value)
}

function onSelectExample(text: string) {
  emit('update:modelValue', text)
}

function onSubmit() {
  emit('submit')
}
</script>

<template>
  <section class="card" aria-labelledby="input-heading">
    <div class="card__header">
      <h2 id="input-heading" class="card__title">Текст встречи</h2>
      <div class="btn-group">
        <button
          type="button"
          class="btn btn--ghost"
          :disabled="isLoading"
          data-testid="open-examples-button"
          @click="isExamplesOpen = true"
        >
          Открыть примеры
        </button>
        <button
          v-if="modelValue.length > 0"
          type="button"
          class="btn btn--ghost"
          :disabled="isLoading"
          data-testid="clear-button"
          @click="emit('clear')"
        >
          Очистить
        </button>
      </div>
    </div>

    <form novalidate @submit.prevent="onSubmit">
      <textarea
        id="transcript-input"
        class="transcript-textarea"
        :class="{ 'transcript-textarea--invalid': Boolean(validationError) }"
        :value="modelValue"
        :disabled="isLoading"
        placeholder="Вставьте расшифровку разговора или откройте готовые примеры…"
        aria-label="Текст расшифровки встречи"
        data-testid="transcript-input"
        @input="onInput"
      ></textarea>

      <p
        v-if="validationError"
        class="field-error"
        role="alert"
        data-testid="validation-error"
      >
        {{ validationError }}
      </p>

      <div class="form-meta">
        <span>Символов: {{ formatNumber(charCount) }}</span>
        <span>
          Токенов: {{ formatNumber(currentTokens) }} / {{ formatNumber(maxTokens) }}
        </span>
      </div>

      <div class="form-actions form-actions--end">
        <button
          type="button"
          class="btn btn--ghost btn--download"
          :disabled="!hasResult || isLoading"
          title="Скачать итоги встречи в формате Markdown (.md)"
          data-testid="download-markdown-button"
          @click="emit('download')"
        >
          Скачать резюме
        </button>
        <button
          type="submit"
          class="btn btn--primary"
          :disabled="isLoading"
          data-testid="submit-button"
        >
          <span v-if="isLoading" class="spinner" aria-hidden="true"></span>
          <span>{{ isLoading ? 'Обрабатываем…' : 'Сформировать резюме' }}</span>
        </button>
      </div>
    </form>

    <ErrorBanner
      v-if="serverError"
      :message="serverError"
      :can-retry="true"
      :disabled="isLoading"
      @retry="onSubmit"
    />

    <ExamplesModal
      :open="isExamplesOpen"
      @close="isExamplesOpen = false"
      @select="onSelectExample"
    />
  </section>
</template>