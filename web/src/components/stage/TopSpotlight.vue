<script setup lang="ts">
import VideoCover from "@/components/common/VideoCover.vue";
import { computed } from "vue";
import AvatarBadge from "@/components/common/AvatarBadge.vue";
import SongKtvBadge from "@/components/common/SongKtvBadge.vue";
import VersionBadge from "@/components/common/VersionBadge.vue";
import { formatCompactViews } from "@/domain/format";
import type { VersionGroupEntry } from "@/domain/ranking/collapse";
import { shouldDisplayZh } from "@/domain/search";
import { useCatalogStore } from "@/stores/catalog";
import { useMembersStore } from "@/stores/members";
import { useStageStore } from "@/stores/stage";
import { useUiStore } from "@/stores/ui";
import type { Song } from "@/types";

const props = defineProps<{
  songs: readonly Song[];
  queueIds: readonly string[];
  groupMap: ReadonlyMap<string, VersionGroupEntry>;
}>();

const catalog = useCatalogStore();
const membersStore = useMembersStore();
const stage = useStageStore();
const ui = useUiStore();

interface SpotlightCardModel {
  song: Song;
  rank: number;
  ytUrl: string;
  thumbUrl: string;
  spotStyle: Record<string, string> | undefined;
  showZh: boolean;
  exactViewsText: string;
  compactViews: string;
  bundle: VersionGroupEntry | null;
  extraVersions: number;
  singers: { id: string; name: string; color: string; avatar: string }[];
  isPlaying: boolean;
}

function buildCard(song: Song, rank: number, isPrimary: boolean): SpotlightCardModel {
  const primaryId = song.soloMember || song.members?.[0];
  const color = primaryId ? catalog.getMemberColor(primaryId) : "";
  const bundle = props.groupMap.get(song.id) ?? null;
  const singers = (song.members || []).slice(0, 2).map((mid) => {
    const m = catalog.membersById.get(mid);
    const name = m ? m.zhName || m.name : mid;
    return {
      id: mid,
      name,
      color: catalog.getMemberColor(mid) || "var(--accent)",
      avatar: catalog.getMemberAvatarUrl(mid),
    };
  });
  return {
    song,
    rank,
    ytUrl: `https://www.youtube.com/watch?v=${encodeURIComponent(song.id)}`,
    thumbUrl: isPrimary
      ? `https://i.ytimg.com/vi/${encodeURIComponent(song.id)}/hqdefault.jpg`
      : `https://i.ytimg.com/vi/${encodeURIComponent(song.id)}/mqdefault.jpg`,
    spotStyle: color ? { "--spot-color": color } : undefined,
    showZh: shouldDisplayZh(song, song._zhTitle),
    exactViewsText: `${Number(song.views).toLocaleString("en-US")} 次播放`,
    compactViews: formatCompactViews(song.views),
    bundle,
    extraVersions: bundle?.others.length ?? 0,
    singers,
    isPlaying: stage.playingSongId === song.id,
  };
}

const leadCard = computed<SpotlightCardModel | null>(() =>
  props.songs[0] ? buildCard(props.songs[0], 1, true) : null
);

const sideCards = computed<SpotlightCardModel[]>(() => {
  const out: SpotlightCardModel[] = [];
  if (props.songs[1]) out.push(buildCard(props.songs[1], 2, false));
  if (props.songs[2]) out.push(buildCard(props.songs[2], 3, false));
  return out;
});

function openVersionPop(e: MouseEvent, card: SpotlightCardModel): void {
  const el = e.currentTarget as HTMLElement | null;
  if (!el || !card.bundle) return;
  ui.openVersionPopover(card.song.id, card.bundle, el);
}
</script>

<template>
  <div v-if="leadCard && sideCards.length === 2" id="vbSpotlight" class="vb-spotlight">
    <article
      class="vb-spot-lead"
      :class="{ 'vb-is-playing': leadCard.isPlaying }"
      :data-vb-song="leadCard.song.id"
      :style="leadCard.spotStyle"
    >
      <div class="vb-lead-sleeve">
        <div class="vb-vinyl-disc" aria-hidden="true">
          <span class="vb-vinyl-label" />
        </div>
        <div class="vb-spot-cover">
          <a
            :href="leadCard.ytUrl"
            target="_blank"
            rel="noopener noreferrer"
            :aria-label="`在 YouTube 打开 ${leadCard.song.title}`"
          >
            <VideoCover :src="leadCard.thumbUrl" :alt="leadCard.song.title" loading="eager" />
          </a>
          <button
            type="button"
            class="vb-dock-trigger"
            :data-vb-play="leadCard.song.id"
            title="迷你舞台连播"
            aria-label="迷你舞台连播"
            @click.prevent.stop="stage.playSong(leadCard.song.id, queueIds)"
          >
            <span v-if="leadCard.isPlaying" class="vb-eq" aria-hidden="true"><i /><i /><i /></span>
            <svg v-else viewBox="0 0 14 14" width="12" height="12" fill="currentColor" aria-hidden="true">
              <polygon points="3,2 12,7 3,12" />
            </svg>
          </button>
        </div>
      </div>

      <div class="vb-lead-foot">
        <div class="vb-lead-head">
          <span class="vb-editorial-rank is-1">01</span>
          <div class="vb-lead-titles">
            <a
              class="vb-spot-title is-lead"
              :href="leadCard.ytUrl"
              target="_blank"
              rel="noopener noreferrer"
              :title="leadCard.song.title"
            >
              {{ leadCard.song.title }}
            </a>
            <div v-if="leadCard.showZh" class="vb-spot-zh">{{ leadCard.song._zhTitle }}</div>
          </div>
          <div class="vb-spot-views" :title="leadCard.exactViewsText">
            <strong>{{ leadCard.compactViews }}</strong>
            <span v-if="leadCard.song.publishDate">{{ leadCard.song.publishDate }}</span>
          </div>
        </div>

        <div class="meta-tags">
          <span v-if="leadCard.song.type === 'original'" class="badge badge-original">原创</span>
          <span v-else class="badge badge-cover">翻唱</span>
          <VersionBadge :song="leadCard.song" />
          <button
            v-if="leadCard.extraVersions > 0"
            type="button"
            class="badge badge-ver-group"
            :data-ver-pop="leadCard.song.id"
            :title="`查看同曲其他 ${leadCard.extraVersions} 个版本`"
            @click.stop="openVersionPop($event, leadCard)"
          >
            +{{ leadCard.extraVersions }} 版本
          </button>
          <SongKtvBadge :song-id="leadCard.song.id" />
          <button
            v-for="s in leadCard.singers"
            :key="s.id"
            type="button"
            class="member-chip"
            :data-open-member="s.id"
            :style="{ '--chip-color': s.color }"
            @click="membersStore.openMember(s.id, 'solo')"
          >
            <AvatarBadge :url="s.avatar" :label="s.name" :color="s.color" size-class="av-chip" />
            <span>{{ s.name }}</span>
          </button>
        </div>
      </div>
    </article>

    <div class="vb-spot-stack">
      <article
        v-for="card in sideCards"
        :key="card.song.id"
        class="vb-spot-side"
        :class="{ 'vb-is-playing': card.isPlaying }"
        :data-vb-song="card.song.id"
        :style="card.spotStyle"
      >
        <div class="vb-spot-cover vb-side-cover">
          <a
            :href="card.ytUrl"
            target="_blank"
            rel="noopener noreferrer"
            :aria-label="`在 YouTube 打开 ${card.song.title}`"
          >
            <VideoCover :src="card.thumbUrl" :alt="card.song.title" loading="eager" />
          </a>
          <button
            type="button"
            class="vb-dock-trigger"
            :data-vb-play="card.song.id"
            title="迷你舞台连播"
            aria-label="迷你舞台连播"
            @click.prevent.stop="stage.playSong(card.song.id, queueIds)"
          >
            <span v-if="card.isPlaying" class="vb-eq" aria-hidden="true"><i /><i /><i /></span>
            <svg v-else viewBox="0 0 14 14" width="12" height="12" fill="currentColor" aria-hidden="true">
              <polygon points="3,2 12,7 3,12" />
            </svg>
          </button>
        </div>

        <div class="vb-side-body">
          <div class="vb-side-top">
            <span class="vb-editorial-rank">0{{ card.rank }}</span>
            <span class="vb-side-views" :title="card.exactViewsText">{{ card.compactViews }}</span>
          </div>
          <a
            class="vb-spot-title"
            :href="card.ytUrl"
            target="_blank"
            rel="noopener noreferrer"
            :title="card.song.title"
          >
            {{ card.song.title }}
          </a>
          <div v-if="card.showZh" class="vb-spot-zh">{{ card.song._zhTitle }}</div>
          <div class="meta-tags">
            <span v-if="card.song.type === 'original'" class="badge badge-original">原创</span>
            <span v-else class="badge badge-cover">翻唱</span>
            <VersionBadge :song="card.song" />
            <button
              v-if="card.extraVersions > 0"
              type="button"
              class="badge badge-ver-group"
              :data-ver-pop="card.song.id"
              :title="`查看同曲其他 ${card.extraVersions} 个版本`"
              @click.stop="openVersionPop($event, card)"
            >
              +{{ card.extraVersions }} 版本
            </button>
            <SongKtvBadge :song-id="card.song.id" />
            <button
              v-for="s in card.singers"
              :key="s.id"
              type="button"
              class="member-chip"
              :data-open-member="s.id"
              :style="{ '--chip-color': s.color }"
              @click="membersStore.openMember(s.id, 'solo')"
            >
              <AvatarBadge :url="s.avatar" :label="s.name" :color="s.color" size-class="av-chip" />
              <span>{{ s.name }}</span>
            </button>
          </div>
        </div>
      </article>
    </div>
  </div>
</template>

<style scoped>
.vb-spot-stack, .vb-spot-side, .vb-spot-side > div { min-width: 0; }
@media (max-width: 420px) {
  .vb-spotlight { grid-template-columns: minmax(0, 1fr); }
  .vb-spot-side { grid-template-columns: min(34%, 120px) minmax(0, 1fr); }
  .vb-spot-side .meta-tags { flex-wrap: wrap; }
}
</style>
