<script setup lang="ts">
import { ref } from 'vue'
import ConfirmModal from '@/components/modals/ConfirmModal.vue'
import type { HistoryItem } from '@/types/meeting'

defineProps<{
  open: boolean
  items: HistoryItem[]
  isLoading: boolean
  error: string | null
}>()

const emit = defineEmits<{
  close: []
  select: [item: HistoryItem]
  deleteItem: [itemId: string]
  clearAll: []
}>()

const pendingDeleteId = ref<string | null>(null)
const pendingClearAll = ref(false)
const expandedItemId = ref<string | null>(null)

function formatTimestamp(iso: string): string {
  try {
    const date = new Date(iso)
    return date.toLocaleString('ru-RU', {
      day: '2-digit',
      month: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return iso
  }
}

function previewText(text: string): string {
  if (text.length <= 120) return text
  return text.slice(0, 120) + '…'
}

function toggleExpand(itemId: string) {
  expandedItemId.value = expandedItemId.value === itemId ? null : itemId
}

function askDelete(itemId: string) {
  pendingDeleteId.value = itemId
}

function confirmDelete() {
  if (pendingDeleteId.value) {
    emit('deleteItem', pendingDeleteId.value)
  }
  pendingDeleteId.value = null
}

function askClearAll() {
  pendingClearAll.value = true
}

function confirmClearAll() {
  emit('clearAll')
  pendingClearAll.value = false
}

function handleSelect(item: HistoryItem) {
  emit('select', item)
  emit('close')
}
</script>

<template>
  <div v-if="open" class="drawer-backdrop" @click="emit('close')"></div>

  <aside
    class="history-drawer"
    :class="{ 'history-drawer--open': open }"
    aria-label="История запросов"
    :aria-hidden="!open"
    data-testid="history-drawer"
  >
    <div class="history-drawer__header">
      <div>
        <h2 class="history-drawer__title">История</h2>
        <p class="history-drawer__subtitle">Запросов: {{ items.length }}</p>
      </div>
      <div class="btn-group">
        <button
          type="button"
          class="btn btn--ghost btn--sm"
          :disabled="items.length === 0 || isLoading"
          data-testid="clear-history-button"
          @click="askClearAll"
        >
          Очистить историю
        </button>
        <button
          type="button"
          class="icon-btn"
          aria-label="Закрыть историю"
          data-testid="close-history-button"
          @click="emit('close')"
        >
          ×
        </button>
      </div>
    </div>

    <div class="history-drawer__body">
      <p v-if="error" class="field-error" style="margin-top: 0">{{ error }}</p>

      <div v-if="isLoading && items.length === 0" class="history-empty">
        Загружаем историю…
      </div>

      <div v-else-if="items.length === 0" class="history-empty" data-testid="history-empty">
        История пока пуста. Отправьте текст встречи, и запрос появится здесь.
      </div>

      <ul v-else class="history-list" data-testid="history-list">
        <li
          v-for="item in items"
          :key="item.id"
          class="history-item"
          :class="item.status === 'success' ? 'history-item--success' : 'history-item--error'"
          :data-testid="'history-item-' + item.id"
        >
          <div class="history-item__top">
            <span
              class="status-badge"
              :class="item.status === 'success' ? 'status-badge--success' : 'status-badge--error'"
            >
              {{ item.status === 'success' ? 'Успех' : 'Ошибка' }}
            </span>
            <span class="history-item__time">{{ formatTimestamp(item.created_at) }}</span>
          </div>

          <p
            class="history-item__text"
            role="button"
            tabindex="0"
            @click="toggleExpand(item.id)"
            @keydown.enter.prevent="toggleExpand(item.id)"
          >
            {{ expandedItemId === item.id ? item.text : previewText(item.text) }}
          </p>

          <p
            v-if="item.status === 'error' && item.error_message"
            class="history-item__error"
            data-testid="history-item-error"
          >
            Причина: {{ item.error_message }}
          </p>

          <div class="history-item__actions">
            <button
              type="button"
              class="btn btn--ghost btn--sm"
              :data-testid="'apply-history-' + item.id"
              @click="handleSelect(item)"
            >
              {{ item.status === 'success' ? 'Показать результат' : 'Вставить текст' }}
            </button>
            <button
              type="button"
              class="btn btn--danger-outline btn--sm"
              :data-testid="'delete-history-' + item.id"
              @click="askDelete(item.id)"
            >
              Удалить
            </button>
          </div>
        </li>
      </ul>
    </div>
  </aside>

  <ConfirmModal
    :open="pendingDeleteId !== null"
    title="Удалить запись?"
    message="Запись будет удалена из вашей истории без возможности восстановления."
    confirm-text="Удалить"
    @confirm="confirmDelete"
    @cancel="pendingDeleteId = null"
  />

  <ConfirmModal
    :open="pendingClearAll"
    title="Очистить всю историю?"
    message="Все записи в вашей истории запросов будут удалены без возможности восстановления."
    confirm-text="Очистить всё"
    @confirm="confirmClearAll"
    @cancel="pendingClearAll = false"
  />
</template>
