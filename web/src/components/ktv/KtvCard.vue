<script setup lang="ts">
import VideoCover from "@/components/common/VideoCover.vue";
import { computed } from "vue";
import { formatCompactViews, formatDuration, normalizeKtvDate } from "@/domain/format";
import {
  getBiliSpaceUrl,
  getKtvVideoUrl,
  normalizeKtvCoverUrl,
} from "@/domain/ktv/helpers";
import { getKtvLangVersionTag } from "@/domain/ktv/versionGroup";
import { useKtvStore } from "@/stores/ktv";
import { useModerationStore } from "@/stores/moderation";
import type { KtvVideo } from "@/types";

const props = defineProps<{
  video: KtvVideo;
}>();

const moderation = useModerationStore();
const ktv = useKtvStore();

const visibility = computed(() => moderation.getVideoVisibility(props.video));
const videoUrl = computed(() => getKtvVideoUrl(props.video));
const coverUrl = computed(() => normalizeKtvCoverUrl(props.video.cover));
const durationText = computed(() =>
  typeof props.video.duration === "number"
    ? formatDuration(props.video.duration)
    : props.video.duration || ""
);
const pubDate = computed(() => normalizeKtvDate(props.video.publishDate));
const spaceUrl = computed(() => getBiliSpaceUrl(props.video.uid));
const uploaderName = computed(() => props.video.uploader || `UID ${props.video.uid}`);
const langTag = computed(() => getKtvLangVersionTag(props.video));
const rejectButtonTitle = computed(() =>
  moderation.capabilities.realtime
    ? `立即全站剔除 ${props.video.bvid}`
    : `暂存剔除 ${props.video.bvid}`
);
const approveButtonTitle = computed(() =>
  moderation.capabilities.realtime
    ? `立即核验通过 ${props.video.bvid}`
    : `暂存核验通过 ${props.video.bvid}`
);

function handleCardOpen(e: MouseEvent): void {
  if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
  e.preventDefault();
  ktv.openVersionModal(props.video.bvid);
}
</script>

<template>
  <article
    class="ktv-card"
    :class="{ 'is-pending-review': visibility.isPendingReview }"
    :data-ktv-bvid="video.bvid"
    :data-ktv-pending="visibility.isPendingReview ? '1' : undefined"
  >
    <a
      class="ktv-thumb-wrap"
      :href="videoUrl"
      :data-ktv-card-open="video.bvid"
      target="_blank"
      rel="noopener noreferrer"
      :aria-label="`选择 B 站字幕版本：${video.title}`"
      @click="handleCardOpen"
    >
      <VideoCover :src="coverUrl" :alt="video.title" />
      <span v-if="langTag" class="ktv-card-lang-badge" :class="langTag.cls">{{ langTag.label }}</span>
      <span
        v-if="moderation.adminMode && visibility.isPendingReview"
        class="ktv-card-pending-badge"
        data-ktv-pending-badge="1"
        title="尚未核验，可在站长模式下通过或剔除"
      >
        待核验
      </span>
      <span v-if="durationText" class="duration-tag">{{ durationText }}</span>
    </a>

    <div class="ktv-card-body">
      <a
        class="ktv-title"
        :href="videoUrl"
        :data-ktv-card-open="video.bvid"
        target="_blank"
        rel="noopener noreferrer"
        :title="video.title"
        @click="handleCardOpen"
      >
        {{ video.title }}
      </a>

      <div class="ktv-meta-row">
        <a
          class="ktv-up-link"
          :href="spaceUrl"
          target="_blank"
          rel="noopener noreferrer"
          :title="uploaderName"
        >
          <span class="ktv-up-name">{{ uploaderName }}</span>
          <span v-if="visibility.isOwner" class="ktv-owner-tag">站长</span>
          <span
            v-else-if="visibility.isTrustedUploader"
            class="ktv-trusted-tag"
            title="已核验信任 UP 主"
          >
            信任
          </span>
        </a>
        <span class="ktv-meta-stat">
          <span v-if="video.views">{{ formatCompactViews(video.views) }} 次播放</span>
          <time v-if="pubDate">{{ pubDate }}</time>
        </span>
      </div>

      <div class="ktv-card-actions">
        <button
          type="button"
          class="ktv-card-act-btn"
          :data-ktv-user-hide="video.bvid"
          title="仅在当前浏览器隐藏此条"
          @click.stop="ktv.hideForUser(video.bvid)"
        >
          隐藏
        </button>
        <button
          v-if="moderation.adminMode && visibility.isPendingReview"
          type="button"
          class="ktv-card-act-btn is-approve"
          :data-ktv-admin-approve="video.bvid"
          :title="approveButtonTitle"
          @click.stop="ktv.stageAdminApprove(video.bvid)"
        >
          核验通过
        </button>
        <button
          v-if="moderation.adminMode"
          type="button"
          class="ktv-card-act-btn is-danger"
          :data-ktv-admin-reject="video.bvid"
          :title="rejectButtonTitle"
          @click.stop="ktv.stageAdminReject(video.bvid)"
        >
          全站剔除
        </button>
      </div>
    </div>
  </article>
</template>

<style scoped>
.ktv-card-pending-badge {
  position: absolute;
  right: 7px;
  top: 7px;
  z-index: 2;
  padding: 2px 7px;
  border-radius: 4px;
  font-size: 0.7rem;
  font-weight: 700;
  line-height: 1.3;
  letter-spacing: 0.02em;
  background: rgba(180, 83, 9, 0.9);
  color: #fffbeb;
  border: 1px solid rgba(253, 230, 138, 0.45);
  box-shadow: 0 2px 6px rgba(15, 23, 42, 0.25);
  pointer-events: none;
}

.ktv-meta-stat {
  display: inline-flex;
  gap: 10px;
}

.ktv-card-act-btn.is-approve {
  color: #047857;
  border-color: rgba(16, 185, 129, 0.4);
  background: rgba(16, 185, 129, 0.12);
}

.ktv-card-act-btn.is-approve:hover {
  background: rgba(16, 185, 129, 0.22);
  border-color: rgba(16, 185, 129, 0.65);
}

[data-theme="dark"] .ktv-card-act-btn.is-approve {
  color: #6ee7b7;
  border-color: rgba(52, 211, 153, 0.42);
  background: rgba(16, 185, 129, 0.16);
}

[data-theme="dark"] .ktv-card-act-btn.is-approve:hover {
  background: rgba(16, 185, 129, 0.28);
}
</style>
