<script setup lang="ts">
defineProps<{
  agreements: string[]
}>()
</script>

<template>
  <section v-if="agreements.length > 0" aria-labelledby="agreements-heading">
    <h3 id="agreements-heading" class="result-section__heading">
      <span>Ключевые договорённости</span>
    </h3>
    <ul class="agreements-list" data-testid="agreements-list">
      <li v-for="(item, index) in agreements" :key="index">{{ item }}</li>
    </ul>
  </section>
</template>
