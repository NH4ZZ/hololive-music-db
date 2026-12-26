<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import type { AppTab } from "@/composables/useHashRoute";
import { FEATURE_TRENDING_ENABLED } from "@/config/features";
import { useSlidingIndicator } from "@/composables/useSlidingIndicator";
import { useCatalogStore } from "@/stores/catalog";
import { useModerationStore } from "@/stores/moderation";
import { useUiStore } from "@/stores/ui";

const emit = defineEmits<{
  (e: "select-tab", tab: AppTab): void;
}>();

const catalog = useCatalogStore();
const moderation = useModerationStore();
const ui = useUiStore();

const navRef = ref<HTMLElement | null>(null);
const indicatorRef = ref<HTMLElement | null>(null);
const { sync } = useSlidingIndicator(navRef, indicatorRef, ".tab-btn.active");

const stats = computed(() => catalog.music?.stats ?? null);
const akatsukiCount = computed(() => catalog.music?.akatsuki?.stats?.totalSongs ?? 0);
const ktvCount = computed(() => moderation.visibleKtvVideos.length);

// 计数与加载完成仅同步滑动指示条位置，不触碰横向滚动条
watch(
  () => [ui.activeTab, catalog.loaded, ktvCount.value] as const,
  (_val, prev) => {
    sync(!prev?.[1]);
  },
  { immediate: true }
);

// 仅在 activeTab 切换时将当前 Tab 滚入可视区，避免 ktvCount 变化打断移动端横向滚动
watch(
  () => ui.activeTab,
  () => {
    void nextTick(() => {
      const btn = navRef.value?.querySelector<HTMLElement>(".tab-btn.active");
      if (btn && typeof btn.scrollIntoView === "function") {
        btn.scrollIntoView({ inline: "center", block: "nearest" });
      }
    });
  },
  { immediate: true }
);

function onResize(): void {
  sync(true);
}

onMounted(() => {
  window.addEventListener("resize", onResize);
  sync(true);
});

onBeforeUnmount(() => {
  window.removeEventListener("resize", onResize);
});
</script>

<template>
  <div class="nav-rail-wrap">
    <nav id="mainTabsNav" ref="navRef" class="container main-tabs" role="tablist" aria-label="榜单分类">
      <span id="mainTabIndicator" ref="indicatorRef" class="tab-indicator" aria-hidden="true" />

      <button
        type="button"
        class="tab-btn"
        :class="{ active: ui.activeTab === 'all' }"
        role="tab"
        data-tab="all"
        :aria-selected="ui.activeTab === 'all'"
        @click="emit('select-tab', 'all')"
      >
        <span>总榜</span>
        <span id="tabCountAll" class="tab-count">{{ (stats?.totalSongs ?? 0).toLocaleString() }}</span>
      </button>

      <button
        type="button"
        class="tab-btn"
        :class="{ active: ui.activeTab === 'original' }"
        role="tab"
        data-tab="original"
        :aria-selected="ui.activeTab === 'original'"
        @click="emit('select-tab', 'original')"
      >
        <span>原创</span>
        <span id="tabCountOrig" class="tab-count">{{ (stats?.originalSongs ?? 0).toLocaleString() }}</span>
      </button>

      <button
        type="button"
        class="tab-btn"
        :class="{ active: ui.activeTab === 'cover' }"
        role="tab"
        data-tab="cover"
        :aria-selected="ui.activeTab === 'cover'"
        @click="emit('select-tab', 'cover')"
      >
        <span>翻唱</span>
        <span id="tabCountCover" class="tab-count">{{ (stats?.coverSongs ?? 0).toLocaleString() }}</span>
      </button>

      <button
        type="button"
        class="tab-btn tab-collab"
        :class="{ active: ui.activeTab === 'collab' }"
        role="tab"
        data-tab="collab"
        :aria-selected="ui.activeTab === 'collab'"
        @click="emit('select-tab', 'collab')"
      >
        <span>合作</span>
        <span id="tabCountCollab" class="tab-count">{{ (stats?.collabSongs ?? 0).toLocaleString() }}</span>
      </button>

      <button
        v-if="FEATURE_TRENDING_ENABLED"
        type="button"
        class="tab-btn"
        :class="{ active: ui.activeTab === 'trending' }"
        role="tab"
        data-tab="trending"
        :aria-selected="ui.activeTab === 'trending'"
        @click="emit('select-tab', 'trending')"
      >
        <span>近期热度</span>
      </button>

      <button
        type="button"
        class="tab-btn"
        :class="{ active: ui.activeTab === 'members' }"
        role="tab"
        data-tab="members"
        :aria-selected="ui.activeTab === 'members'"
        @click="emit('select-tab', 'members')"
      >
        <span>成员</span>
        <span id="tabCountMembers" class="tab-count">{{ (stats?.memberCount ?? 0).toLocaleString() }}</span>
      </button>

      <span class="nav-divider" aria-hidden="true" />

      <button
        type="button"
        class="tab-btn tab-ktv"
        :class="{ active: ui.activeTab === 'ktv' }"
        role="tab"
        data-tab="ktv"
        :aria-selected="ui.activeTab === 'ktv'"
        @click="emit('select-tab', 'ktv')"
      >
        <span>KTV 字幕</span>
        <span id="tabCountKtv" class="tab-count">{{ ktvCount.toLocaleString() }}</span>
      </button>

      <button
        type="button"
        class="tab-btn tab-akatsuki"
        :class="{ active: ui.activeTab === 'akatsuki' }"
        role="tab"
        data-tab="akatsuki"
        :aria-selected="ui.activeTab === 'akatsuki'"
        @click="emit('select-tab', 'akatsuki')"
      >
        <span>晓组织</span>
        <span id="tabCountAkatsuki" class="tab-count">{{ akatsukiCount.toLocaleString() }}</span>
      </button>
    </nav>
  </div>
</template>
