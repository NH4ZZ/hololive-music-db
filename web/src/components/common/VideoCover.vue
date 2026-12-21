<script setup lang="ts">
import { ref } from "vue";

defineProps<{ src: string; alt: string; loading?: "lazy" | "eager" }>();
const failed = ref("");
</script>

<template>
  <img
    v-if="src && failed !== src"
    :key="src"
    :src="src"
    :alt="alt"
    :loading="loading ?? 'lazy'"
    referrerpolicy="no-referrer"
    @error="failed = src"
  />
  <span
    v-else
    class="cover-unavailable"
    :role="alt ? 'img' : undefined"
    :aria-label="alt || undefined"
    :aria-hidden="alt ? undefined : true"
  >
    <svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">
      <path d="M12 23V8l14-3v15M12 12l14-3" stroke-linejoin="round" />
      <ellipse cx="8" cy="23" rx="4" ry="3" />
      <ellipse cx="22" cy="20" rx="4" ry="3" />
    </svg>
  </span>
</template>

<style scoped>
.cover-unavailable {
  display: grid;
  place-items: center;
  width: 100%;
  height: 100%;
  aspect-ratio: 16 / 9;
  color: var(--ink-3);
  background: var(--surface-2);
}

svg {
  width: min(18%, 48px);
  opacity: 0.65;
}
</style>
