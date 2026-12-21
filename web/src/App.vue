<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import AkatsukiView from "@/components/akatsuki/AkatsukiView.vue";
import AppToast from "@/components/common/AppToast.vue";
import SongPopover from "@/components/common/SongPopover.vue";
import KtvViewPlaceholder from "@/components/ktv/KtvViewPlaceholder.vue";
import BackToTop from "@/components/layout/BackToTop.vue";
import DataWarningsBanner from "@/components/layout/DataWarningsBanner.vue";
import SiteFooter from "@/components/layout/SiteFooter.vue";
import SiteHeader from "@/components/layout/SiteHeader.vue";
import MembersView from "@/components/members/MembersView.vue";
import RankingView from "@/components/ranking/RankingView.vue";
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
import { useMembersStore } from "@/stores/members";
import { useModerationStore } from "@/stores/moderation";
import { useRankingStore } from "@/stores/ranking";
import { useUiStore } from "@/stores/ui";

const catalog = useCatalogStore();
const moderation = useModerationStore();
const ui = useUiStore();
const ranking = useRankingStore();
const members = useMembersStore();
const akatsuki = useAkatsukiStore();
const { initTheme } = useTheme();

const hashRestored = ref(false);
let suppressHashSync = false;

const showRankingView = computed(() => isRankingTab(ui.activeTab));

function restoreFromCurrentHash(): void {
  if (!catalog.loaded) return;
  suppressHashSync = true;
  const parsed = parseHashRoute(window.location.hash, catalog.membersById);
  ui.activeTab = parsed.tab;
  members.selectedMemberId = parsed.selectedMemberId;
  members.memberViewMode = parsed.memberViewMode;
  ranking.ktvStatus = parsed.ktvStatus;
  ranking.minViews = parsed.minViews;
  ui.ktvPerformer = parsed.ktvPerformer;
  akatsuki.memberId = parsed.akatsukiMember;
  if (parsed.tab !== "members" || !parsed.selectedMemberId) {
    ui.setPageStageAccent("");
  }
  suppressHashSync = false;
  hashRestored.value = true;
}

function syncCurrentHash(usePush = false): void {
  if (!hashRestored.value || suppressHashSync) return;
  const nextHash = serializeHashRoute({
    tab: ui.activeTab,
    selectedMemberId: members.selectedMemberId,
    memberViewMode: members.memberViewMode,
    ktvStatus: ranking.ktvStatus,
    minViews: ranking.minViews,
    ktvPerformer: ui.ktvPerformer,
    akatsukiMember: akatsuki.memberId,
  });
  applyHashToHistory(nextHash, usePush);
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
  syncCurrentHash(true);
}

watch(
  () => catalog.loaded,
  (isLoaded) => {
    if (!isLoaded) return;
    restoreFromCurrentHash();
    syncCurrentHash(false);
  },
  { immediate: true }
);

// 离开成员页或回到成员目录时兜底清理舞台强调色，避免路由跳转后残留
watch(
  () => [ui.activeTab, members.selectedMemberId] as const,
  ([tab, mid]) => {
    if (tab !== "members" || !mid) {
      ui.setPageStageAccent("");
    }
  }
);

// 切成员 / 成员单人合作页 → pushState（支持浏览器后退）
watch(
  () => [members.selectedMemberId, members.memberViewMode],
  () => {
    syncCurrentHash(true);
  }
);

// 筛选参数变动 → replaceState
watch(
  () => [ranking.ktvStatus, ranking.minViews, ui.ktvPerformer, akatsuki.memberId],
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
    ui.showToast(next ? "已开启站长管理模式（可全站剔除并导出覆写表）" : "已退出站长管理模式");
    return;
  }
  if (e.key === "Escape") {
    ui.closePopover();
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
  <div>
    <SiteHeader @select-tab="handleSelectTab" />

    <main class="container stage-main">
      <DataWarningsBanner />

      <div v-if="catalog.loading && !catalog.loaded" class="empty-state" data-status="loading">
        正在加载音乐库数据…
      </div>

      <div v-else-if="catalog.error" class="empty-state" data-status="error">
        数据加载失败：{{ catalog.error }}
      </div>

      <template v-else-if="catalog.loaded">
        <RankingView v-show="showRankingView" />
        <MembersView v-if="ui.activeTab === 'members'" />
        <KtvViewPlaceholder v-if="ui.activeTab === 'ktv'" />
        <AkatsukiView v-if="ui.activeTab === 'akatsuki'" />
      </template>
    </main>

    <SiteFooter />
    <BackToTop />
    <SongPopover />
    <AppToast />
  </div>
</template>
