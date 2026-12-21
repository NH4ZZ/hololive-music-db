<script setup lang="ts">
import { computed } from "vue";
import { getSongVersionKind } from "@/domain/ranking/collapse";
import type { Song } from "@/types";

const props = withDefaults(
  defineProps<{
    song: Song;
    showMv?: boolean;
  }>(),
  {
    showMv: false,
  }
);

const kind = computed(() => getSongVersionKind(props.song));
</script>

<template>
  <span v-if="kind === 'topic'" class="badge badge-ver-topic" title="YouTube Topic 自动发行音频">
    Topic
  </span>
  <span v-else-if="kind === 'live'" class="badge badge-ver-live" title="Live / 现场演出版本">
    Live
  </span>
  <span v-else-if="kind === 'short'" class="badge badge-ver-short" title="短版 / Shorts">
    Short
  </span>
  <span v-else-if="showMv" class="badge badge-ver-mv">正式 MV</span>
</template>
