<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import SongRow from "@/components/common/SongRow.vue";
import { useDebouncedInput } from "@/composables/useDebouncedInput";
import {
  buildTrendTooltip,
  formatDeltaCompact,
  formatPctBadge,
  formatShortDate,
  formatWindowRangeLabel,
  type TrendingKtvFilter,
  type TrendingSongTypeFilter,
} from "@/domain/ranking/trends";
import { useTrendingStore } from "@/stores/trending";
import { useUiStore } from "@/stores/ui";
import type { ViewTrendSortKey, ViewTrendWindowKey } from "@/types";

const trending = useTrendingStore();
const ui = useUiStore();

const localSearch = ref(trending.search);

watch(
  () => trending.search,
  (val) => {
    if (val !== localSearch.value) {
      localSearch.value = val;
    }
  }
);

const { onInput, onCompositionStart, onCompositionEnd } = useDebouncedInput((val) => {
  trending.search = val;
  trending.resetPagination();
}, 150);

function handleSearchInput(e: Event): void {
  localSearch.value = (e.target as HTMLInputElement | null)?.value ?? "";
  onInput(e);
}

function handleSearchCompEnd(e: Event): void {
  localSearch.value = (e.target as HTMLInputElement | null)?.value ?? "";
  onCompositionEnd(e);
}

const WINDOW_TABS: readonly { key: ViewTrendWindowKey; label: string }[] = [
  { key: "1d", label: "近 1 日" },
  { key: "7d", label: "近 7 日" },
  { key: "30d", label: "近 30 日" },
];

const SORT_OPTIONS: readonly { key: ViewTrendSortKey; label: string }[] = [
  { key: "delta", label: "播放增量" },
  { key: "pct", label: "增长率 %" },
  { key: "dailyAvg", label: "日均涨幅" },
];

const TYPE_OPTIONS: readonly { key: TrendingSongTypeFilter; label: string }[] = [
  { key: "ALL", label: "全部曲目" },
  { key: "original", label: "原创" },
  { key: "cover", label: "翻唱" },
  { key: "collab", label: "合作" },
];

const BRANCH_OPTIONS = [
  { value: "ALL", label: "全部分部" },
  { value: "JP", label: "JP" },
  { value: "DEV_IS", label: "DEV_IS" },
  { value: "ID", label: "ID" },
  { value: "EN", label: "EN" },
] as const;

const KTV_OPTIONS: readonly { value: TrendingKtvFilter; label: string }[] = [
  { value: "ALL", label: "全部字幕状态" },
  { value: "exact", label: "已有同版 KTV" },
  { value: "noExact", label: "尚无同版 KTV" },
  { value: "missing", label: "完全无 KTV" },
];

const activeWin = computed(() => trending.activeWindow);
const activeRangeLabel = computed(() =>
  formatWindowRangeLabel(trending.windowKey, activeWin.value)
);
const visibleIds = computed(() => trending.visibleSongs.map((s) => s.id));

const hasActiveFilter = computed(
  () =>
    trending.search.trim() !== "" ||
    trending.songType !== "ALL" ||
    trending.branch !== "ALL" ||
    trending.ktvStatus !== "ALL" ||
    !trending.collapseVersions
);

function getWindowSubHint(key: ViewTrendWindowKey): string {
  const win = trending.data?.windows[key];
  if (!win || !win.available || !win.fromDate || !win.toDate) return "待积累";
  return `${win.actualDays}天 ${formatShortDate(win.fromDate)}→${formatShortDate(win.toDate)}`;
}

function getWindowTitle(key: ViewTrendWindowKey): string {
  const win = trending.data?.windows[key];
  if (!win) return "";
  if (!win.available) return win.reason || "暂无足够快照";
  return formatWindowRangeLabel(key, win);
}

onMounted(() => {
  void trending.ensureLoaded();
});
</script>

<template>
  <section id="trendingView" class="stage-view trending-root">
    <div v-if="trending.loading && !trending.loaded" class="empty-state" data-status="loading">
      正在加载近期热度数据…
    </div>

    <div v-else-if="trending.error" class="trending-error-box" role="alert">
      <p class="trending-error-title">近期热度数据暂不可用</p>
      <p class="trending-error-desc">{{ trending.error }}</p>
      <button type="button" class="trending-retry-btn" @click="trending.retry()">重试加载</button>
    </div>

    <template v-else-if="trending.loaded && trending.data">
      <!-- 顶部周期与口径控制面板 -->
      <div class="trending-hero">
        <div class="trending-hero-top">
          <div class="trending-window-pills" role="tablist" aria-label="统计时间段">
            <button
              v-for="item in WINDOW_TABS"
              :key="item.key"
              type="button"
              role="tab"
              class="trending-pill"
              :class="{
                'is-active': trending.windowKey === item.key,
                'is-unavailable': !trending.data.windows[item.key]?.available,
              }"
              :aria-selected="trending.windowKey === item.key"
              :title="getWindowTitle(item.key)"
              @click="trending.selectWindow(item.key)"
            >
              <span class="trending-pill-main">{{ item.label }}</span>
              <span class="trending-pill-sub">{{ getWindowSubHint(item.key) }}</span>
            </button>
          </div>

          <div class="trending-sort-pills" role="group" aria-label="热度排序口径">
            <button
              v-for="opt in SORT_OPTIONS"
              :key="opt.key"
              type="button"
              class="trending-chip"
              :class="{ 'is-active': trending.sort === opt.key }"
              :disabled="trending.sectionMode === 'new'"
              @click="
                trending.sort = opt.key;
                trending.resetPagination();
              "
            >
              {{ opt.label }}
            </button>
          </div>
        </div>

        <div class="trending-hero-meta">
          <span class="trending-range-badge">{{ activeRangeLabel }}</span>
          <span v-if="trending.sort === 'pct' && trending.sectionMode === 'rising'" class="trending-guard-note">
            增长率榜已启用基数保护（旧基线 ≥ {{ (trending.data.minPctPrevViews / 10000).toFixed(0) }} 万且增量 ≥ {{ trending.data.minPctDelta.toLocaleString() }}）
          </span>
          <span v-else-if="activeWin?.available" class="trending-guard-note">
            共 {{ activeWin.eligibleCount.toLocaleString() }} 首正增长曲目（已自动隔离无旧基线新曲与负增量）
          </span>
        </div>

        <!-- 飙升榜 vs 新入库曲目 独立子视图切换 -->
        <div v-if="activeWin?.available" class="trending-mode-bar">
          <button
            type="button"
            class="trending-mode-btn"
            :class="{ 'is-active': trending.sectionMode === 'rising' }"
            @click="
              trending.sectionMode = 'rising';
              trending.resetPagination();
            "
          >
            热度飙升榜
            <span class="trending-mode-count">{{ trending.risingRaw.length.toLocaleString() }}</span>
          </button>
          <button
            type="button"
            class="trending-mode-btn"
            :class="{ 'is-active': trending.sectionMode === 'new' }"
            @click="
              trending.sectionMode = 'new';
              trending.resetPagination();
            "
          >
            本期新入库
            <span class="trending-mode-count">{{ trending.newEntriesRaw.length.toLocaleString() }}</span>
          </button>
        </div>
      </div>

      <!-- 不可用周期的友好提示 -->
      <div v-if="!activeWin?.available" class="trending-unavailable-box">
        <p class="trending-unavail-title">当前所选周期暂未解锁</p>
        <p class="trending-unavail-desc">
          {{ activeWin?.reason || "当前历史快照跨度尚未覆盖该周期，系统每日 10:23 自动采集后将逐步解锁。" }}
        </p>
        <p v-if="trending.data.snapshotDates.length > 0" class="trending-unavail-dates">
          已有快照日期：{{ trending.data.snapshotDates.join(" · ") }}
        </p>
      </div>

      <template v-else>
        <!-- 复用现有视觉语言的工具栏 -->
        <div class="trending-toolbar">
          <div class="trending-search-box">
            <input
              type="search"
              class="trending-search-input"
              :value="localSearch"
              placeholder="在热度榜中搜歌名或成员"
              autocomplete="off"
              @input="handleSearchInput"
              @compositionstart="onCompositionStart"
              @compositionend="handleSearchCompEnd"
            />
          </div>

          <div class="trending-filter-row">
            <select
              class="trending-select"
              aria-label="曲目类型"
              :value="trending.songType"
              @change="
                trending.songType = ($event.target as HTMLSelectElement).value as TrendingSongTypeFilter;
                trending.resetPagination();
              "
            >
              <option v-for="t in TYPE_OPTIONS" :key="t.key" :value="t.key">{{ t.label }}</option>
            </select>

            <select
              class="trending-select"
              aria-label="成员分部"
              :value="trending.branch"
              @change="
                trending.branch = ($event.target as HTMLSelectElement).value;
                trending.resetPagination();
              "
            >
              <option v-for="b in BRANCH_OPTIONS" :key="b.value" :value="b.value">
                {{ b.label }}
              </option>
            </select>

            <select
              class="trending-select"
              aria-label="KTV 字幕状态"
              :value="trending.ktvStatus"
              @change="
                trending.ktvStatus = ($event.target as HTMLSelectElement).value as TrendingKtvFilter;
                trending.resetPagination();
              "
            >
              <option v-for="k in KTV_OPTIONS" :key="k.value" :value="k.value">{{ k.label }}</option>
            </select>

            <button
              type="button"
              class="trending-chip"
              :class="{ 'is-active': trending.collapseVersions }"
              @click="
                trending.collapseVersions = !trending.collapseVersions;
                trending.resetPagination();
              "
            >
              {{ trending.collapseVersions ? "已折叠同曲版本" : "已展开全部版本" }}
            </button>

            <button
              v-if="hasActiveFilter"
              type="button"
              class="trending-reset-btn"
              @click="trending.resetFilters()"
            >
              重置筛选
            </button>
          </div>
        </div>

        <div class="trending-status-line">
          <span>
            当前展示 {{ trending.totalCount.toLocaleString() }} 首
            <template v-if="trending.collapsedExtraCount > 0">
              （另折叠 {{ trending.collapsedExtraCount.toLocaleString() }} 个同曲版本）
            </template>
          </span>
          <span v-if="trending.sectionMode === 'new'" class="trending-new-hint">
            无旧基线的新曲单独展示，不混入飙升增量排名
          </span>
        </div>

        <div
          class="song-list"
          :class="{ 'view-grid': ui.viewMode === 'grid' }"
          aria-live="polite"
        >
          <div v-if="trending.visibleSongs.length === 0" class="empty-state">
            {{
              trending.sectionMode === "new"
                ? "本期筛选范围内暂无新入库曲目"
                : "没有符合当前筛选条件的热度上涨曲目"
            }}
          </div>

          <SongRow
            v-for="(song, idx) in trending.visibleSongs"
            :key="song.id"
            :song="song"
            :rank="idx + 1"
            :queue-ids="visibleIds"
            :version-bundle="trending.collapsed.groupMap.get(song.id) ?? null"
          >
            <template #metric-extra>
              <div
                v-if="trending.entryById.get(song.id)?.isNew"
                class="trending-metric-row"
                :title="buildTrendTooltip(song, null, activeWin)"
                :aria-label="buildTrendTooltip(song, null, activeWin)"
              >
                <span class="trending-badge-new">NEW 新曲</span>
              </div>
              <div
                v-else-if="trending.entryById.get(song.id)?.stat"
                class="trending-metric-row"
                :title="buildTrendTooltip(song, trending.entryById.get(song.id)!.stat, activeWin)"
                :aria-label="buildTrendTooltip(song, trending.entryById.get(song.id)!.stat, activeWin)"
              >
                <span class="trending-badge-delta">
                  ▲
                  {{
                    trending.sort === "dailyAvg"
                      ? `${formatDeltaCompact(trending.entryById.get(song.id)!.stat!.dailyAvg)}/日`
                      : formatDeltaCompact(trending.entryById.get(song.id)!.stat!.delta)
                  }}
                </span>
                <span
                  v-if="formatPctBadge(trending.entryById.get(song.id)!.stat!.pct)"
                  class="trending-badge-pct"
                >
                  {{ formatPctBadge(trending.entryById.get(song.id)!.stat!.pct) }}
                </span>
              </div>
            </template>
          </SongRow>
        </div>

        <!-- 独立分页条 -->
        <div v-if="trending.remainingCount > 0" class="trending-pagination">
          <button type="button" class="trending-page-btn" @click="trending.loadMore()">
            加载更多（+{{ trending.nextBatchSize }} 首，剩余 {{ trending.remainingCount.toLocaleString() }} 首）
          </button>
          <button
            v-if="trending.canShowAll"
            type="button"
            class="trending-page-btn is-secondary"
            @click="trending.showAll()"
          >
            显示全部
          </button>
        </div>
      </template>
    </template>
  </section>
</template>

<style scoped>
.trending-root {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.trending-hero {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 16px 18px;
  border-radius: 16px;
  border: 1px solid var(--border, rgba(148, 163, 184, 0.22));
  background: var(--surface, rgba(255, 255, 255, 0.72));
}

.trending-hero-top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.trending-window-pills,
.trending-sort-pills,
.trending-mode-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.trending-pill {
  display: inline-flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
  padding: 7px 14px;
  border-radius: 12px;
  border: 1px solid var(--border, rgba(148, 163, 184, 0.28));
  background: transparent;
  color: var(--text, inherit);
  cursor: pointer;
  transition: border-color 0.16s ease, background-color 0.16s ease, transform 0.16s ease;
}

.trending-pill:hover {
  border-color: var(--accent, #27c7ff);
}

.trending-pill.is-active {
  border-color: var(--accent, #27c7ff);
  background: rgba(39, 199, 255, 0.14);
}

.trending-pill.is-unavailable {
  opacity: 0.62;
  border-style: dashed;
}

.trending-pill.is-unavailable.is-active {
  opacity: 1;
  border-style: solid;
  border-color: #f59e0b;
  background: rgba(245, 158, 11, 0.14);
}

.trending-pill-main {
  font-size: 13px;
  font-weight: 700;
  line-height: 1.2;
}

.trending-pill-sub {
  font-size: 11px;
  color: var(--text-muted, #64748b);
  line-height: 1.2;
}

.trending-chip {
  padding: 6px 12px;
  border-radius: 999px;
  border: 1px solid var(--border, rgba(148, 163, 184, 0.28));
  background: transparent;
  color: var(--text, inherit);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.16s ease, background-color 0.16s ease;
}

.trending-chip:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.trending-chip.is-active {
  border-color: var(--accent, #27c7ff);
  background: rgba(39, 199, 255, 0.16);
  color: var(--accent-strong, var(--accent, #0284c7));
}

.trending-hero-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  font-size: 12.5px;
  color: var(--text-muted, #64748b);
}

.trending-range-badge {
  display: inline-flex;
  align-items: center;
  padding: 3px 10px;
  border-radius: 999px;
  background: rgba(249, 115, 22, 0.14);
  color: #ea580c;
  font-weight: 700;
  font-size: 12px;
}

.trending-mode-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 13px;
  border-radius: 10px;
  border: 1px solid var(--border, rgba(148, 163, 184, 0.25));
  background: transparent;
  color: var(--text-muted, #64748b);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}

.trending-mode-btn.is-active {
  border-color: #f97316;
  background: rgba(249, 115, 22, 0.12);
  color: var(--text, inherit);
}

.trending-mode-count {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 999px;
  background: rgba(148, 163, 184, 0.18);
}

.trending-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.trending-search-box {
  flex: 1 1 220px;
  min-width: 180px;
}

.trending-search-input {
  width: 100%;
  padding: 8px 12px;
  border-radius: 10px;
  border: 1px solid var(--border, rgba(148, 163, 184, 0.28));
  background: var(--surface, rgba(255, 255, 255, 0.72));
  color: var(--text, inherit);
  font-size: 13.5px;
}

.trending-filter-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.trending-select {
  padding: 7px 10px;
  border-radius: 10px;
  border: 1px solid var(--border, rgba(148, 163, 184, 0.28));
  background: var(--surface, rgba(255, 255, 255, 0.72));
  color: var(--text, inherit);
  font-size: 12.5px;
}

.trending-reset-btn {
  padding: 6px 10px;
  border-radius: 8px;
  border: 1px dashed var(--border, rgba(148, 163, 184, 0.4));
  background: transparent;
  color: var(--text-muted, #64748b);
  font-size: 12px;
  cursor: pointer;
}

.trending-status-line {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 12.5px;
  color: var(--text-muted, #64748b);
}

.trending-new-hint {
  color: #0284c7;
}

.trending-metric-row {
  display: inline-flex;
  align-items: center;
  justify-content: flex-end;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 3px;
  cursor: help;
}

.trending-badge-delta {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 1px 7px;
  border-radius: 999px;
  background: rgba(249, 115, 22, 0.15);
  color: #ea580c;
  font-size: 11.5px;
  font-weight: 700;
  white-space: nowrap;
}

.trending-badge-pct {
  display: inline-flex;
  align-items: center;
  padding: 1px 6px;
  border-radius: 999px;
  background: rgba(16, 185, 129, 0.14);
  color: #059669;
  font-size: 11px;
  font-weight: 700;
  white-space: nowrap;
}

.trending-badge-new {
  display: inline-flex;
  align-items: center;
  padding: 1px 7px;
  border-radius: 999px;
  background: rgba(14, 165, 233, 0.16);
  color: #0284c7;
  font-size: 11px;
  font-weight: 700;
  white-space: nowrap;
}

.trending-unavailable-box,
.trending-error-box {
  padding: 28px 20px;
  border-radius: 14px;
  border: 1px solid var(--border, rgba(148, 163, 184, 0.24));
  background: var(--surface, rgba(255, 255, 255, 0.72));
  text-align: center;
}

.trending-unavail-title,
.trending-error-title {
  margin: 0 0 8px;
  font-size: 15px;
  font-weight: 700;
}

.trending-unavail-desc,
.trending-error-desc,
.trending-unavail-dates {
  margin: 0 0 8px;
  font-size: 13px;
  color: var(--text-muted, #64748b);
}

.trending-retry-btn,
.trending-page-btn {
  padding: 8px 18px;
  border-radius: 999px;
  border: 1px solid var(--accent, #27c7ff);
  background: transparent;
  color: var(--accent, #27c7ff);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}

.trending-retry-btn:hover,
.trending-page-btn:hover {
  background: var(--accent, #27c7ff);
  color: #fff;
}

.trending-pagination {
  display: flex;
  justify-content: center;
  gap: 10px;
  padding: 10px 0 6px;
}

.trending-page-btn.is-secondary {
  border-color: var(--border, rgba(148, 163, 184, 0.35));
  color: var(--text-muted, #64748b);
}
</style>
