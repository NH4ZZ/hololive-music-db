<script setup lang="ts">
import { computed, ref } from "vue";
import type { AppTab } from "@/composables/useHashRoute";
import { useTheme } from "@/composables/useTheme";
import { resolveLegacyHomeUrl } from "@/data/loaders/loadJson";
import { formatCompactViews } from "@/domain/format";
import { useCatalogStore } from "@/stores/catalog";
import { useUiStore } from "@/stores/ui";
import MainTabs from "./MainTabs.vue";

const emit = defineEmits<{
  (e: "select-tab", tab: AppTab): void;
  (e: "open-random"): void;
}>();

const catalog = useCatalogStore();
const ui = useUiStore();
const { toggleTheme } = useTheme();

const logoLoaded = ref(false);
const logoFailed = ref(false);

const holoLogoUrl = computed(() => catalog.getUnitLogoUrl("hololive"));
const stats = computed(() => catalog.music?.stats ?? null);

const legacyHomeUrl = computed(() => {
  if (typeof window === "undefined") return "";
  const url = resolveLegacyHomeUrl(window.location.pathname);
  // 仅在 /next 双轨预览路径下展示“返回稳定版”入口
  return url === "./" ? "" : url;
});

function onRandomClick(): void {
  emit("open-random");
  ui.showToast("随机抽歌弹窗将在 P5 阶段接入");
}
</script>

<template>
  <header class="site-header">
    <div class="container header-top">
      <a
        class="brand"
        href="#tab=all"
        aria-label="hololive 音乐库 首页"
        @click.prevent="emit('select-tab', 'all')"
      >
        <span class="brand-logo" aria-hidden="true">
          <img
            v-if="holoLogoUrl && !logoFailed"
            id="brandLogoImg"
            class="brand-logo-img"
            :class="{ 'is-loaded': logoLoaded }"
            :src="holoLogoUrl"
            alt=""
            referrerpolicy="no-referrer"
            @load="logoLoaded = true"
            @error="logoFailed = true"
          />
          <svg class="brand-logo-fallback" viewBox="0 0 28 28" width="28" height="28" fill="none">
            <polygon points="5,4 24,14 5,24" stroke="currentColor" stroke-width="2.4" stroke-linejoin="round" />
            <polygon points="10,10 18,14 10,18" fill="currentColor" />
          </svg>
        </span>
        <span class="brand-wordmark">
          <span class="brand-en">hololive</span>
          <span class="brand-zh">音乐库</span>
        </span>
      </a>

      <!-- 保持统计节点与旧版结构对齐 -->
      <span id="statTotal" class="sr-only">{{ stats ? stats.totalSongs.toLocaleString() : "" }}</span>
      <span id="statOriginal" class="sr-only">{{ stats ? stats.originalSongs.toLocaleString() : "" }}</span>
      <span id="statCover" class="sr-only">{{ stats ? stats.coverSongs.toLocaleString() : "" }}</span>
      <span id="statSoloCollab" class="sr-only">
        {{ stats ? `单人 ${stats.soloSongs.toLocaleString()} / 合作 ${stats.collabSongs.toLocaleString()}` : "" }}
      </span>
      <span id="statMembers" class="sr-only">{{ stats ? `${stats.memberCount} 位成员` : "" }}</span>

      <div class="header-actions">
        <a
          v-if="legacyHomeUrl"
          class="control-btn preview-back-btn"
          :href="legacyHomeUrl"
          title="返回根路径稳定版"
        >
          稳定版
        </a>

        <span class="header-plays" title="全库累计播放量">
          <svg class="ui-ico" viewBox="0 0 14 14" width="11" height="11" fill="currentColor" aria-hidden="true">
            <polygon points="3,2 12,7 3,12" />
          </svg>
          <strong id="statViews">{{ stats ? formatCompactViews(stats.totalViews) : "--" }}</strong>
        </span>

        <button
          id="randomDiceBtn"
          class="icon-btn"
          type="button"
          title="随机抽一首歌（P5 接入）"
          aria-label="随机抽一首歌"
          @click="onRandomClick"
        >
          <svg class="ui-ico dice-ico" viewBox="0 0 20 20" width="18" height="18" fill="none" aria-hidden="true">
            <rect x="3" y="3" width="14" height="14" rx="3" stroke="currentColor" stroke-width="1.7" />
            <circle cx="7.2" cy="7.2" r="1.15" fill="currentColor" />
            <circle cx="12.8" cy="7.2" r="1.15" fill="currentColor" />
            <circle cx="10" cy="10" r="1.15" fill="currentColor" />
            <circle cx="7.2" cy="12.8" r="1.15" fill="currentColor" />
            <circle cx="12.8" cy="12.8" r="1.15" fill="currentColor" />
          </svg>
        </button>

        <button
          id="themeToggle"
          class="icon-btn"
          type="button"
          title="切换浅色 / 深色主题"
          aria-label="切换主题"
          @click="toggleTheme"
        >
          <svg class="ui-ico icon-moon" viewBox="0 0 20 20" width="18" height="18" fill="none" aria-hidden="true">
            <path
              d="M16.2 12.6A6.8 6.8 0 0 1 7.4 3.8a6.8 6.8 0 1 0 8.8 8.8Z"
              stroke="currentColor"
              stroke-width="1.7"
              stroke-linejoin="round"
            />
          </svg>
          <svg class="ui-ico icon-sun" viewBox="0 0 20 20" width="18" height="18" fill="none" aria-hidden="true">
            <circle cx="10" cy="10" r="3.6" stroke="currentColor" stroke-width="1.7" />
            <path
              d="M10 2.5v2M10 15.5v2M2.5 10h2M15.5 10h2M4.7 4.7l1.4 1.4M13.9 13.9l1.4 1.4M15.3 4.7l-1.4 1.4M6.1 13.9l-1.4 1.4"
              stroke="currentColor"
              stroke-width="1.6"
              stroke-linecap="round"
            />
          </svg>
        </button>
      </div>
    </div>

    <MainTabs @select-tab="emit('select-tab', $event)" />
  </header>
</template>

<style scoped>
.preview-back-btn {
  text-decoration: none;
  font-size: 0.78rem;
  padding: 4px 10px;
}
</style>
