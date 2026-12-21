<script setup lang="ts">
import VideoCover from "@/components/common/VideoCover.vue";
import { computed } from "vue";
import AvatarBadge from "@/components/common/AvatarBadge.vue";
import { formatCompactViews, formatDuration } from "@/domain/format";
import { KTV_GAP_TIERS, MAX_KTV_GAPS } from "@/domain/ktv/gaps";
import { parseKtvPerformer } from "@/domain/ktv/helpers";
import { useCatalogStore } from "@/stores/catalog";
import { useKtvStore } from "@/stores/ktv";
import { useUiStore } from "@/stores/ui";

const catalog = useCatalogStore();
const ktv = useKtvStore();
const ui = useUiStore();

const totalCount = computed(() => ktv.gapSongs.length);
const shownItems = computed(() => ktv.gapSongs.slice(0, MAX_KTV_GAPS));

const performerLabel = computed(() => {
  const parsed = parseKtvPerformer(ui.ktvPerformer);
  if (parsed.scope === "all") return "";
  if (parsed.scope === "member") {
    const m = catalog.membersById.get(parsed.key);
    return m ? m.zhName || m.name || parsed.key : parsed.key;
  }
  return parsed.key;
});

function getYoutubeUrl(songId: string): string {
  return `https://www.youtube.com/watch?v=${encodeURIComponent(songId)}`;
}

function getThumbUrl(songId: string): string {
  return `https://i.ytimg.com/vi/${encodeURIComponent(songId)}/mqdefault.jpg`;
}

function getMemberBadges(memberIds: readonly string[]) {
  return memberIds.slice(0, 4).map((mid) => {
    const m = catalog.membersById.get(mid);
    return {
      id: mid,
      label: m ? m.zhName || m.name : mid,
      color: catalog.getMemberColor(mid),
      avatarUrl: catalog.getMemberAvatarUrl(mid),
    };
  });
}
</script>

<template>
  <section v-if="!catalog.coverage" class="ktv-picker-section ktv-picker-gaps-section" role="status">
    字幕覆盖数据暂不可用。
  </section>
  <section v-else class="ktv-picker-section ktv-picker-gaps-section" aria-label="热门缺口">
    <div class="ktv-picker-sec-head">
      <div class="ktv-gaps-head-left">
        <h3 class="ktv-picker-sec-title">热门缺口</h3>
        <span class="ktv-picker-sec-count">{{ totalCount.toLocaleString() }} 首</span>
        <span v-if="performerLabel" class="ktv-gaps-scope-tag">
          <span>{{ performerLabel }}</span>
          <button
            type="button"
            class="ktv-gaps-scope-clear"
            title="清除演唱者筛选"
            @click="ktv.clearPerformer()"
          >
            看全部
          </button>
        </span>
      </div>
    </div>

    <div class="ktv-sub-bar">
      <div class="ktv-sub-bar-inner">
        <div class="ktv-sub-pills" role="group" aria-label="缺口播放量门槛">
          <button
            v-for="tier in KTV_GAP_TIERS"
            :key="tier.min"
            type="button"
            class="ktv-sub-pill"
            :class="{ active: ktv.gapMinViews === tier.min }"
            :data-ktv-gap-min="tier.min"
            @click="ktv.gapMinViews = tier.min"
          >
            {{ tier.label }}
          </button>
        </div>

        <div class="ktv-sub-actions">
          <button
            type="button"
            class="ktv-sub-pill"
            :class="{ active: ktv.gapIncludeOther }"
            data-ktv-gap-other="1"
            :aria-pressed="ktv.gapIncludeOther"
            @click="ktv.gapIncludeOther = !ktv.gapIncludeOther"
          >
            含仅有他版
          </button>
          <button
            type="button"
            class="ktv-gap-jump"
            :data-open-gap-min="ktv.gapMinViews"
            @click="ktv.openRankingGaps(ktv.gapMinViews)"
          >
            在主榜查看
          </button>
        </div>
      </div>
    </div>

    <div v-if="shownItems.length === 0" class="empty-state ktv-picker-empty">
      没有匹配的歌曲。
    </div>

    <div v-else class="ktv-gap-list">
      <article v-for="(item, idx) in shownItems" :key="item.song.id" class="ktv-gap-row">
        <span class="ktv-gap-rank">{{ idx + 1 }}</span>
        <a
          class="ktv-gap-thumb"
          :href="getYoutubeUrl(item.song.id)"
          target="_blank"
          rel="noopener noreferrer"
        >
          <VideoCover :src="getThumbUrl(item.song.id)" :alt="item.song.title" />
          <span v-if="item.song.duration && item.song.duration > 0" class="duration-tag">
            {{ formatDuration(item.song.duration) }}
          </span>
        </a>

        <div class="ktv-gap-main">
          <a
            class="ktv-gap-title"
            :href="getYoutubeUrl(item.song.id)"
            target="_blank"
            rel="noopener noreferrer"
            :title="item.song.title"
          >
            {{ item.song.title }}
          </a>
          <div v-if="item.song._zhTitle" class="ktv-gap-zh">{{ item.song._zhTitle }}</div>
          <div class="ktv-gap-tags">
            <span v-if="item.ktvStatus === 'other'" class="badge badge-ktv-other">仅有他版</span>
            <span v-else class="badge badge-ktv-missing">未做 KTV</span>

            <span v-if="item.song.type === 'original'" class="badge badge-orig">原创</span>
            <span v-else class="badge badge-cover">翻唱</span>

            <span
              v-for="mb in getMemberBadges(item.song.members || [])"
              :key="mb.id"
              class="ktv-gap-member"
            >
              <AvatarBadge
                :url="mb.avatarUrl"
                :label="mb.label"
                :color="mb.color"
                size-class="av-chip"
              />
              <span>{{ mb.label }}</span>
            </span>
            <span v-if="(item.song.members || []).length > 4" class="ktv-gap-member-more">
              +{{ item.song.members.length - 4 }}
            </span>
          </div>
        </div>

        <div class="ktv-gap-side">
          <div class="ktv-gap-views">{{ formatCompactViews(item.song.views || 0) }}</div>
          <div class="ktv-gap-date">{{ item.song.publishDate || "" }}</div>
          <a
            class="ktv-gap-yt-btn"
            :href="getYoutubeUrl(item.song.id)"
            target="_blank"
            rel="noopener noreferrer"
          >
            <span>YouTube</span>
            <svg class="ui-ico" viewBox="0 0 14 14" width="12" height="12" fill="none" aria-hidden="true">
              <path d="M5.5 3H11v5.5M11 3L4 10" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
          </a>
        </div>
      </article>

      <div v-if="totalCount > MAX_KTV_GAPS" class="ktv-gap-tail">
        这里只显示前 {{ MAX_KTV_GAPS }} 首，可在主榜查看全部 {{ totalCount }} 首。
      </div>
    </div>
  </section>
</template>

<style scoped>
.ktv-gap-list {
  gap: 0;
}
.ktv-gap-row {
  padding-inline: 0;
  border: 0;
  border-bottom: 1px solid var(--line);
  border-radius: 0;
  background: none;
}
.ktv-gap-row:hover {
  background: var(--surface-2);
}
@media (max-width: 480px) {
  .ktv-gap-row { grid-template-columns: 22px 78px minmax(0, 1fr); gap: 8px; }
  .ktv-gap-title {
    display: -webkit-box;
    white-space: normal;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    overflow-wrap: anywhere;
  }
  .ktv-gap-tags { flex-wrap: wrap; }
}

.ktv-gaps-head-left {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.ktv-gaps-scope-tag {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 12px;
  background: var(--surface-subtle, rgba(127, 127, 127, 0.12));
  color: var(--text-muted, inherit);
}

.ktv-gaps-scope-clear {
  border: none;
  background: transparent;
  color: var(--accent, #2563eb);
  cursor: pointer;
  font-size: 12px;
  padding: 0 2px;
}

.ktv-gaps-scope-clear:hover {
  text-decoration: underline;
}
</style>
