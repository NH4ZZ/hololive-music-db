<script setup lang="ts">
import { computed, onBeforeUnmount, onUnmounted, ref, watch } from "vue";
import AvatarBadge from "@/components/common/AvatarBadge.vue";
import { formatCompactViews, formatDuration } from "@/domain/format";
import { shouldDisplayZh } from "@/domain/search";
import { useCatalogStore } from "@/stores/catalog";
import { useMembersStore } from "@/stores/members";
import { useStageStore } from "@/stores/stage";

const catalog = useCatalogStore();
const membersStore = useMembersStore();
const stage = useStageStore();

const song = computed(() => stage.randomSong);
const isOpen = computed(() => Boolean(stage.randomModalOpen && song.value));

const useFallbackCover = ref(false);
const isSpinning = ref(false);
let spinTimer: ReturnType<typeof setTimeout> | null = null;

function clearSpinTimer(): void {
  if (spinTimer) {
    clearTimeout(spinTimer);
    spinTimer = null;
  }
  isSpinning.value = false;
}

function restoreBodyOverflow(): void {
  if (typeof document !== "undefined") {
    document.body.style.overflow = "";
  }
}

watch(
  isOpen,
  (open) => {
    if (!open) {
      clearSpinTimer();
    }
    if (typeof document !== "undefined") {
      document.body.style.overflow = open ? "hidden" : "";
    }
  },
  { immediate: true, flush: "sync" }
);

watch(
  () => song.value?.id,
  () => {
    useFallbackCover.value = false;
  }
);

onBeforeUnmount(() => {
  clearSpinTimer();
  restoreBodyOverflow();
});
onUnmounted(() => {
  clearSpinTimer();
  restoreBodyOverflow();
});

const ytUrl = computed(() =>
  song.value ? `https://www.youtube.com/watch?v=${encodeURIComponent(song.value.id)}` : "#"
);
const hqCoverUrl = computed(() =>
  song.value ? `https://i.ytimg.com/vi/${encodeURIComponent(song.value.id)}/hqdefault.jpg` : ""
);
const coverUrl = computed(() => {
  if (!song.value) return "";
  if (useFallbackCover.value) return hqCoverUrl.value;
  return `https://i.ytimg.com/vi/${encodeURIComponent(song.value.id)}/maxresdefault.jpg`;
});
const durationText = computed(() => (song.value ? formatDuration(song.value.duration) : ""));
const showZh = computed(() =>
  song.value ? shouldDisplayZh(song.value, song.value._zhTitle) : false
);

const cardAccentStyle = computed(() => {
  if (!song.value) return undefined;
  const primaryId = song.value.soloMember || song.value.members?.[0];
  const color = primaryId ? catalog.getMemberColor(primaryId) : "";
  return color ? { "--modal-accent": color } : undefined;
});

const singerChips = computed(() => {
  if (!song.value) return [];
  return (song.value.members || []).slice(0, 8).map((mid) => {
    const m = catalog.membersById.get(mid);
    const label = m ? m.zhName || m.name : mid;
    return {
      id: mid,
      label,
      color: catalog.getMemberColor(mid),
      avatar: catalog.getMemberAvatarUrl(mid),
    };
  });
});

const extraMemberCount = computed(() => Math.max(0, (song.value?.members?.length ?? 0) - 8));

function handleReroll(): void {
  clearSpinTimer();
  stage.rollRandomSong();
  isSpinning.value = true;
  spinTimer = setTimeout(() => {
    spinTimer = null;
    isSpinning.value = false;
  }, 400);
}

function handleOpenMember(mid: string): void {
  stage.closeRandomModal();
  membersStore.openMember(mid, "solo");
}
</script>

<template>
  <Teleport to="body">
    <div
      v-if="isOpen && song"
      id="randomSongModal"
      class="random-modal"
      role="dialog"
      aria-modal="true"
      aria-labelledby="randomSongTitle"
    >
      <div
        class="random-modal-backdrop"
        data-close-modal="1"
        @click="stage.closeRandomModal()"
      />

      <div
        id="randomModalCard"
        :key="stage.randomRollSeq"
        class="random-modal-card pop-anim"
        :style="cardAccentStyle"
      >
        <div
          id="randomBackdropGlow"
          class="random-backdrop-glow"
          :style="hqCoverUrl ? { backgroundImage: `url('${hqCoverUrl}')` } : undefined"
          aria-hidden="true"
        />

        <div class="random-modal-top-actions">
          <button
            id="randomScopeBtn"
            class="modal-action-btn scope-btn"
            type="button"
            title="切换随机范围"
            @click="stage.toggleRandomScope()"
          >
            {{ stage.randomScope === "all" ? "全库" : "当前列表" }}
          </button>

          <button
            id="rerollSongBtn"
            class="modal-action-btn reroll-btn"
            :class="{ 'is-spinning': isSpinning }"
            type="button"
            title="再抽一首"
            aria-label="再抽一首"
            @click="handleReroll"
          >
            <svg class="reroll-ico" viewBox="0 0 18 18" width="15" height="15" fill="none" aria-hidden="true">
              <path
                d="M3.5 9a5.5 5.5 0 1 1 1.6 3.9M3.5 9V5.5M3.5 9H7"
                stroke="currentColor"
                stroke-width="1.8"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
          </button>

          <button
            id="closeRandomModalBtn"
            class="modal-action-btn close-btn"
            type="button"
            title="关闭 (Esc)"
            aria-label="关闭弹窗"
            @click="stage.closeRandomModal()"
          >
            <svg viewBox="0 0 16 16" width="15" height="15" fill="none" aria-hidden="true">
              <path d="M4 4l8 8M12 4l-8 8" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" />
            </svg>
          </button>
        </div>

        <a
          id="randomCoverLink"
          class="random-cover-wrap"
          :href="ytUrl"
          target="_blank"
          rel="noopener noreferrer"
        >
          <img
            id="randomCoverImg"
            :src="coverUrl"
            :alt="song.title"
            @error="useFallbackCover = true"
          />
          <span v-if="durationText" id="randomDurationTag" class="random-duration-tag">
            {{ durationText }}
          </span>
          <span class="random-jump-badge" aria-label="去 YouTube 播放">
            <svg viewBox="0 0 14 14" width="12" height="12" fill="currentColor" aria-hidden="true">
              <polygon points="3,2 12,7 3,12" />
            </svg>
            <span>YouTube</span>
          </span>
        </a>

        <div class="random-modal-body">
          <div id="randomBadges" class="meta-tags">
            <span v-if="song.type === 'original'" class="badge badge-original">原创</span>
            <span v-else class="badge badge-cover">翻唱</span>

            <span v-if="song.isCollab" class="badge badge-collab">合作作品</span>
            <span v-else class="badge badge-branch">个人作品</span>

            <template v-if="singerChips.length > 0">
              <button
                v-for="chip in singerChips"
                :key="chip.id"
                type="button"
                class="member-chip"
                :data-open-member="chip.id"
                data-close-modal="1"
                :style="chip.color ? { '--chip-color': chip.color } : undefined"
                @click="handleOpenMember(chip.id)"
              >
                <AvatarBadge
                  :url="chip.avatar"
                  :label="chip.label"
                  :color="chip.color"
                  size-class="av-chip"
                />
                <span>{{ chip.label }}</span>
              </button>
              <span v-if="extraMemberCount > 0" class="badge badge-more">+{{ extraMemberCount }}</span>
            </template>
            <span v-else-if="song.channel" class="badge badge-more">{{ song.channel }}</span>
          </div>

          <h2 id="randomSongTitle" class="random-song-title">{{ song.title }}</h2>
          <div v-if="showZh" id="randomSongZh" class="random-song-zh">
            中文译名：{{ song._zhTitle }}
          </div>

          <div id="randomSongMeta" class="random-song-meta">
            <span class="random-meta-views">
              <svg class="ui-ico" viewBox="0 0 14 14" width="11" height="11" fill="currentColor" aria-hidden="true">
                <polygon points="3,2 12,7 3,12" />
              </svg>
              <strong>{{ formatCompactViews(song.views) }}</strong>
            </span>
            <span class="random-meta-date">
              <svg class="ui-ico" viewBox="0 0 16 16" width="12" height="12" fill="none" aria-hidden="true">
                <rect x="2.2" y="3.2" width="11.6" height="10.4" rx="1.6" stroke="currentColor" stroke-width="1.4" />
                <path d="M5.2 1.8v2.6M10.8 1.8v2.6M2.2 6.8h11.6" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" />
              </svg>
              {{ song.publishDate || "--" }}
            </span>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>
