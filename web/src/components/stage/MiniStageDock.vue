<script setup lang="ts">
import { computed, onBeforeUnmount, onUnmounted, watch } from "vue";
import { formatCompactViews } from "@/domain/format";
import { useCatalogStore } from "@/stores/catalog";
import { useStageStore } from "@/stores/stage";

const catalog = useCatalogStore();
const stage = useStageStore();

const song = computed(() => stage.playingSong);
const isFileProtocol = computed(
  () => typeof window !== "undefined" && window.location.protocol === "file:"
);

function clearBodyDockOpen(): void {
  if (typeof document !== "undefined") {
    document.body.classList.remove("vb-dock-open");
  }
}

watch(
  () => stage.isDockOpen,
  (open) => {
    if (typeof document !== "undefined") {
      document.body.classList.toggle("vb-dock-open", open);
    }
  },
  { immediate: true, flush: "sync" }
);

onBeforeUnmount(clearBodyDockOpen);
onUnmounted(clearBodyDockOpen);

const dockStyle = computed(() => {
  if (!song.value) return undefined;
  const primaryId = song.value.soloMember || song.value.members?.[0];
  const color = primaryId ? catalog.getMemberColor(primaryId) : "";
  return color ? { "--dock-accent": color } : undefined;
});

const ytUrl = computed(() =>
  song.value ? `https://www.youtube.com/watch?v=${encodeURIComponent(song.value.id)}` : "#"
);
const embedUrl = computed(() =>
  song.value
    ? `https://www.youtube-nocookie.com/embed/${encodeURIComponent(song.value.id)}?autoplay=1&rel=0`
    : ""
);
const hqThumb = computed(() =>
  song.value ? `https://i.ytimg.com/vi/${encodeURIComponent(song.value.id)}/hqdefault.jpg` : ""
);
const discThumb = computed(() =>
  song.value ? `https://i.ytimg.com/vi/${encodeURIComponent(song.value.id)}/default.jpg` : ""
);

const subLine = computed(() => {
  if (!song.value) return "";
  const singerNames = (song.value.members || [])
    .slice(0, 3)
    .map((mid) => {
      const m = catalog.membersById.get(mid);
      return m ? m.zhName || m.name : mid;
    })
    .join(" / ");
  return `${singerNames || song.value.channel || ""}  ${formatCompactViews(song.value.views)}`;
});
</script>

<template>
  <Teleport to="body">
    <aside
      id="vbMiniDock"
      class="vb-mini-dock"
      :class="{ 'is-open': stage.isDockOpen, 'is-minimized': stage.dockMinimized }"
      :style="dockStyle"
      aria-label="迷你舞台连播"
    >
      <div id="vbDockMedia" class="vb-dock-media">
        <template v-if="song">
          <a
            v-if="isFileProtocol"
            class="vb-dock-offline-cover"
            :href="ytUrl"
            target="_blank"
            rel="noopener noreferrer"
          >
            <img :src="hqThumb" :alt="song.title" />
            <span class="vb-dock-yt-pill">
              <svg viewBox="0 0 14 14" width="12" height="12" fill="currentColor" aria-hidden="true">
                <polygon points="3,2 12,7 3,12" />
              </svg>
              <span>去 YouTube 播放</span>
            </span>
          </a>
          <iframe
            v-else
            :key="song.id"
            :src="embedUrl"
            :title="song.title"
            allow="autoplay; encrypted-media; picture-in-picture"
            allowfullscreen
          />
        </template>
      </div>

      <div class="vb-dock-bar">
        <div id="vbDockDisc" class="vb-dock-disc" aria-hidden="true">
          <img v-if="discThumb" id="vbDockDiscImg" :src="discThumb" alt="" />
          <span class="vb-dock-spindle" />
        </div>
        <div class="vb-dock-info">
          <div id="vbDockTitle" class="vb-dock-title">{{ song?.title ?? "" }}</div>
          <div id="vbDockSub" class="vb-dock-sub">{{ subLine }}</div>
        </div>
        <div class="vb-dock-controls">
          <button
            id="vbDockPrev"
            class="vb-dock-btn"
            type="button"
            title="上一首"
            aria-label="上一首"
            @click="stage.playPrev()"
          >
            <svg viewBox="0 0 16 16" width="14" height="14" fill="currentColor" aria-hidden="true">
              <path d="M4 3.5h1.5v9H4v-9Zm8.5.4L6.2 8l6.3 4.1V3.9Z" />
            </svg>
          </button>
          <button
            id="vbDockNext"
            class="vb-dock-btn"
            type="button"
            title="下一首"
            aria-label="下一首"
            @click="stage.playNext()"
          >
            <svg viewBox="0 0 16 16" width="14" height="14" fill="currentColor" aria-hidden="true">
              <path d="M10.5 3.5H12v9h-1.5v-9ZM3.5 3.9 9.8 8l-6.3 4.1V3.9Z" />
            </svg>
          </button>
          <button
            id="vbDockMin"
            class="vb-dock-btn"
            type="button"
            title="收起 / 展开画面"
            aria-label="收起或展开画面"
            @click="stage.toggleDockMinimize()"
          >
            <svg viewBox="0 0 16 16" width="14" height="14" fill="none" aria-hidden="true">
              <path d="M3.5 10.5h9" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
            </svg>
          </button>
          <a
            id="vbDockExt"
            class="vb-dock-btn"
            :href="ytUrl"
            target="_blank"
            rel="noopener noreferrer"
            title="在 YouTube 打开"
            aria-label="在 YouTube 打开"
          >
            <svg viewBox="0 0 14 14" width="13" height="13" fill="none" aria-hidden="true">
              <path
                d="M5.5 3H3a1 1 0 0 0-1 1v7a1 1 0 0 0 1 1h7a1 1 0 0 0 1-1V8.5M8 2h4v4M12 2L6.5 7.5"
                stroke="currentColor"
                stroke-width="1.5"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
          </a>
          <button
            id="vbDockClose"
            class="vb-dock-btn"
            type="button"
            title="关闭"
            aria-label="关闭播放器"
            @click="stage.closeDock()"
          >
            <svg viewBox="0 0 16 16" width="14" height="14" fill="none" aria-hidden="true">
              <path d="M4 4l8 8M12 4l-8 8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
            </svg>
          </button>
        </div>
      </div>
    </aside>
  </Teleport>
</template>
