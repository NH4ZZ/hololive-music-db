<script setup lang="ts">
import type { KtvVersionItem } from "./useKtvVersions";

defineProps<{ item: KtvVersionItem }>();
</script>

<template>
  <a
    class="ktv-modal-go-btn"
    :href="item.url"
    target="_blank"
    rel="noopener noreferrer"
    :aria-label="`前往 B 站观看 ${item.video.title}`"
    @click.stop
  >
    <span>去 B 站</span>
    <svg class="ui-ico" viewBox="0 0 14 14" width="12" height="12" fill="none" aria-hidden="true">
      <path d="M5.5 3H11v5.5M11 3L4 10" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" />
    </svg>
  </a>
</template>
