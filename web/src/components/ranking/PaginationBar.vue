<script setup lang="ts">
import { useRankingStore } from "@/stores/ranking";

const ranking = useRankingStore();
</script>

<template>
  <div id="paginationBar" class="pagination-bar" :class="{ hidden: ranking.remainingCount === 0 }">
    <button id="loadMoreBtn" class="primary-btn" type="button" @click="ranking.loadMore()">
      再看 {{ ranking.nextBatchSize }} 首
    </button>
    <button
      id="showAllBtn"
      class="ghost-btn"
      :class="{ hidden: !ranking.canShowAll }"
      type="button"
      @click="ranking.showAll()"
    >
      展开全部
    </button>
  </div>
</template>
