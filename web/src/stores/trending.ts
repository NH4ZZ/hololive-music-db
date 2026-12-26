import { computed, ref, shallowRef } from "vue";
import { defineStore } from "pinia";
import { loadViewTrendsData } from "@/data/loaders/trendsLoader";
import { collapseVersionRows } from "@/domain/ranking/collapse";
import {
  buildNewSongEntries,
  buildRisingEntries,
  resolveActiveTrendWindowKey,
  type TrendingEntry,
  type TrendingKtvFilter,
  type TrendingSectionMode,
  type TrendingSongTypeFilter,
} from "@/domain/ranking/trends";
import type { ViewTrendSortKey, ViewTrendWindowKey, ViewTrendsData } from "@/types";
import { useCatalogStore } from "./catalog";
import { useModerationStore } from "./moderation";

export const TRENDING_PAGE_SIZE = 100;
export const TRENDING_MAX_SHOW_ALL = 500;

export const useTrendingStore = defineStore("trending", () => {
  const catalog = useCatalogStore();
  const moderation = useModerationStore();

  const loading = ref(false);
  const loaded = ref(false);
  const error = ref<string | null>(null);
  const data = shallowRef<ViewTrendsData | null>(null);

  const windowKey = ref<ViewTrendWindowKey>("7d");
  const sort = ref<ViewTrendSortKey>("delta");
  const sectionMode = ref<TrendingSectionMode>("rising");
  const songType = ref<TrendingSongTypeFilter>("ALL");
  const branch = ref("ALL");
  const ktvStatus = ref<TrendingKtvFilter>("ALL");
  const search = ref("");
  const collapseVersions = ref(true);
  const visibleCount = ref(TRENDING_PAGE_SIZE);

  async function ensureLoaded(force = false): Promise<void> {
    if (loading.value) return;
    if (loaded.value && !force) return;
    loading.value = true;
    error.value = null;
    const res = await loadViewTrendsData();
    if (res.ok && res.data) {
      data.value = res.data;
      windowKey.value = resolveActiveTrendWindowKey(res.data, windowKey.value);
      loaded.value = true;
    } else {
      data.value = null;
      error.value = res.error ?? "近期热度数据加载失败";
      loaded.value = false;
    }
    loading.value = false;
  }

  async function retry(): Promise<void> {
    await ensureLoaded(true);
  }

  const activeWindow = computed(() => data.value?.windows[windowKey.value] ?? null);

  const filterCtx = computed(() => ({
    membersById: catalog.membersById,
    unitMembersMap: catalog.avatars.unitMembers,
    coverage: catalog.coverage,
    hiddenKtvSet: moderation.hiddenBvidSet,
  }));

  const risingRaw = computed<TrendingEntry[]>(() =>
    buildRisingEntries(
      catalog.indexedSongs,
      activeWindow.value,
      {
        sort: sort.value,
        songType: songType.value,
        branch: branch.value,
        ktvStatus: ktvStatus.value,
        search: search.value,
        minPctPrevViews: data.value?.minPctPrevViews ?? 10000,
        minPctDelta: data.value?.minPctDelta ?? 5000,
      },
      filterCtx.value
    )
  );

  const newEntriesRaw = computed<TrendingEntry[]>(() =>
    buildNewSongEntries(
      catalog.songsById,
      activeWindow.value,
      {
        songType: songType.value,
        branch: branch.value,
        ktvStatus: ktvStatus.value,
        search: search.value,
      },
      filterCtx.value
    )
  );

  const activeRawEntries = computed<TrendingEntry[]>(() =>
    sectionMode.value === "new" ? newEntriesRaw.value : risingRaw.value
  );

  const entryById = computed(() => {
    const map = new Map<string, TrendingEntry>();
    for (const e of activeRawEntries.value) {
      map.set(e.song.id, e);
    }
    return map;
  });

  const collapsed = computed(() =>
    collapseVersionRows(
      activeRawEntries.value.map((e) => e.song),
      collapseVersions.value
    )
  );

  const visibleSongs = computed(() => collapsed.value.items.slice(0, visibleCount.value));
  const totalCount = computed(() => collapsed.value.items.length);
  const collapsedExtraCount = computed(
    () => activeRawEntries.value.length - collapsed.value.items.length
  );
  const remainingCount = computed(() => Math.max(0, totalCount.value - visibleSongs.value.length));
  const nextBatchSize = computed(() => Math.min(TRENDING_PAGE_SIZE, remainingCount.value));
  const canShowAll = computed(
    () => remainingCount.value > 0 && remainingCount.value <= TRENDING_MAX_SHOW_ALL
  );

  function selectWindow(next: ViewTrendWindowKey): void {
    windowKey.value = next;
    visibleCount.value = TRENDING_PAGE_SIZE;
  }

  function resetPagination(): void {
    visibleCount.value = TRENDING_PAGE_SIZE;
  }

  function loadMore(): void {
    visibleCount.value += TRENDING_PAGE_SIZE;
  }

  function showAll(): void {
    visibleCount.value = totalCount.value;
  }

  function resetFilters(): void {
    songType.value = "ALL";
    branch.value = "ALL";
    ktvStatus.value = "ALL";
    search.value = "";
    collapseVersions.value = true;
    visibleCount.value = TRENDING_PAGE_SIZE;
  }

  return {
    loading,
    loaded,
    error,
    data,
    windowKey,
    sort,
    sectionMode,
    songType,
    branch,
    ktvStatus,
    search,
    collapseVersions,
    visibleCount,
    activeWindow,
    risingRaw,
    newEntriesRaw,
    entryById,
    collapsed,
    visibleSongs,
    totalCount,
    collapsedExtraCount,
    remainingCount,
    nextBatchSize,
    canShowAll,
    ensureLoaded,
    retry,
    selectWindow,
    resetPagination,
    loadMore,
    showAll,
    resetFilters,
  };
});
