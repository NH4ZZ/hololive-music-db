<script setup lang="ts">
import { formatCompactViews } from "@/domain/format";
import { getBiliSpaceUrl } from "@/domain/ktv/helpers";
import type { KtvUploaderGroup } from "@/domain/ktv/filter";
import { useKtvStore } from "@/stores/ktv";
import KtvCard from "./KtvCard.vue";

defineProps<{
  groups: readonly KtvUploaderGroup[];
}>();

const ktv = useKtvStore();
</script>

<template>
  <div id="ktvVideoGrid" class="ktv-uploader-groups">
    <section v-for="g in groups" :key="g.uid" class="ktv-up-section">
      <div class="ktv-up-section-head">
        <div class="ktv-up-section-title">
          <a
            class="ktv-up-section-name"
            :href="getBiliSpaceUrl(g.uid)"
            target="_blank"
            rel="noopener noreferrer"
          >
            {{ g.name }}
          </a>
          <span v-if="g.isOwner" class="ktv-owner-tag">站长</span>
          <span class="ktv-up-section-meta">
            {{ g.videos.length }} 条字幕 · 累计 {{ formatCompactViews(g.totalViews) }} 播放
          </span>
        </div>
        <button
          type="button"
          class="ktv-up-focus-btn"
          :data-ktv-uploader="g.uid"
          @click="ktv.selectUploader(g.uid)"
        >
          只看该 UP
        </button>
      </div>
      <div class="ktv-grid">
        <KtvCard v-for="v in g.videos" :key="v.bvid" :video="v" />
      </div>
    </section>
  </div>
</template>
