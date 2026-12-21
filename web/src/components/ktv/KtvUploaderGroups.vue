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
          <span v-else-if="g.isTrusted" class="ktv-trusted-tag" title="已核验信任 UP 主">信任</span>
          <span
            v-if="g.pendingCount > 0"
            class="ktv-pending-tag"
            data-ktv-pending-badge="1"
            title="含外部 UP 主自动抓取待核验条目"
          >
            {{ g.pendingCount === g.videos.length ? "待核验" : `含 ${g.pendingCount} 条待核验` }}
          </span>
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

<style scoped>
.ktv-trusted-tag {
  font-size: 0.7rem;
  font-weight: 700;
  padding: 1px 5px;
  border-radius: 3px;
  background: rgba(16, 185, 129, 0.14);
  color: #047857;
  white-space: nowrap;
  flex-shrink: 0;
}

.ktv-pending-tag {
  font-size: 0.7rem;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 3px;
  background: rgba(217, 119, 6, 0.16);
  color: #b45309;
  border: 1px solid rgba(217, 119, 6, 0.35);
  white-space: nowrap;
  flex-shrink: 0;
}

:global([data-theme="dark"]) .ktv-trusted-tag {
  background: rgba(52, 211, 153, 0.18);
  color: #6ee7b7;
}

:global([data-theme="dark"]) .ktv-pending-tag {
  background: rgba(245, 158, 11, 0.2);
  color: #fcd34d;
  border-color: rgba(245, 158, 11, 0.42);
}
</style>
