<script setup lang="ts">
import { computed } from "vue";
import VideoCover from "@/components/common/VideoCover.vue";
import { useKtvStore } from "@/stores/ktv";
import KtvVersionLabels from "./KtvVersionLabels.vue";
import KtvVersionSource from "./KtvVersionSource.vue";
import type { KtvVersionItem } from "./useKtvVersions";

const props = defineProps<{ item: KtvVersionItem; items?: readonly KtvVersionItem[] }>();
const ktv = useKtvStore();

const covers = computed(() => {
  const unique = new Map<string, KtvVersionItem>();
  for (const entry of props.items ?? []) {
    if (entry.cover && !unique.has(entry.cover)) unique.set(entry.cover, entry);
  }
  return unique.size === 2 || unique.size === 3 ? [...unique.values()] : [];
});
</script>

<template>
  <a
    :id="items ? 'ktvPreviewLink' : undefined"
    :class="items ? 'ktv-preview-stage' : 'ktv-single-poster'"
    :href="item.url"
    target="_blank"
    rel="noopener noreferrer"
    :aria-label="`前往 B 站观看 ${item.video.title}`"
  >
    <VideoCover
      :id="items ? 'ktvPreviewImg' : undefined"
      :src="item.cover"
      :alt="item.video.title"
      loading="eager"
    />
    <span
      v-if="items || item.dur"
      :id="items ? 'ktvPreviewDur' : undefined"
      class="ktv-poster-dur"
      :class="{ hidden: !item.dur }"
    >
      {{ item.dur }}
    </span>
    <span class="ktv-poster-jump">
      <svg class="ui-ico" viewBox="0 0 16 16" width="14" height="14" fill="currentColor" aria-hidden="true">
        <path d="M4.5 3.2L13 8l-8.5 4.8V3.2z" />
      </svg>
      <span>去 B 站</span>
    </span>
  </a>

  <div v-if="covers.length" class="ktv-preview-thumbs" role="group" aria-label="切换预览封面">
    <button
      v-for="(entry, idx) in covers"
      :key="entry.video.bvid"
      type="button"
      class="ktv-preview-thumb-btn"
      :class="{ active: entry.cover === item.cover }"
      :aria-pressed="entry.cover === item.cover"
      :data-ktv-preview-bvid="entry.video.bvid"
      :data-ktv-preview-cover="entry.cover"
      :title="`预览封面 ${idx + 1}（${entry.upName}）`"
      @mouseenter="ktv.setVersionModalPreviewBvid(entry.video.bvid)"
      @click="ktv.setVersionModalPreviewBvid(entry.video.bvid)"
    >
      <VideoCover :src="entry.cover" alt="" />
    </button>
  </div>

  <div v-if="items" id="ktvPreviewCaption" class="ktv-preview-caption">
    <KtvVersionLabels :item="item" preview />
    <div class="ktv-preview-title" :title="item.video.title">{{ item.video.title }}</div>
    <div class="ktv-preview-meta">
      <KtvVersionSource :item="item" placement="preview" />
    </div>
  </div>
</template>
