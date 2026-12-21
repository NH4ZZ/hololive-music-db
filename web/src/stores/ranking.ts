import { computed, ref } from "vue";
import { defineStore } from "pinia";
import { isRankingTab } from "@/composables/useHashRoute";
import { formatSongsCsv, getSongsCsvFilename } from "@/domain/export/csv";
import { formatSongsMarkdown } from "@/domain/export/markdown";
import { collapseVersionRows } from "@/domain/ranking/collapse";
import {
  filterRankingSongs,
  type CollabScopeFilter,
  type RankingKtvFilter,
  type RankingTab,
  type SongTypeFilter,
} from "@/domain/ranking/filter";
import type { SongSortKey } from "@/domain/ranking/sort";
import { useCatalogStore } from "./catalog";
import { useModerationStore } from "./moderation";
import { useUiStore } from "./ui";

export const PAGE_SIZE = 100;
export const MAX_SHOW_ALL = 500;

export const useRankingStore = defineStore("ranking", () => {
  const catalog = useCatalogStore();
  const moderation = useModerationStore();
  const ui = useUiStore();

  const search = ref("");
  const branch = ref("ALL");
  const collab = ref<CollabScopeFilter>("ALL");
  const collabType = ref<SongTypeFilter>("ALL");
  const ktvStatus = ref<RankingKtvFilter>("ALL");
  // null 表示普通榜单，"ALL" 表示点歌台全部演唱者的主版本。
  const gapPerformer = ref<string | null>(null);
  const minViews = ref(0);
  const collapseVersions = ref(true);
  const sort = ref<SongSortKey>("views_desc");
  const visibleCount = ref(PAGE_SIZE);
  const filterDrawerOpen = ref(false);

  const currentRankingTab = computed<RankingTab>(() =>
    isRankingTab(ui.activeTab) ? ui.activeTab : "all"
  );

  const isCollabTab = computed(() => ui.activeTab === "collab");

  const filteredRaw = computed(() =>
    filterRankingSongs(
      catalog.indexedSongs,
      {
        tab: currentRankingTab.value,
        branch: branch.value,
        collab: collab.value,
        collabType: collabType.value,
        ktvStatus: ktvStatus.value,
        gapPerformer: gapPerformer.value,
        minViews: minViews.value,
        search: search.value,
        sort: sort.value,
      },
      {
        membersById: catalog.membersById,
        unitMembersMap: catalog.avatars.unitMembers,
        coverage: catalog.coverage,
        hiddenKtvSet: moderation.hiddenBvidSet,
      }
    )
  );

  const collapsed = computed(() => collapseVersionRows(filteredRaw.value, collapseVersions.value));

  const visibleItems = computed(() => collapsed.value.items.slice(0, visibleCount.value));

  const totalCount = computed(() => collapsed.value.items.length);
  const collapsedExtraCount = computed(() => filteredRaw.value.length - collapsed.value.items.length);
  const remainingCount = computed(() => Math.max(0, totalCount.value - visibleItems.value.length));
  const nextBatchSize = computed(() => Math.min(PAGE_SIZE, remainingCount.value));
  const canShowAll = computed(
    () => remainingCount.value > 0 && remainingCount.value <= MAX_SHOW_ALL
  );

  const secondaryFilterCount = computed(
    () =>
      (branch.value !== "ALL" ? 1 : 0) +
      (!isCollabTab.value && collab.value !== "ALL" ? 1 : 0) +
      (isCollabTab.value && collabType.value !== "ALL" ? 1 : 0) +
      (ktvStatus.value !== "ALL" ? 1 : 0) +
      (gapPerformer.value ? 1 : 0) +
      (minViews.value > 0 ? 1 : 0) +
      (!collapseVersions.value ? 1 : 0)
  );

  const hasActiveFilter = computed(
    () =>
      search.value.trim() !== "" ||
      secondaryFilterCount.value > 0 ||
      sort.value !== "views_desc"
  );

  const summaryText = computed(() => {
    if (ktvStatus.value !== "ALL" && !catalog.coverage) return "KTV 覆盖筛选暂不可用";
    const total = totalCount.value.toLocaleString();
    const extra = collapsedExtraCount.value;
    return extra > 0
      ? `找到 ${total} 首（另折叠 ${extra.toLocaleString()} 个同曲版本）`
      : `找到 ${total} 首`;
  });

  function resetPagination(): void {
    visibleCount.value = PAGE_SIZE;
  }

  function loadMore(): void {
    visibleCount.value += PAGE_SIZE;
  }

  function showAll(): void {
    visibleCount.value = totalCount.value;
  }

  function resetFilters(): void {
    search.value = "";
    branch.value = "ALL";
    collab.value = "ALL";
    collabType.value = "ALL";
    ktvStatus.value = "ALL";
    gapPerformer.value = null;
    minViews.value = 0;
    collapseVersions.value = true;
    sort.value = "views_desc";
    visibleCount.value = PAGE_SIZE;
  }

  function toggleCollapseVersions(): void {
    collapseVersions.value = !collapseVersions.value;
    visibleCount.value = PAGE_SIZE;
  }

  function buildMarkdownExport(): string {
    return formatSongsMarkdown(
      filteredRaw.value,
      { ktvStatus: ktvStatus.value, minViews: minViews.value },
      {
        membersById: catalog.membersById,
        coverage: catalog.coverage,
        hiddenKtvSet: moderation.hiddenBvidSet,
      }
    );
  }

  function buildCsvExport(): { content: string; filename: string } {
    return {
      content: formatSongsCsv(filteredRaw.value, {
        membersById: catalog.membersById,
        coverage: catalog.coverage,
        hiddenKtvSet: moderation.hiddenBvidSet,
      }),
      filename: getSongsCsvFilename(ktvStatus.value),
    };
  }

  return {
    search,
    branch,
    collab,
    collabType,
    ktvStatus,
    gapPerformer,
    minViews,
    collapseVersions,
    sort,
    visibleCount,
    filterDrawerOpen,
    isCollabTab,
    filteredRaw,
    collapsed,
    visibleItems,
    totalCount,
    collapsedExtraCount,
    remainingCount,
    nextBatchSize,
    canShowAll,
    secondaryFilterCount,
    hasActiveFilter,
    summaryText,
    resetPagination,
    loadMore,
    showAll,
    resetFilters,
    toggleCollapseVersions,
    buildMarkdownExport,
    buildCsvExport,
  };
});
