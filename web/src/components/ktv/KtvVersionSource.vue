<script setup lang="ts">
import { computed } from "vue";
import { formatCompactViews } from "@/domain/format";
import { useModerationStore } from "@/stores/moderation";
import type { KtvVersionItem } from "./useKtvVersions";

const props = defineProps<{ item: KtvVersionItem; placement: "single" | "row" | "preview" }>();
const moderation = useModerationStore();
const preview = computed(() => props.placement === "preview");
</script>

<template>
  <component :is="preview ? 'span' : 'div'" :class="{ 'ktv-modal-author-row': !preview }">
    <span class="ktv-modal-author-label">来源</span>
    <span v-if="preview">{{ item.upName }}</span>
    <a
      v-else
      class="ktv-modal-up-link"
      :href="item.spaceUrl"
      target="_blank"
      rel="noopener noreferrer"
      @click.stop
    >
      {{ item.upName }}
    </a>
    <span v-if="item.isOwner" class="ktv-owner-tag">站长</span>
    <span v-else-if="item.isTrustedUploader" class="ktv-trusted-tag">信任</span>
    <span v-if="moderation.adminMode && item.isPendingReview" class="ktv-pending-tag" data-ktv-pending-badge="1">待核验</span>
  </component>

  <div v-if="placement === 'row'" class="ktv-modal-raw-title" :title="item.video.title">
    {{ item.video.title }}
  </div>

  <div :class="preview ? 'ktv-preview-stats' : 'ktv-modal-stats'">
    <span>
      <svg class="ui-ico" viewBox="0 0 16 16" width="13" height="13" fill="currentColor" aria-hidden="true">
        <path d="M4.5 3.2L13 8l-8.5 4.8V3.2z" />
      </svg>
      {{ formatCompactViews(item.video.views || 0) }} 播放
    </span>
    <span v-if="item.pubDate">
      <svg class="ui-ico" viewBox="0 0 16 16" width="12" height="12" fill="none" aria-hidden="true">
        <rect x="2.2" y="3.2" width="11.6" height="10.4" rx="1.6" stroke="currentColor" stroke-width="1.4" />
        <path d="M5.2 1.8v2.6M10.8 1.8v2.6M2.2 6.8h11.6" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" />
      </svg>
      {{ item.pubDate }}
    </span>
    <span v-if="!preview && item.dur">时长 {{ item.dur }}</span>
  </div>
</template>

<style scoped>
.ktv-preview-stats {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.ktv-preview-stats > span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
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

[data-theme="dark"] .ktv-pending-tag {
  background: rgba(245, 158, 11, 0.2);
  color: #fcd34d;
  border-color: rgba(245, 158, 11, 0.42);
}

[data-theme="dark"] .ktv-trusted-tag {
  background: rgba(52, 211, 153, 0.18);
  color: #6ee7b7;
}
</style>
