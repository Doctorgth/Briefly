<script setup lang="ts">
import type { TaskItem } from '@/types/meeting'

defineProps<{
  tasks: TaskItem[]
}>()
</script>

<template>
  <section aria-labelledby="tasks-heading" data-testid="tasks-section">
    <div v-if="tasks.length === 0" class="empty-tasks" data-testid="empty-tasks-message">
      На встрече не обсуждали конкретные задачи.
    </div>

    <ul v-else class="task-list" data-testid="tasks-list">
      <li
        v-for="(task, index) in tasks"
        :key="task.title + '-' + index"
        class="task-item"
      >
        <p class="task-item__title">{{ task.title }}</p>
        <div v-if="task.assignee || task.deadline" class="task-item__meta">
          <span v-if="task.assignee" class="meta-pill meta-pill--assignee">
            Ответственный: {{ task.assignee }}
          </span>
          <span v-if="task.deadline" class="meta-pill meta-pill--deadline">
            Срок: {{ task.deadline }}
          </span>
        </div>
      </li>
    </ul>
  </section>
</template>