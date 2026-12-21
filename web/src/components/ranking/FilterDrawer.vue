<script setup lang="ts">
import { useRankingStore } from "@/stores/ranking";
import type { CollabScopeFilter, KtvStatusFilter, SongTypeFilter } from "@/domain/ranking/filter";

const ranking = useRankingStore();

function onBranch(e: Event): void {
  ranking.branch = (e.target as HTMLSelectElement).value;
  ranking.resetPagination();
}
function onCollab(e: Event): void {
  ranking.collab = (e.target as HTMLSelectElement).value as CollabScopeFilter;
  ranking.resetPagination();
}
function onCollabType(e: Event): void {
  ranking.collabType = (e.target as HTMLSelectElement).value as SongTypeFilter;
  ranking.resetPagination();
}
function onKtvStatus(e: Event): void {
  ranking.ktvStatus = (e.target as HTMLSelectElement).value as KtvStatusFilter;
  ranking.resetPagination();
}
function onMinViews(e: Event): void {
  ranking.minViews = Number((e.target as HTMLSelectElement).value) || 0;
  ranking.resetPagination();
}
function onVersionMode(e: Event): void {
  ranking.collapseVersions = (e.target as HTMLSelectElement).value !== "flat";
  ranking.resetPagination();
}
</script>

<template>
  <div
    id="rankingFilterDrawer"
    class="collapse-drawer"
    :class="{ 'is-open': ranking.filterDrawerOpen }"
    :aria-hidden="!ranking.filterDrawerOpen"
  >
    <div class="collapse-inner">
      <div class="filter-drawer-row">
        <div class="filter-group">
          <select id="branchFilter" aria-label="分部筛选" :value="ranking.branch" @change="onBranch">
            <option value="ALL">全部分部</option>
            <option value="JP">JP</option>
            <option value="DEV_IS">DEV_IS</option>
            <option value="ID">ID</option>
            <option value="EN">EN</option>
          </select>

          <select
            id="collabFilter"
            :class="{ hidden: ranking.isCollabTab }"
            aria-label="作品属性筛选"
            :value="ranking.collab"
            @change="onCollab"
          >
            <option value="ALL">单人 + 合作</option>
            <option value="SOLO">仅单人</option>
            <option value="COLLAB">仅合作</option>
          </select>

          <select
            id="collabTypeFilter"
            :class="{ hidden: !ranking.isCollabTab }"
            aria-label="合作作品类型筛选"
            :value="ranking.collabType"
            @change="onCollabType"
          >
            <option value="ALL">原创 + 翻唱</option>
            <option value="original">仅原创</option>
            <option value="cover">仅翻唱</option>
          </select>

          <select
            id="ktvStatusFilter"
            aria-label="KTV 字幕覆盖状态"
            :value="ranking.ktvStatus"
            @change="onKtvStatus"
          >
            <option value="ALL">KTV 全部</option>
            <option value="missing">未做 KTV</option>
            <option value="other">仅有他版</option>
            <option value="exact">已有同版</option>
          </select>

          <select
            id="minViewsFilter"
            aria-label="播放量门槛"
            :value="String(ranking.minViews)"
            @change="onMinViews"
          >
            <option value="0">全部播放</option>
            <option value="1000000">1M+</option>
            <option value="5000000">5M+</option>
            <option value="10000000">10M+</option>
            <option value="30000000">30M+</option>
          </select>

          <select
            id="versionModeFilter"
            aria-label="同曲版本显示"
            :value="ranking.collapseVersions ? 'collapse' : 'flat'"
            @change="onVersionMode"
          >
            <option value="collapse">折叠同曲版本</option>
            <option value="flat">平铺全部版本</option>
          </select>
        </div>

        <button
          id="resetFiltersBtn"
          class="reset-btn"
          :class="{ hidden: !ranking.hasActiveFilter }"
          type="button"
          aria-label="重置筛选"
          @click="ranking.resetFilters()"
        >
          <svg viewBox="0 0 16 16" width="13" height="13" fill="none" aria-hidden="true">
            <path
              d="M3 8a5 5 0 1 1 1.5 3.6M3 8V4.8M3 8h3.2"
              stroke="currentColor"
              stroke-width="1.6"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
          </svg>
          <span>清空</span>
        </button>
      </div>
    </div>
  </div>
</template>
