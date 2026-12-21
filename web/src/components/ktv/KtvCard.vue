<script setup lang="ts">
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
const isOwner = computed(() => moderation.ownerUids.has(String(props.video.uid)));
const langTag = computed(() => getKtvLangVersionTag(props.video));
const metaStat = computed(() => {
  const viewsPrefix = props.video.views ? `${formatCompactViews(props.video.views)} / ` : "";
  return `${viewsPrefix}${pubDate.value}`;
});

function handleCardOpen(e: MouseEvent): void {
  if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
  e.preventDefault();
  ktv.openVersionModal(props.video.bvid);
}
</script>

<template>
  <article class="ktv-card" :data-ktv-bvid="video.bvid">
    <a
      class="ktv-thumb-wrap"
      :href="videoUrl"
      :data-ktv-card-open="video.bvid"
      target="_blank"
      rel="noopener noreferrer"
      :aria-label="`选择 B 站字幕版本：${video.title}`"
      @click="handleCardOpen"
    >
      <img
        v-if="coverUrl"
        :src="coverUrl"
        :alt="video.title"
        loading="lazy"
        referrerpolicy="no-referrer"
      />
      <span v-if="langTag" class="ktv-card-lang-badge" :class="langTag.cls">{{ langTag.label }}</span>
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
          <span v-if="isOwner" class="ktv-owner-tag">站长</span>
        </a>
        <span class="ktv-meta-stat">{{ metaStat }}</span>
      </div>

      <div class="ktv-card-actions">
        <button
          type="button"
          class="ktv-card-act-btn"
          :data-ktv-user-hide="video.bvid"
          title="仅在当前浏览器隐藏此条"
          @click.stop="ktv.hideForUser(video.bvid)"
        >
          对我隐藏
        </button>
        <button
          v-if="moderation.adminMode"
          type="button"
          class="ktv-card-act-btn is-danger"
          :data-ktv-admin-reject="video.bvid"
          title="暂存全站剔除到 rejected_bvids"
          @click.stop="ktv.stageAdminReject(video.bvid)"
        >
          全站剔除
        </button>
      </div>
    </div>
  </article>
</template>
