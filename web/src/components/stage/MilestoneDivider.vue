<script setup lang="ts">
import type { PlaybackMilestone } from "@/domain/stage";

defineProps<{
  milestone: PlaybackMilestone;
}>();
</script>

<template>
  <div class="vb-milestone" :class="milestone.tier">
    <span class="vb-milestone-tick" aria-hidden="true" />
    <span class="vb-milestone-code">{{ milestone.code }}</span>
    <span class="vb-milestone-label">{{ milestone.label }}</span>
    <span class="vb-milestone-line" aria-hidden="true" />
  </div>
</template>
