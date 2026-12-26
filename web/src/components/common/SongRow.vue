<script setup lang="ts">
import VideoCover from "@/components/common/VideoCover.vue";
import { computed } from "vue";
import { formatCompactViews, formatDuration, padRank } from "@/domain/format";
import type { VersionGroupEntry } from "@/domain/ranking/collapse";
import { shouldDisplayZh } from "@/domain/search";
import { useCatalogStore } from "@/stores/catalog";
import { useMembersStore } from "@/stores/members";
import { useStageStore } from "@/stores/stage";
import { useUiStore } from "@/stores/ui";
import type { Song } from "@/types";
import AvatarBadge from "./AvatarBadge.vue";
import SongKtvBadge from "./SongKtvBadge.vue";
import VersionBadge from "./VersionBadge.vue";

const props = withDefaults(
  defineProps<{
    song: Song;
    rank: number;
    hideRank?: boolean;
    hideSelfMemberId?: string;
    hideKtvBadge?: boolean;
    versionBundle?: VersionGroupEntry | null;
    queueIds?: readonly string[];
    enableStagePlay?: boolean;
  }>(),
  {
    hideRank: false,
    hideSelfMemberId: "",
    hideKtvBadge: false,
    versionBundle: null,
    queueIds: undefined,
    enableStagePlay: true,
  }
);

const catalog = useCatalogStore();
const membersStore = useMembersStore();
const stage = useStageStore();
const ui = useUiStore();

const isPlaying = computed(() => props.enableStagePlay && stage.playingSongId === props.song.id);

const ytUrl = computed(() => `https://www.youtube.com/watch?v=${encodeURIComponent(props.song.id)}`);
const thumbUrl = computed(
  () => `https://i.ytimg.com/vi/${encodeURIComponent(props.song.id)}/mqdefault.jpg`
);
const durationText = computed(() => formatDuration(props.song.duration));
const exactViewsText = computed(
  () => `${Number(props.song.views).toLocaleString("en-US")} 次播放`
);
const showZh = computed(() => shouldDisplayZh(props.song, props.song._zhTitle));

const rankClass = computed(() => {
  if (props.rank === 1) return "rank-num rank-1";
  if (props.rank === 2) return "rank-num rank-2";
  if (props.rank === 3) return "rank-num rank-3";
  return "rank-num";
});

const penlight = computed(() => {
  const ids = props.song.members || [];
  if (props.song.isCollab) {
    if (ids.length === 2) {
      const c1 = catalog.getMemberColor(ids[0]!) || "var(--collab)";
      const c2 = catalog.getMemberColor(ids[1]!) || "var(--accent)";
      return {
        cls: "is-collab is-duo",
        style: { "--row-color": c1, "--row-color-2": c2 },
      };
    }
    return {
      cls: "is-collab",
      style: { "--row-color": "var(--collab)" },
    };
  }
  const primaryId = props.song.soloMember || ids[0];
  const c = primaryId ? catalog.getMemberColor(primaryId) : "";
  return {
    cls: "",
    style: c ? { "--row-color": c } : undefined,
  };
});

const visibleMemberIds = computed(() => {
  const raw = props.song.members || [];
  return props.hideSelfMemberId
    ? raw.filter((mid) => mid !== props.hideSelfMemberId)
    : raw;
});

const memberChips = computed(() =>
  visibleMemberIds.value.slice(0, 4).map((mid) => {
    const m = catalog.membersById.get(mid);
    const name = m ? m.zhName || m.name : mid;
    const color = catalog.getMemberColor(mid);
    return {
      id: mid,
      name,
      color,
      avatar: catalog.getMemberAvatarUrl(mid),
    };
  })
);

const extraMemberCount = computed(() => Math.max(0, visibleMemberIds.value.length - 4));
const extraVersionCount = computed(() => props.versionBundle?.others.length ?? 0);

function openVersionPop(e: MouseEvent): void {
  const el = e.currentTarget as HTMLElement | null;
  if (!el || !props.versionBundle) return;
  ui.openVersionPopover(props.song.id, props.versionBundle, el);
}
</script>

<template>
  <article
    class="song-row"
    :class="[penlight.cls, rank <= 3 ? `is-top-${rank}` : '', { 'vb-is-playing': isPlaying }]"
    :style="penlight.style"
    :data-vb-song="enableStagePlay ? song.id : undefined"
  >
    <div class="rank-col">
      <span :class="rankClass">{{ hideRank ? "—" : padRank(rank) }}</span>
    </div>

    <a
      class="thumb-link"
      :href="ytUrl"
      target="_blank"
      rel="noopener noreferrer"
      :aria-label="`在 YouTube 打开 ${song.title}`"
    >
      <VideoCover :src="thumbUrl" :alt="song.title" />
      <span class="thumb-play" aria-hidden="true">
        <svg viewBox="0 0 24 24" width="24" height="24" fill="currentColor" aria-hidden="true">
          <polygon points="7,4 21,12 7,20" />
        </svg>
      </span>
      <span v-if="durationText" class="duration-tag">{{ durationText }}</span>
      <button
        v-if="enableStagePlay"
        type="button"
        class="vb-dock-trigger"
        :data-vb-play="song.id"
        title="迷你舞台连播"
        aria-label="迷你舞台连播"
        @click.prevent.stop="stage.playSong(song.id, queueIds)"
      >
        <span v-if="isPlaying" class="vb-eq" aria-hidden="true"><i /><i /><i /></span>
        <svg v-else viewBox="0 0 14 14" width="12" height="12" fill="currentColor" aria-hidden="true">
          <polygon points="3,2 12,7 3,12" />
        </svg>
      </button>
    </a>

    <div class="song-info">
      <a
        class="song-title"
        :href="ytUrl"
        target="_blank"
        rel="noopener noreferrer"
        :title="song.title"
      >
        {{ song.title }}
      </a>
      <div v-if="showZh" class="song-zh-line">{{ song._zhTitle }}</div>

      <div class="meta-tags">
        <span v-if="song.type === 'original'" class="badge badge-original">原创</span>
        <span v-else class="badge badge-cover">翻唱</span>

        <span v-if="song.isCollab" class="badge badge-collab-ico" title="合作作品" aria-label="合作作品">
          <svg class="ui-ico" viewBox="0 0 18 14" width="13" height="11" fill="none" aria-hidden="true">
            <circle cx="6.2" cy="4.4" r="2.2" stroke="currentColor" stroke-width="1.5" />
            <circle cx="12.2" cy="4.8" r="1.9" stroke="currentColor" stroke-width="1.5" />
            <path
              d="M2.2 12.2c.5-2.1 1.9-3.1 4-3.1s3.5 1 4 3.1M10.8 9.4c1.9.1 3.3 1 3.8 2.8"
              stroke="currentColor"
              stroke-width="1.5"
              stroke-linecap="round"
            />
          </svg>
        </span>

        <VersionBadge :song="song" />

        <button
          v-if="extraVersionCount > 0"
          type="button"
          class="badge badge-ver-group"
          :data-ver-pop="song.id"
          :title="`查看同曲其他 ${extraVersionCount} 个版本`"
          @click.stop="openVersionPop"
        >
          +{{ extraVersionCount }} 版本
        </button>

        <SongKtvBadge v-if="!hideKtvBadge" :song-id="song.id" />

        <template v-if="memberChips.length > 0">
          <button
            v-for="chip in memberChips"
            :key="chip.id"
            type="button"
            class="member-chip"
            :data-open-member="chip.id"
            :style="chip.color ? { '--chip-color': chip.color } : undefined"
            @click="membersStore.openMember(chip.id, 'solo')"
          >
            <AvatarBadge :url="chip.avatar" :label="chip.name" :color="chip.color" size-class="av-chip" />
            <span>{{ chip.name }}</span>
          </button>
          <span
            v-if="extraMemberCount > 0"
            class="badge badge-more"
            :title="`共 ${visibleMemberIds.length} 位成员参与`"
          >
            +{{ extraMemberCount }}
          </span>
        </template>
        <span v-else-if="!hideSelfMemberId && song.channel" class="badge badge-more">
          {{ song.channel }}
        </span>
      </div>
    </div>

    <div class="views-col" :title="exactViewsText">
      <div class="views-main">
        <svg class="ui-ico" viewBox="0 0 14 14" width="11" height="11" fill="currentColor" aria-hidden="true">
          <polygon points="3,2 12,7 3,12" />
        </svg>
        <span>{{ formatCompactViews(song.views) }}</span>
      </div>
      <slot name="metric-extra" />
      <div v-if="song.publishDate" class="publish-date">
        <svg class="ui-ico" viewBox="0 0 16 16" width="12" height="12" fill="none" aria-hidden="true">
          <rect x="2.2" y="3.2" width="11.6" height="10.4" rx="1.6" stroke="currentColor" stroke-width="1.4" />
          <path d="M5.2 1.8v2.6M10.8 1.8v2.6M2.2 6.8h11.6" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" />
        </svg>
        <span>{{ song.publishDate }}</span>
      </div>
    </div>
  </article>
</template>
