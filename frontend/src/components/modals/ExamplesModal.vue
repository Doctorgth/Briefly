<script setup lang="ts">
import { ref } from 'vue'
import { MEETING_EXAMPLES } from '@/config/examples'

defineProps<{
  open: boolean
}>()

const emit = defineEmits<{
  close: []
  select: [text: string]
}>()

const expandedId = ref<string | null>(MEETING_EXAMPLES[0]?.id ?? null)

function toggleExpand(id: string) {
  expandedId.value = expandedId.value === id ? null : id
}

function chooseExample(text: string) {
  emit('select', text)
  emit('close')
}
</script>

<template>
  <div
    v-if="open"
    class="modal-backdrop"
    role="dialog"
    aria-modal="true"
    aria-label="Примеры расшифровок встреч"
    data-testid="examples-modal"
    @click.self="emit('close')"
  >
    <div class="modal-card modal-card--lg">
      <div class="modal-card__header">
        <div>
          <h3 class="modal-card__title">Примеры расшифровок</h3>
          <p class="modal-card__subtitle">
            Нажмите на пример, чтобы раскрыть и прочитать, или сразу вставьте его в поле.
          </p>
        </div>
        <button
          type="button"
          class="icon-btn"
          aria-label="Закрыть"
          data-testid="examples-close-button"
          @click="emit('close')"
        >
          ×
        </button>
      </div>

      <div class="examples-list">
        <article
          v-for="example in MEETING_EXAMPLES"
          :key="example.id"
          class="example-item"
          :class="{ 'example-item--open': expandedId === example.id }"
          :data-testid="'example-item-' + example.id"
        >
          <div
            class="example-item__header"
            role="button"
            tabindex="0"
            :aria-expanded="expandedId === example.id"
            @click="toggleExpand(example.id)"
            @keydown.enter.prevent="toggleExpand(example.id)"
            @keydown.space.prevent="toggleExpand(example.id)"
          >
            <div class="example-item__info">
              <div class="example-item__title-row">
                <span class="example-item__title">{{ example.title }}</span>
                <span class="limit-card__tag">{{ example.tag }}</span>
              </div>
              <p class="example-item__subtitle">{{ example.subtitle }}</p>
            </div>

            <div class="example-item__controls">
              <button
                type="button"
                class="btn btn--primary btn--sm"
                :data-testid="'use-example-' + example.id"
                @click.stop="chooseExample(example.text)"
              >
                Вставить
              </button>
              <span class="example-item__chevron" aria-hidden="true">
                {{ expandedId === example.id ? '▲' : '▼' }}
              </span>
            </div>
          </div>

          <div
            v-if="expandedId === example.id"
            class="example-item__content"
            :data-testid="'example-text-' + example.id"
          >
            <p class="example-item__text">{{ example.text }}</p>
          </div>
        </article>
      </div>
    </div>
  </div>
</template>
