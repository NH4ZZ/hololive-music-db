<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import AkatsukiView from "@/components/akatsuki/AkatsukiView.vue";
import AppToast from "@/components/common/AppToast.vue";
import SongPopover from "@/components/common/SongPopover.vue";
import KtvAdminDock from "@/components/ktv/KtvAdminDock.vue";
import KtvArtistPicker from "@/components/ktv/KtvArtistPicker.vue";
import KtvVersionModal from "@/components/ktv/KtvVersionModal.vue";
import KtvView from "@/components/ktv/KtvView.vue";
import BackToTop from "@/components/layout/BackToTop.vue";
import DataWarningsBanner from "@/components/layout/DataWarningsBanner.vue";
import SiteFooter from "@/components/layout/SiteFooter.vue";
import SiteHeader from "@/components/layout/SiteHeader.vue";
import MembersView from "@/components/members/MembersView.vue";
import RankingView from "@/components/ranking/RankingView.vue";
import MiniStageDock from "@/components/stage/MiniStageDock.vue";
import RandomSongModal from "@/components/stage/RandomSongModal.vue";
import TrendingErrorBoundary from "@/components/trending/TrendingErrorBoundary.vue";
import { FEATURE_TRENDING_ENABLED } from "@/config/features";
import {
  applyHashToHistory,
  isRankingTab,
  parseHashRoute,
  serializeHashRoute,
  type AppTab,
} from "@/composables/useHashRoute";
import { useTheme } from "@/composables/useTheme";
import { useAkatsukiStore } from "@/stores/akatsuki";
import { useCatalogStore } from "@/stores/catalog";
import { useKtvStore } from "@/stores/ktv";
import { useMembersStore } from "@/stores/members";
import { useModerationStore } from "@/stores/moderation";
import { useRankingStore } from "@/stores/ranking";
import { useStageStore } from "@/stores/stage";
import { useUiStore } from "@/stores/ui";

const catalog = useCatalogStore();
const moderation = useModerationStore();
const ui = useUiStore();
const ranking = useRankingStore();
const members = useMembersStore();
const ktv = useKtvStore();
const akatsuki = useAkatsukiStore();
const stage = useStageStore();
const { initTheme } = useTheme();
const TrendingView = defineAsyncComponent(() => import("@/components/trending/TrendingView.vue"));

const hashRestored = ref(false);
let suppressHashSync = false;
let restoreSeq = 0;

const showRankingView = computed(() => isRankingTab(ui.activeTab));

function restoreFromCurrentHash(opts: { normalizeReplace?: boolean } = {}): void {
  if (!catalog.loaded) return;
  const seq = ++restoreSeq;
  suppressHashSync = true;
  const parsed = parseHashRoute(window.location.hash, catalog.membersById);
  ui.activeTab = parsed.tab;
  ui.closePopover();
  members.selectedMemberId = parsed.selectedMemberId;
  members.memberViewMode = parsed.memberViewMode;
  if (ranking.gapPerformer || parsed.gapPerformer) {
    if (parsed.gapPerformer) ranking.resetFilters();
    ranking.search = parsed.gapSearch ?? "";
    ranking.gapPerformer = parsed.gapPerformer ?? null;
    ranking.resetPagination();
  }
  ranking.ktvStatus = parsed.ktvStatus;
  ranking.minViews = parsed.minViews;
  ui.ktvPerformer = parsed.ktvPerformer;
  akatsuki.memberId = parsed.akatsukiMember;
  if (parsed.tab !== "members" || !parsed.selectedMemberId) {
    ui.setPageStageAccent("");
  }
  ktv.closePicker();
  ktv.closeVersionModal();
  hashRestored.value = true;
  if (opts.normalizeReplace) {
    applyHashToHistory(currentHash(), false);
  }
  // 等本轮同步赋值触发的异步 watch 队列全部 flush 完毕后再解除抑制，避免 hashchange 误触发 pushState 破坏浏览器前进/后退栈
  void nextTick(() => {
    if (seq === restoreSeq) {
      suppressHashSync = false;
    }
  });
}

function currentHash(): string {
  return serializeHashRoute({
    tab: ui.activeTab,
    selectedMemberId: members.selectedMemberId,
    memberViewMode: members.memberViewMode,
    ktvStatus: ranking.ktvStatus,
    gapPerformer: ranking.gapPerformer,
    gapSearch: ranking.search,
    minViews: ranking.minViews,
    ktvPerformer: ui.ktvPerformer,
    akatsukiMember: akatsuki.memberId,
  });
}

function syncCurrentHash(usePush = false): void {
  if (!hashRestored.value || suppressHashSync) return;
  applyHashToHistory(currentHash(), usePush);
}

function handleSelectTab(tab: AppTab): void {
  ui.activeTab = tab;
  ui.closePopover();
  if (tab !== "members") {
    ranking.resetPagination();
    ui.setPageStageAccent("");
  } else {
    members.backToDirectory();
  }
  if (tab !== "ktv") {
    ktv.closePicker();
    ktv.closeVersionModal();
  }
  syncCurrentHash(true);
}

watch(
  () => catalog.loaded,
  (isLoaded) => {
    if (!isLoaded) return;
    restoreFromCurrentHash({ normalizeReplace: true });
  },
  { immediate: true }
);

// 离开成员页或回到成员目录时兜底清理舞台强调色；切离 KTV 时关闭点歌台与版本弹窗
watch(
  () => [ui.activeTab, members.selectedMemberId] as const,
  ([tab, mid]) => {
    if (tab !== "members" || !mid) {
      ui.setPageStageAccent("");
    }
    if (tab !== "ktv") {
      ktv.closePicker();
      ktv.closeVersionModal();
    }
  }
);

// 切 Tab / 成员 / 成员单人合作页 / KTV 演唱者 → pushState（支持浏览器后退）
watch(
  () => [ui.activeTab, members.selectedMemberId, members.memberViewMode, ui.ktvPerformer],
  () => {
    syncCurrentHash(true);
  }
);

// 筛选参数变动 → replaceState
watch(
  () => [
    ranking.ktvStatus, ranking.minViews, akatsuki.memberId, ranking.gapPerformer,
    ranking.gapPerformer && ranking.search,
  ],
  () => {
    syncCurrentHash(false);
  }
);

function onHashChange(): void {
  restoreFromCurrentHash();
}

function onGlobalKeydown(e: KeyboardEvent): void {
  if ((e.ctrlKey || e.metaKey) && e.shiftKey && String(e.key || "").toLowerCase() === "m") {
    e.preventDefault();
    const next = moderation.toggleAdminMode();
    ui.showToast(next ? "已开启站长模式" : "已退出站长模式");
    return;
  }
  if (e.key === "Escape") {
    if (ktv.isVersionModalOpen) {
      ktv.closeVersionModal();
      return;
    }
    if (ktv.pickerOpen) {
      ktv.closePicker();
      return;
    }
    ui.closePopover();
    if (stage.randomModalOpen) {
      stage.closeRandomModal();
    }
  }
}

onMounted(() => {
  initTheme();
  if (moderation.adminMode) {
    document.body.classList.add("ktv-admin-mode");
  }
  window.addEventListener("hashchange", onHashChange);
  window.addEventListener("keydown", onGlobalKeydown);
  void catalog.init();
});

onBeforeUnmount(() => {
  window.removeEventListener("hashchange", onHashChange);
  window.removeEventListener("keydown", onGlobalKeydown);
});
</script>

<template>
  <div :inert="ktv.pickerOpen">
    <SiteHeader @select-tab="handleSelectTab" @open-random="stage.rollRandomSong()" />

    <main class="container stage-main">
      <DataWarningsBanner />

      <div v-if="catalog.loading && !catalog.loaded" class="empty-state" data-status="loading">
        正在加载曲库…
      </div>

      <div v-else-if="catalog.error" class="empty-state" data-status="error">
        {{ catalog.error }}
      </div>

      <template v-else-if="catalog.loaded">
        <RankingView v-show="showRankingView" />
        <TrendingErrorBoundary v-if="FEATURE_TRENDING_ENABLED && ui.activeTab === 'trending'">
          <TrendingView />
        </TrendingErrorBoundary>
        <MembersView v-if="ui.activeTab === 'members'" />
        <KtvView v-if="ui.activeTab === 'ktv'" />
        <AkatsukiView v-if="ui.activeTab === 'akatsuki'" />
      </template>
    </main>

    <SiteFooter />
    <BackToTop />
    <SongPopover />
    <KtvArtistPicker />
    <KtvVersionModal />
    <KtvAdminDock />
    <MiniStageDock />
    <RandomSongModal />
    <AppToast />
  </div>
</template>
