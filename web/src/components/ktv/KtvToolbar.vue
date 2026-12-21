<script setup lang="ts">
import { ref, watch } from "vue";
import { useDebouncedInput } from "@/composables/useDebouncedInput";
import { formatCompactViews } from "@/domain/format";
import type { KtvSortKey } from "@/domain/ktv/filter";
import { useCatalogStore } from "@/stores/catalog";
import { useKtvStore } from "@/stores/ktv";
import { useModerationStore } from "@/stores/moderation";

const catalog = useCatalogStore();
const moderation = useModerationStore();
const ktv = useKtvStore();

const localSearch = ref(ktv.search);

watch(
  () => ktv.search,
  (val) => {
    if (localSearch.value !== val) {
      localSearch.value = val;
    }
  }
);

const { onInput, onCompositionStart, onCompositionEnd } = useDebouncedInput((val) => {
  ktv.search = val;
});

function handleInput(e: Event): void {
  localSearch.value = (e.target as HTMLInputElement | null)?.value ?? "";
  onInput(e);
}

function handleCompositionEnd(e: Event): void {
  localSearch.value = (e.target as HTMLInputElement | null)?.value ?? "";
  onCompositionEnd(e);
}

function handleSortChange(e: Event): void {
  const val = (e.target as HTMLSelectElement | null)?.value;
  if (val === "date_desc" || val === "views_desc" || val === "date_asc") {
    ktv.sort = val as KtvSortKey;
  }
}
</script>

<template>
  <div class="toolbar">
    <div class="search-wrap">
      <svg class="search-ico" viewBox="0 0 18 18" width="16" height="16" fill="none" aria-hidden="true">
        <circle cx="8" cy="8" r="5.5" stroke="currentColor" stroke-width="1.7" />
        <path d="M12.2 12.2L15.8 15.8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
      </svg>
      <input
        id="ktvSearch"
        type="search"
        :value="localSearch"
        placeholder="搜 KTV 歌名、成员或 UP 主"
        autocomplete="off"
        @input="handleInput"
        @compositionstart="onCompositionStart"
        @compositionend="handleCompositionEnd"
      />
    </div>

    <div class="toolbar-right">
      <span id="ktvSummary" class="inline-count">{{ ktv.summaryText }}</span>
      <span id="ktvStatsMeta" class="sr-only">
        <span>收录 UP 主 <strong>{{ catalog.ktv.uploaders.length }}</strong></span>
        <span>KTV 字幕作品 <strong>{{ moderation.visibleKtvVideos.length.toLocaleString() }}</strong></span>
        <span>累计播放 <strong>{{ formatCompactViews(ktv.totalVisibleViews) }}</strong></span>
        <span v-if="moderation.pendingKtvCount > 0">待核验 <strong>{{ moderation.pendingKtvCount.toLocaleString() }}</strong></span>
      </span>
      <select
        id="ktvSortFilter"
        class="sort-select"
        aria-label="KTV视频排序方式"
        :value="ktv.sort"
        @change="handleSortChange"
      >
        <option value="date_desc">最新发布</option>
        <option value="views_desc">最多播放</option>
        <option value="date_asc">最早发布</option>
      </select>
    </div>
  </div>
</template>
