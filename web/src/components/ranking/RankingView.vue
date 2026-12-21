<script setup lang="ts">
import { computed } from "vue";
import SongRow from "@/components/common/SongRow.vue";
import AnniversaryStrip from "@/components/stage/AnniversaryStrip.vue";
import MilestoneDivider from "@/components/stage/MilestoneDivider.vue";
import TopSpotlight from "@/components/stage/TopSpotlight.vue";
import { computeMilestoneInsertMap } from "@/domain/stage";
import { useRankingStore } from "@/stores/ranking";
import { useUiStore } from "@/stores/ui";
import FilterDrawer from "./FilterDrawer.vue";
import PaginationBar from "./PaginationBar.vue";
import RankingStatusBar from "./RankingStatusBar.vue";
import RankingToolbar from "./RankingToolbar.vue";

const ranking = useRankingStore();
const ui = useUiStore();

const hasSpotlight = computed(
  () =>
    ui.viewMode !== "grid" &&
    !ranking.hasActiveFilter &&
    ranking.visibleItems.length >= 3
);

const visibleIds = computed(() => ranking.visibleItems.map((s) => s.id));

const milestoneMap = computed(() =>
  computeMilestoneInsertMap(ranking.visibleItems, {
    enabled: ui.viewMode !== "grid" && ranking.sort === "views_desc",
    skipFirst: hasSpotlight.value ? 3 : 0,
  })
);
</script>

<template>
  <section id="rankingView" class="stage-view">
    <AnniversaryStrip />
    <RankingToolbar />
    <FilterDrawer />
    <RankingStatusBar />

    <TopSpotlight
      v-if="hasSpotlight"
      :songs="ranking.visibleItems.slice(0, 3)"
      :queue-ids="visibleIds"
      :group-map="ranking.collapsed.groupMap"
    />

    <div
      id="songList"
      class="song-list"
      :class="{ 'view-grid': ui.viewMode === 'grid', 'vb-has-spotlight': hasSpotlight }"
      aria-live="polite"
    >
      <div v-if="ranking.visibleItems.length === 0" class="empty-state">没找到相关歌曲</div>
      <template v-for="(song, idx) in ranking.visibleItems" :key="song.id">
        <MilestoneDivider
          v-if="milestoneMap.get(idx)"
          :milestone="milestoneMap.get(idx)!"
        />
        <SongRow
          :song="song"
          :rank="idx + 1"
          :queue-ids="visibleIds"
          :version-bundle="ranking.collapsed.groupMap.get(song.id) ?? null"
        />
      </template>
    </div>

    <PaginationBar />
  </section>
</template>
