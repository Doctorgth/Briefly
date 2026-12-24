<script setup lang="ts">
defineProps<{
  open: boolean
  title: string
  message: string
  confirmText?: string
  cancelText?: string
}>()

const emit = defineEmits<{
  confirm: []
  cancel: []
}>()
</script>

<template>
  <div
    v-if="open"
    class="modal-backdrop"
    role="dialog"
    aria-modal="true"
    :aria-label="title"
    data-testid="confirm-modal"
    @click.self="emit('cancel')"
  >
    <div class="modal-card modal-card--sm">
      <div class="modal-card__header">
        <h3 class="modal-card__title">{{ title }}</h3>
        <button
          type="button"
          class="icon-btn"
          aria-label="Закрыть"
          @click="emit('cancel')"
        >
          ×
        </button>
      </div>
      <p class="modal-card__body">{{ message }}</p>
      <div class="modal-card__actions">
        <button
          type="button"
          class="btn btn--ghost"
          data-testid="confirm-cancel-button"
          @click="emit('cancel')"
        >
          {{ cancelText || 'Отмена' }}
        </button>
        <button
          type="button"
          class="btn btn--danger"
          data-testid="confirm-accept-button"
          @click="emit('confirm')"
        >
          {{ confirmText || 'Удалить' }}
        </button>
      </div>
    </div>
  </div>
</template>
