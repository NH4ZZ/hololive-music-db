<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useDebouncedInput } from "@/composables/useDebouncedInput";
import SearchSuggestDropdown from "@/components/common/SearchSuggestDropdown.vue";
import { useMembersStore } from "@/stores/members";
import { useRankingStore } from "@/stores/ranking";
import { useUiStore } from "@/stores/ui";

const ranking = useRankingStore();
const membersStore = useMembersStore();
const ui = useUiStore();

const wrapRef = ref<HTMLElement | null>(null);
const dropdownRef = ref<InstanceType<typeof SearchSuggestDropdown> | null>(null);
const localQuery = ref(ranking.search);
const dropdownOpen = ref(false);
const activeSuggestIndex = ref(-1);

watch(
  () => ranking.search,
  (val) => {
    if (val !== localQuery.value) {
      localQuery.value = val;
    }
  }
);

const { onInput, onCompositionStart, onCompositionEnd } = useDebouncedInput((val) => {
  ranking.search = val;
  ranking.resetPagination();
}, 150);

function handleInput(e: Event): void {
  const val = (e.target as HTMLInputElement | null)?.value ?? "";
  localQuery.value = val;
  dropdownOpen.value = val.trim().length > 0;
  activeSuggestIndex.value = -1;
  onInput(e);
}

function handleCompositionEnd(e: Event): void {
  const val = (e.target as HTMLInputElement | null)?.value ?? "";
  localQuery.value = val;
  dropdownOpen.value = val.trim().length > 0;
  activeSuggestIndex.value = -1;
  onCompositionEnd(e);
}

function handleFocus(): void {
  if (localQuery.value.trim().length > 0) {
    dropdownOpen.value = true;
  }
}

function applySuggestionQuery(q: string): void {
  localQuery.value = q;
  ranking.search = q;
  ranking.resetPagination();
  dropdownOpen.value = false;
  activeSuggestIndex.value = -1;
}

function selectMember(mid: string): void {
  dropdownOpen.value = false;
  activeSuggestIndex.value = -1;
  membersStore.openMember(mid, "solo");
}

function handleKeydown(e: KeyboardEvent): void {
  const opts = dropdownRef.value?.options ?? [];
  if (!dropdownOpen.value || opts.length === 0) return;

  if (e.key === "ArrowDown") {
    e.preventDefault();
    activeSuggestIndex.value = (activeSuggestIndex.value + 1) % opts.length;
  } else if (e.key === "ArrowUp") {
    e.preventDefault();
    activeSuggestIndex.value = (activeSuggestIndex.value - 1 + opts.length) % opts.length;
  } else if (e.key === "Enter" && activeSuggestIndex.value >= 0) {
    e.preventDefault();
    const picked = opts[activeSuggestIndex.value];
    if (!picked) return;
    if (picked.kind === "query") {
      applySuggestionQuery(picked.query);
    } else if (picked.kind === "member") {
      selectMember(picked.member.id);
    } else if (picked.kind === "song") {
      window.open(picked.url, "_blank", "noopener,noreferrer");
      dropdownOpen.value = false;
    }
  } else if (e.key === "Escape") {
    dropdownOpen.value = false;
    activeSuggestIndex.value = -1;
  }
}

function onDocClick(e: MouseEvent): void {
  if (!dropdownOpen.value) return;
  const target = e.target as Node | null;
  if (wrapRef.value && target && wrapRef.value.contains(target)) return;
  dropdownOpen.value = false;
  activeSuggestIndex.value = -1;
}

function onSortChange(e: Event): void {
  const val = (e.target as HTMLSelectElement).value as typeof ranking.sort;
  ranking.sort = val;
  ranking.resetPagination();
}

onMounted(() => {
  document.addEventListener("click", onDocClick);
});

onBeforeUnmount(() => {
  document.removeEventListener("click", onDocClick);
});
</script>

<template>
  <div class="toolbar">
    <div ref="wrapRef" class="search-wrap">
      <svg class="search-ico" viewBox="0 0 18 18" width="16" height="16" fill="none" aria-hidden="true">
        <circle cx="8" cy="8" r="5.5" stroke="currentColor" stroke-width="1.7" />
        <path d="M12.2 12.2L15.8 15.8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
      </svg>
      <input
        id="songSearch"
        type="search"
        :value="localQuery"
        placeholder="搜歌名或成员"
        autocomplete="off"
        aria-autocomplete="list"
        aria-controls="songSearchDropdown"
        @input="handleInput"
        @compositionstart="onCompositionStart"
        @compositionend="handleCompositionEnd"
        @focus="handleFocus"
        @keydown="handleKeydown"
      />
      <SearchSuggestDropdown
        ref="dropdownRef"
        :query="localQuery"
        :open="dropdownOpen"
        :active-index="activeSuggestIndex"
        @select-query="applySuggestionQuery"
        @select-member="selectMember"
        @close="dropdownOpen = false"
      />
    </div>

    <div class="toolbar-right">
      <select
        id="sortFilter"
        class="sort-select"
        aria-label="排序方式"
        :value="ranking.sort"
        @change="onSortChange"
      >
        <option value="views_desc">最多播放</option>
        <option value="views_asc">最少播放</option>
        <option value="date_desc">最新发布</option>
        <option value="date_asc">最早发布</option>
      </select>

      <button
        id="toggleFilterDrawerBtn"
        class="control-btn"
        :class="{ 'is-active': ranking.filterDrawerOpen, 'has-filters': ranking.secondaryFilterCount > 0 }"
        type="button"
        :aria-expanded="ranking.filterDrawerOpen"
        aria-controls="rankingFilterDrawer"
        title="筛选分部与类型"
        @click="ranking.filterDrawerOpen = !ranking.filterDrawerOpen"
      >
        <svg class="ui-ico" viewBox="0 0 16 16" width="14" height="14" fill="none" aria-hidden="true">
          <path d="M2.2 4h11.6M4.5 8h7M6.8 12h2.4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
        </svg>
        <span>筛选</span>
        <span
          id="activeFilterCount"
          class="filter-badge"
          :class="{ hidden: ranking.secondaryFilterCount === 0 }"
        >
          {{ ranking.secondaryFilterCount }}
        </span>
      </button>

      <div class="view-toggle" role="group" aria-label="视图切换">
        <button
          id="viewToggleList"
          class="view-toggle-btn"
          :class="{ active: ui.viewMode === 'list' }"
          type="button"
          title="列表视图"
          aria-label="列表视图"
          @click="ui.setViewMode('list')"
        >
          <svg viewBox="0 0 16 16" width="15" height="15" fill="none" aria-hidden="true">
            <path d="M2.5 4h11M2.5 8h11M2.5 12h11" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
          </svg>
        </button>
        <button
          id="viewToggleGrid"
          class="view-toggle-btn"
          :class="{ active: ui.viewMode === 'grid' }"
          type="button"
          title="封面网格"
          aria-label="封面网格"
          @click="ui.setViewMode('grid')"
        >
          <svg viewBox="0 0 16 16" width="15" height="15" fill="none" aria-hidden="true">
            <rect x="2.2" y="2.2" width="4.8" height="4.8" rx="1" stroke="currentColor" stroke-width="1.5" />
            <rect x="9" y="2.2" width="4.8" height="4.8" rx="1" stroke="currentColor" stroke-width="1.5" />
            <rect x="2.2" y="9" width="4.8" height="4.8" rx="1" stroke="currentColor" stroke-width="1.5" />
            <rect x="9" y="9" width="4.8" height="4.8" rx="1" stroke="currentColor" stroke-width="1.5" />
          </svg>
        </button>
      </div>
    </div>
  </div>
</template>
