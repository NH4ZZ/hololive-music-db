<script setup lang="ts">
import VideoCover from "@/components/common/VideoCover.vue";
import { ref, watch } from "vue";
import AvatarBadge from "@/components/common/AvatarBadge.vue";
import { useDebouncedInput } from "@/composables/useDebouncedInput";
import { formatCompactViews, formatDuration, padRank } from "@/domain/format";
import type { SongTypeFilter } from "@/domain/ranking/filter";
import type { SongSortKey } from "@/domain/ranking/sort";
import { shouldDisplayZh } from "@/domain/search";
import { useAkatsukiStore } from "@/stores/akatsuki";
import { useCatalogStore } from "@/stores/catalog";

const catalog = useCatalogStore();
const akatsuki = useAkatsukiStore();

const localSearch = ref(akatsuki.search);
watch(
  () => akatsuki.search,
  (v) => {
    if (v !== localSearch.value) localSearch.value = v;
  }
);

const { onInput, onCompositionStart, onCompositionEnd } = useDebouncedInput((val) => {
  akatsuki.search = val;
}, 150);

function handleInput(e: Event): void {
  localSearch.value = (e.target as HTMLInputElement | null)?.value ?? "";
  onInput(e);
}

function handleCompositionEnd(e: Event): void {
  localSearch.value = (e.target as HTMLInputElement | null)?.value ?? "";
  onCompositionEnd(e);
}

function rankClass(rank: number): string {
  if (rank === 1) return "rank-num rank-1";
  if (rank === 2) return "rank-num rank-2";
  if (rank === 3) return "rank-num rank-3";
  return "rank-num";
}
</script>

<template>
  <section id="akatsukiView" class="stage-view akatsuki-panel">
    <div class="toolbar">
      <div class="search-wrap">
        <svg class="search-ico" viewBox="0 0 18 18" width="16" height="16" fill="none" aria-hidden="true">
          <circle cx="8" cy="8" r="5.5" stroke="currentColor" stroke-width="1.7" />
          <path d="M12.2 12.2L15.8 15.8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
        </svg>
        <input
          id="akatsukiSearch"
          type="search"
          :value="localSearch"
          placeholder="搜歌名或频道"
          autocomplete="off"
          @input="handleInput"
          @compositionstart="onCompositionStart"
          @compositionend="handleCompositionEnd"
        />
      </div>

      <div class="filter-group">
        <span id="akatsukiSummary" class="inline-count">
          {{ akatsuki.stats ? `${akatsuki.filteredSongs.length} 首` : "暂无晓组织数据" }}
        </span>
        <span v-if="akatsuki.stats" id="akatsukiStatsMeta" class="sr-only">
          <span>收录账号 <strong>{{ akatsuki.stats.memberCount }}</strong></span>
          <span>
            音乐作品 <strong>{{ akatsuki.stats.totalSongs }}</strong>（原
            {{ akatsuki.stats.originalSongs }} / 翻 {{ akatsuki.stats.coverSongs }}）
          </span>
          <span>总播放量 <strong>{{ formatCompactViews(akatsuki.stats.totalViews) }}</strong></span>
        </span>

        <select
          id="akatsukiTypeFilter"
          aria-label="晓组织作品类型"
          :value="akatsuki.type"
          @change="akatsuki.type = ($event.target as HTMLSelectElement).value as SongTypeFilter"
        >
          <option value="ALL">原创 + 翻唱</option>
          <option value="original">仅原创</option>
          <option value="cover">仅翻唱</option>
        </select>

        <select
          id="akatsukiSortFilter"
          aria-label="晓组织排序方式"
          :value="akatsuki.sort"
          @change="akatsuki.sort = ($event.target as HTMLSelectElement).value as SongSortKey"
        >
          <option value="views_desc">最多播放</option>
          <option value="views_asc">最少播放</option>
          <option value="date_desc">最新发布</option>
          <option value="date_asc">最早发布</option>
        </select>
      </div>
    </div>

    <div v-if="akatsuki.stats" id="akatsukiMemberChips" class="akatsuki-member-bar" aria-label="晓组织成员筛选">
      <button
        type="button"
        class="ak-member-pill"
        :class="{ active: akatsuki.memberId === 'ALL' }"
        data-ak-member="ALL"
        @click="akatsuki.memberId = 'ALL'"
      >
        <span>全部晓组织</span>
        <span class="ak-pill-meta">{{ akatsuki.stats.totalSongs }}</span>
      </button>

      <button
        v-for="m in akatsuki.members"
        :key="m.id"
        type="button"
        class="ak-member-pill"
        :class="{ active: akatsuki.memberId === m.id }"
        :data-ak-member="m.id"
        @click="akatsuki.memberId = m.id"
      >
        <AvatarBadge
          :url="catalog.getAkatsukiAvatarUrl(m.id)"
          :label="m.name"
          color="#dc2626"
          size-class="av-pill"
        />
        <span>{{ m.name }}</span>
        <span class="ak-pill-meta">{{ m.songCount }} / {{ formatCompactViews(m.totalViews) }}</span>
      </button>
    </div>

    <div id="akatsukiSongList" class="song-list">
      <div v-if="!akatsuki.stats" class="empty-state">暂未收录晓组织数据。</div>
      <div v-else-if="akatsuki.filteredSongs.length === 0" class="empty-state">
        当前账号或筛选条件下暂无符合条件的公开音乐视频。
      </div>
      <article
        v-for="(song, idx) in akatsuki.filteredSongs"
        :key="song.id"
        class="song-row"
      >
        <div class="rank-col">
          <span :class="rankClass(idx + 1)">{{ padRank(idx + 1) }}</span>
        </div>

        <a
          class="thumb-link"
          :href="`https://www.youtube.com/watch?v=${encodeURIComponent(song.id)}`"
          target="_blank"
          rel="noopener noreferrer"
        >
          <VideoCover :src="`https://i.ytimg.com/vi/${encodeURIComponent(song.id)}/mqdefault.jpg`" :alt="song.title" />
          <span class="thumb-play" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="24" height="24" fill="currentColor" aria-hidden="true">
              <polygon points="7,4 21,12 7,20" />
            </svg>
          </span>
          <span v-if="formatDuration(song.duration)" class="duration-tag">
            {{ formatDuration(song.duration) }}
          </span>
        </a>

        <div class="song-info">
          <a
            class="song-title"
            :href="`https://www.youtube.com/watch?v=${encodeURIComponent(song.id)}`"
            target="_blank"
            rel="noopener noreferrer"
          >
            {{ song.title }}
          </a>
          <div v-if="shouldDisplayZh(song, song._zhTitle)" class="song-zh-line">
            {{ song._zhTitle }}
          </div>
          <div class="meta-tags">
            <span class="badge badge-akatsuki">晓组织</span>
            <span v-if="song.type === 'original'" class="badge badge-original">原创</span>
            <span v-else class="badge badge-cover">翻唱</span>
            <button
              type="button"
              class="member-chip"
              :data-ak-member="song.memberId"
              @click="akatsuki.memberId = song.memberId"
            >
              <AvatarBadge
                :url="catalog.getAkatsukiAvatarUrl(song.memberId)"
                :label="akatsuki.membersById.get(song.memberId)?.name || song.memberName"
                color="#dc2626"
                size-class="av-chip"
              />
              <span>{{ akatsuki.membersById.get(song.memberId)?.name || song.memberName }}</span>
            </button>
          </div>
        </div>

        <div class="views-col" :title="`${Number(song.views).toLocaleString('en-US')} 次播放`">
          <div class="views-main">
            <svg class="ui-ico" viewBox="0 0 14 14" width="11" height="11" fill="currentColor" aria-hidden="true">
              <polygon points="3,2 12,7 3,12" />
            </svg>
            <span>{{ formatCompactViews(song.views) }}</span>
          </div>
          <div v-if="song.publishDate" class="publish-date">
            <svg class="ui-ico" viewBox="0 0 16 16" width="12" height="12" fill="none" aria-hidden="true">
              <rect x="2.2" y="3.2" width="11.6" height="10.4" rx="1.6" stroke="currentColor" stroke-width="1.4" />
              <path d="M5.2 1.8v2.6M10.8 1.8v2.6M2.2 6.8h11.6" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" />
            </svg>
            <span>{{ song.publishDate }}</span>
          </div>
        </div>
      </article>
    </div>
  </section>
</template>
