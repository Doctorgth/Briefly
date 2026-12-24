<script setup lang="ts">
defineProps<{
  summary: string
}>()
</script>

<template>
  <section aria-label="Резюме встречи" data-testid="summary-section">
    <p class="summary-box">{{ summary }}</p>
  </section>
</template>