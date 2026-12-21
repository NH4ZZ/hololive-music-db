<script setup lang="ts">
import { computed } from "vue";
import { useCatalogStore } from "@/stores/catalog";
import { useKtvStore } from "@/stores/ktv";
import type { KtvCoverageTierStats } from "@/types";

const catalog = useCatalogStore();
const ktv = useKtvStore();

interface TierDef {
  key: string;
  label: string;
  minViews: number;
}

const TIER_DEFS: readonly TierDef[] = [
  { key: "all", label: "全库", minViews: 0 },
  { key: "30m", label: "30M+", minViews: 30_000_000 },
  { key: "10m", label: "10M+", minViews: 10_000_000 },
  { key: "5m", label: "5M+", minViews: 5_000_000 },
  { key: "1m", label: "1M+", minViews: 1_000_000 },
];

const EMPTY_TIER: KtvCoverageTierStats = { total: 0, exact: 0, other: 0, missing: 0 };

const tiers = computed(() => catalog.coverage?.summary?.tiers ?? null);

function fmtPct(t: KtvCoverageTierStats | undefined): string {
  return t && t.total ? ((t.exact / t.total) * 100).toFixed(1) : "0.0";
}

const tAll = computed(() => tiers.value?.all ?? EMPTY_TIER);
const t30 = computed(() => tiers.value?.["30m"] ?? EMPTY_TIER);
const t10 = computed(() => tiers.value?.["10m"] ?? EMPTY_TIER);

const tierCells = computed(() => {
  const map = tiers.value;
  if (!map) return [];
  return TIER_DEFS.map((d) => {
    const t = map[d.key] ?? EMPTY_TIER;
    const exactPct = t.total ? (t.exact / t.total) * 100 : 0;
    const otherPct = t.total ? (t.other / t.total) * 100 : 0;
    return {
      ...d,
      stats: t,
      exactPctText: exactPct.toFixed(1),
      exactWidth: `${exactPct.toFixed(2)}%`,
      otherWidth: `${otherPct.toFixed(2)}%`,
    };
  });
});
</script>

<template>
  <div
    v-if="tiers"
    id="ktvCoverageStrip"
    class="ktv-coverage-strip"
    :class="{ 'is-collapsed': !ktv.covExpanded }"
    aria-label="KTV 字幕曲库覆盖率"
  >
    <button
      type="button"
      class="ktv-cov-summary-bar"
      data-ktv-cov-toggle="1"
      :aria-expanded="ktv.covExpanded"
      @click="ktv.covExpanded = !ktv.covExpanded"
    >
      <span class="ktv-cov-summary-left">
        <span class="ktv-cov-title">曲库字幕覆盖</span>
        <span class="ktv-cov-brief">
          <span>
            全库 <strong>{{ fmtPct(tAll) }}%</strong><em>({{ tAll.exact }}/{{ tAll.total }})</em>
          </span>
          <span class="ktv-cov-sep">·</span>
          <span>30M+ <strong>{{ fmtPct(t30) }}%</strong></span>
          <span class="ktv-cov-sep">·</span>
          <span>10M+ <strong>{{ fmtPct(t10) }}%</strong></span>
        </span>
      </span>
      <span class="ktv-cov-toggle-hint">
        <span>{{ ktv.covExpanded ? "收起详情" : "展开 5 档详情" }}</span>
        <svg class="ktv-cov-chevron" viewBox="0 0 16 16" width="13" height="13" fill="none" aria-hidden="true">
          <path d="M4 6l4 4 4-4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
      </span>
    </button>

    <div v-show="ktv.covExpanded" class="ktv-cov-details">
      <div class="ktv-cov-top">
        <div class="ktv-cov-legend">
          <span><i class="dot-exact" />同版</span>
          <span><i class="dot-other" />他版</span>
        </div>
        <button
          type="button"
          class="ktv-gap-jump"
          data-open-gap-min="10000000"
          @click="ktv.openRankingGaps(10_000_000)"
        >
          去主榜看 10M+ 缺口
        </button>
      </div>
      <div class="ktv-tier-grid">
        <button
          v-for="cell in tierCells"
          :key="cell.key"
          type="button"
          class="ktv-tier-cell"
          :data-open-gap-min="cell.minViews"
          :title="`查看 ${cell.label} 档位未做同版 KTV 的曲目（待补 ${cell.stats.missing} 首）`"
          @click="ktv.openRankingGaps(cell.minViews)"
        >
          <div class="ktv-tier-head">
            <span class="ktv-tier-label">{{ cell.label }}</span>
            <span class="ktv-tier-pct">{{ cell.exactPctText }}%</span>
          </div>
          <div class="ktv-tier-bar" aria-hidden="true">
            <i class="bar-exact" :style="{ width: cell.exactWidth }" />
            <i class="bar-other" :style="{ width: cell.otherWidth }" />
          </div>
          <div class="ktv-tier-nums">
            <span>同版 <strong>{{ cell.stats.exact }}</strong>/{{ cell.stats.total }}</span>
            <span>缺口 <strong>{{ cell.stats.missing }}</strong></span>
          </div>
        </button>
      </div>
    </div>
  </div>
</template>
