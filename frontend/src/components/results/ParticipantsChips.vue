<script setup lang="ts">
import type { ParticipantItem } from '@/types/meeting'

defineProps<{
  participants: ParticipantItem[]
}>()
</script>

<template>
  <section v-if="participants.length > 0" aria-labelledby="participants-heading">
    <h3 id="participants-heading" class="result-section__heading">
      <span>Участники</span>
    </h3>
    <div class="chips" data-testid="participants-list">
      <span v-for="(person, index) in participants" :key="person.name + '-' + index" class="chip">
        <strong>{{ person.name }}</strong>
        <template v-if="person.role"> · {{ person.role }}</template>
      </span>
    </div>
  </section>
</template>
