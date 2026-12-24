<script setup lang="ts">
import { ref, watch } from 'vue'
import type {
  LLMProviderType,
  UserSettingsResponse,
  UserSettingsUpdatePayload,
} from '@/types/meeting'

const props = defineProps<{
  open: boolean
  settings: UserSettingsResponse | null
  isSaving: boolean
  error: string | null
}>()

const emit = defineEmits<{
  close: []
  save: [payload: UserSettingsUpdatePayload]
  reset: []
}>()

const provider = ref<LLMProviderType>('gemini')
const apiKey = ref('')
const showApiKey = ref(false)
const model = ref('')
const baseUrl = ref('')
const proxyTarget = ref('')

function syncFromProps() {
  provider.value = props.settings?.provider ?? 'gemini'
  apiKey.value = ''
  showApiKey.value = false
  model.value = props.settings?.model ?? ''
  baseUrl.value = props.settings?.base_url ?? ''
  proxyTarget.value = props.settings?.proxy_target ?? ''
}

watch(
  () => [props.open, props.settings] as const,
  ([isOpen]) => {
    if (isOpen) {
      syncFromProps()
    }
  },
  { immediate: true },
)

function onSubmit() {
  emit('save', {
    provider: provider.value,
    api_key: apiKey.value.trim() ? apiKey.value.trim() : null,
    model: model.value.trim() || null,
    base_url: baseUrl.value.trim() || null,
    proxy_target: proxyTarget.value.trim() || null,
  })
}
</script>

<template>
  <div
    v-if="open"
    class="modal-backdrop"
    role="dialog"
    aria-modal="true"
    aria-label="Настройки API и провайдера"
    data-testid="settings-modal"
    @click.self="emit('close')"
  >
    <div class="modal-card modal-card--md">
      <div class="modal-card__header">
        <div>
          <h3 class="modal-card__title">Настройки модели</h3>
          <p class="modal-card__subtitle">
            Сохраняются на сервере только для вашего браузера.
          </p>
        </div>
        <button
          type="button"
          class="icon-btn"
          aria-label="Закрыть настройки"
          data-testid="settings-close-button"
          @click="emit('close')"
        >
          ×
        </button>
      </div>

      <div class="settings-hint">
        Вы можете протестировать сервис на <strong>своём API-ключе и модели</strong>
        (Gemini, OpenAI, DeepSeek или любой OpenAI-совместимый сервер).
        При использовании собственного ключа запросы <strong>не расходуют</strong> демонстрационные лимиты.
        По умолчанию используется демонстрационная модель
        <strong>{{ settings?.demo_model || 'gemini-3.5-flash-lite' }}</strong>.
      </div>

      <form class="settings-form" @submit.prevent="onSubmit">
        <label class="settings-field">
          <span class="settings-field__label">Тип провайдера</span>
          <select
            v-model="provider"
            class="settings-input"
            data-testid="settings-provider-select"
          >
            <option value="gemini">Gemini</option>
            <option value="openai">OpenAI-совместимый (OpenAI / DeepSeek / Ollama)</option>
          </select>
        </label>

        <label class="settings-field">
          <span class="settings-field__label">
            API-ключ
            <span v-if="settings?.has_custom_api_key" class="limit-card__tag">
              Сохранён: {{ settings.api_key_masked }}
            </span>
          </span>
          <div class="password-input-wrap">
            <input
              v-model="apiKey"
              :type="showApiKey ? 'text' : 'password'"
              class="settings-input"
              autocomplete="off"
              :placeholder="
                settings?.has_custom_api_key
                  ? 'Оставьте пустым, чтобы сохранить текущий ключ'
                  : 'Вставьте ваш API-ключ'
              "
              data-testid="settings-apikey-input"
            />
            <button
              type="button"
              class="btn btn--ghost btn--sm"
              @click="showApiKey = !showApiKey"
            >
              {{ showApiKey ? 'Скрыть' : 'Показать' }}
            </button>
          </div>
        </label>

        <label class="settings-field">
          <span class="settings-field__label">Модель (необязательно)</span>
          <input
            v-model="model"
            type="text"
            class="settings-input"
            :placeholder="
              provider === 'gemini'
                ? 'gemini-3.5-flash-lite'
                : 'gpt-4o-mini / deepseek-chat'
            "
            data-testid="settings-model-input"
          />
        </label>

        <label class="settings-field">
          <span class="settings-field__label">URL провайдера (необязательно)</span>
          <input
            v-model="baseUrl"
            type="text"
            class="settings-input"
            :placeholder="
              provider === 'gemini'
                ? 'https://generativelanguage.googleapis.com/v1beta'
                : 'https://api.openai.com/v1'
            "
            data-testid="settings-baseurl-input"
          />
        </label>

        <label class="settings-field">
          <span class="settings-field__label">Target IP / Прокси (необязательно)</span>
          <input
            v-model="proxyTarget"
            type="text"
            class="settings-input"
            placeholder="Например: 123.45.67.89:8080"
            data-testid="settings-proxy-input"
          />
        </label>

        <p v-if="error" class="field-error" style="margin-top: 0" data-testid="settings-error">
          {{ error }}
        </p>

        <div class="settings-actions">
          <button
            v-if="settings?.using_custom_key"
            type="button"
            class="btn btn--danger-outline btn--sm"
            :disabled="isSaving"
            data-testid="settings-reset-button"
            @click="emit('reset')"
          >
            Удалить свой ключ (демо)
          </button>
          <span v-else></span>

          <div class="btn-group">
            <button
              type="button"
              class="btn btn--ghost"
              :disabled="isSaving"
              @click="emit('close')"
            >
              Отмена
            </button>
            <button
              type="submit"
              class="btn btn--primary"
              :disabled="isSaving"
              data-testid="settings-save-button"
            >
              {{ isSaving ? 'Сохраняем…' : 'Сохранить' }}
            </button>
          </div>
        </div>
      </form>
    </div>
  </div>
</template>
