<script setup lang="ts">
import { computed, ref, watch } from "vue";
import SongRow from "@/components/common/SongRow.vue";
import { useDebouncedInput } from "@/composables/useDebouncedInput";
import type { VersionGroupEntry } from "@/domain/ranking/collapse";
import type { KtvStatusFilter, MemberSubtypeFilter } from "@/domain/ranking/filter";
import type { SongSortKey } from "@/domain/ranking/sort";
import { useCatalogStore } from "@/stores/catalog";
import type { Song } from "@/types";

const catalog = useCatalogStore();

const props = withDefaults(
  defineProps<{
    listId: string;
    countHintId: string;
    searchInputId: string;
    ktvSelectId: string;
    sortSelectId: string;
    searchPlaceholder: string;
    emptyText: string;
    countHint: string;
    subtype: MemberSubtypeFilter;
    search: string;
    ktvFilter: KtvStatusFilter;
    sort: SongSortKey;
    songs: readonly Song[];
    groupMap: ReadonlyMap<string, VersionGroupEntry>;
    hideSelfMemberId?: string;
  }>(),
  {
    hideSelfMemberId: "",
  }
);

const emit = defineEmits<{
  (e: "update:subtype", val: MemberSubtypeFilter): void;
  (e: "update:search", val: string): void;
  (e: "update:ktvFilter", val: KtvStatusFilter): void;
  (e: "update:sort", val: SongSortKey): void;
}>();

const localSearch = ref(props.search);
const queueIds = computed(() => props.songs.map((s) => s.id));
watch(
  () => props.search,
  (v) => {
    if (v !== localSearch.value) localSearch.value = v;
  }
);

const { onInput, onCompositionStart, onCompositionEnd } = useDebouncedInput((val) => {
  emit("update:search", val);
}, 150);

function handleInput(e: Event): void {
  localSearch.value = (e.target as HTMLInputElement | null)?.value ?? "";
  onInput(e);
}

function handleCompositionEnd(e: Event): void {
  localSearch.value = (e.target as HTMLInputElement | null)?.value ?? "";
  onCompositionEnd(e);
}
</script>

<template>
  <div>
    <div class="detail-controls">
      <div class="sub-tabs" role="tablist">
        <button
          type="button"
          class="sub-tab"
          :class="{ active: subtype === 'all' }"
          @click="emit('update:subtype', 'all')"
        >
          全部
        </button>
        <button
          type="button"
          class="sub-tab"
          :class="{ active: subtype === 'original' }"
          @click="emit('update:subtype', 'original')"
        >
          原创
        </button>
        <button
          type="button"
          class="sub-tab"
          :class="{ active: subtype === 'cover' }"
          @click="emit('update:subtype', 'cover')"
        >
          翻唱
        </button>
      </div>

      <div class="detail-right-controls">
        <span :id="countHintId" class="inline-count">{{ countHint }}</span>
        <div class="search-wrap compact-search-wrap">
          <svg class="search-ico" viewBox="0 0 18 18" width="15" height="15" fill="none" aria-hidden="true">
            <circle cx="8" cy="8" r="5.5" stroke="currentColor" stroke-width="1.7" />
            <path d="M12.2 12.2L15.8 15.8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
          </svg>
          <input
            :id="searchInputId"
            type="search"
            class="compact-search"
            :value="localSearch"
            :placeholder="searchPlaceholder"
            autocomplete="off"
            @input="handleInput"
            @compositionstart="onCompositionStart"
            @compositionend="handleCompositionEnd"
          />
        </div>

        <select
          :id="ktvSelectId"
          class="compact-select"
          aria-label="KTV 覆盖筛选"
          :disabled="!catalog.coverage"
          :value="ktvFilter"
          @change="emit('update:ktvFilter', ($event.target as HTMLSelectElement).value as KtvStatusFilter)"
        >
          <option value="ALL">{{ catalog.coverage ? "KTV 全部" : "KTV 状态未知" }}</option>
          <option value="missing">未做 KTV</option>
          <option value="other">仅有他版</option>
          <option value="exact">已有同版</option>
        </select>

        <select
          :id="sortSelectId"
          class="compact-select"
          aria-label="排序方式"
          :value="sort"
          @change="emit('update:sort', ($event.target as HTMLSelectElement).value as SongSortKey)"
        >
          <option value="views_desc">最多播放</option>
          <option value="views_asc">最少播放</option>
          <option value="date_desc">最新发布</option>
          <option value="date_asc">最早发布</option>
        </select>
      </div>
    </div>

    <div :id="listId" class="song-list">
      <div v-if="songs.length === 0" class="empty-state">{{ emptyText }}</div>
      <SongRow
        v-for="(song, idx) in songs"
        :key="song.id"
        :song="song"
        :rank="idx + 1"
        :queue-ids="queueIds"
        :hide-self-member-id="hideSelfMemberId"
        :version-bundle="groupMap.get(song.id) ?? null"
      />
    </div>
  </div>
</template>
