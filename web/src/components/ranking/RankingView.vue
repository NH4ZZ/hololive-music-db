<script setup lang="ts">
import SongRow from "@/components/common/SongRow.vue";
import { useRankingStore } from "@/stores/ranking";
import { useUiStore } from "@/stores/ui";
import FilterDrawer from "./FilterDrawer.vue";
import PaginationBar from "./PaginationBar.vue";
import RankingStatusBar from "./RankingStatusBar.vue";
import RankingToolbar from "./RankingToolbar.vue";

const ranking = useRankingStore();
const ui = useUiStore();
</script>

<template>
  <section id="rankingView" class="stage-view">
    <RankingToolbar />
    <FilterDrawer />
    <RankingStatusBar />

    <div
      id="songList"
      class="song-list"
      :class="{ 'view-grid': ui.viewMode === 'grid' }"
      aria-live="polite"
    >
      <div v-if="ranking.visibleItems.length === 0" class="empty-state">没找到相关歌曲</div>
      <SongRow
        v-for="(song, idx) in ranking.visibleItems"
        :key="song.id"
        :song="song"
        :rank="idx + 1"
        :version-bundle="ranking.collapsed.groupMap.get(song.id) ?? null"
      />
    </div>

    <PaginationBar />
  </section>
</template>
