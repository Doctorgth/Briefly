<template>
  <div class="loading-state" role="status" aria-live="polite" data-testid="loading-state">
    <div class="loading-state__header">
      <span class="loading-state__spinner" aria-hidden="true" />
      <span>Анализируем расшифровку и выделяем задачи…</span>
    </div>
    <div class="skeleton-box" />
    <div class="skeleton-line" style="width: 45%" />
    <div class="skeleton-box" style="height: 52px" />
    <div class="skeleton-box" style="height: 52px" />
    <div class="skeleton-line" style="width: 68%" />
  </div>
</template>
