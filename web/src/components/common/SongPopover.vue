<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { formatCompactViews, formatDuration, normalizeKtvDate } from "@/domain/format";
import { useCatalogStore } from "@/stores/catalog";
import { useModerationStore } from "@/stores/moderation";
import { useRankingStore } from "@/stores/ranking";
import { useUiStore } from "@/stores/ui";
import VersionBadge from "./VersionBadge.vue";

const catalog = useCatalogStore();
const moderation = useModerationStore();
const ranking = useRankingStore();
const ui = useUiStore();

const popRef = ref<HTMLElement | null>(null);
const posStyle = ref<Record<string, string>>({});

const ktvInfo = computed(() => {
  if (!ui.activePopover || ui.activePopover.type !== "ktv") return null;
  return moderation.getSongKtv(ui.activePopover.songId);
});

interface KtvPopRow {
  bvid: string;
  url: string;
  title: string;
  tag: string;
  cls: string;
  singers: string;
  meta: string;
}

const ktvRows = computed<KtvPopRow[]>(() => {
  if (!ktvInfo.value || ktvInfo.value.status === "missing") return [];
  const map = moderation.visibleKtvMap;
  const build = (bvids: string[], tag: string, cls: string): KtvPopRow[] =>
    bvids.map((bvid) => {
      const v = map.get(bvid);
      const url = v?.url || `https://www.bilibili.com/video/${encodeURIComponent(bvid)}/`;
      const metaParts: string[] = [];
      if (v?.uploader) metaParts.push(`UP: ${v.uploader}`);
      if (v?.views) metaParts.push(`${formatCompactViews(v.views)}播放`);
      const pubDate = normalizeKtvDate(v?.publishDate);
      if (pubDate) metaParts.push(pubDate);
      const singers = (v?.singerIds || [])
        .map((mid) => {
          const m = catalog.membersById.get(mid);
          return m ? m.zhName || m.name : mid;
        })
        .slice(0, 3)
        .join(" / ");
      return {
        bvid,
        url,
        title: v?.title || bvid,
        tag,
        cls,
        singers,
        meta: metaParts.join(" "),
      };
    });
  return [
    ...build(ktvInfo.value.exact, "同版", "badge-ktv-exact"),
    ...build(ktvInfo.value.other, "他版", "badge-ktv-other"),
  ];
});

const versionRows = computed(() => {
  if (!ui.activePopover || ui.activePopover.type !== "version") return [];
  return ui.activePopover.bundle.all.map((v, idx) => {
    const metaParts: string[] = [];
    if (v.channel) metaParts.push(v.channel);
    metaParts.push(`${formatCompactViews(v.views)}播放`);
    if (v.publishDate) metaParts.push(v.publishDate);
    const dur = formatDuration(v.duration);
    if (dur) metaParts.push(dur);
    return {
      song: v,
      isPrimary: idx === 0,
      url: `https://www.youtube.com/watch?v=${encodeURIComponent(v.id)}`,
      meta: metaParts,
    };
  });
});

function updatePosition(): void {
  const pop = ui.activePopover;
  if (!pop || typeof window === "undefined") return;
  const maxW = pop.type === "version" ? 390 : 360;
  const popW = Math.min(maxW, window.innerWidth - 24);
  const rect = pop.anchorRect;
  const left = Math.max(12, Math.min(rect.left, window.innerWidth - popW - 12));
  const spaceBelow = window.innerHeight - rect.bottom - 16;
  const popH = popRef.value?.offsetHeight || (pop.type === "version" ? 200 : 160);
  const minClear = pop.type === "version" ? 240 : 220;
  const top =
    spaceBelow >= Math.min(popH, minClear) || rect.top < popH + 16
      ? rect.bottom + 8
      : Math.max(12, rect.top - popH - 8);
  posStyle.value = {
    width: `${popW}px`,
    left: `${left}px`,
    top: `${top}px`,
  };
}

watch(
  () => ui.activePopover,
  (val) => {
    if (!val) return;
    void nextTick(updatePosition);
  },
  { immediate: true }
);

function onDocClick(e: MouseEvent): void {
  if (!ui.activePopover) return;
  const target = e.target as Node | null;
  if (popRef.value && target && popRef.value.contains(target)) return;
  ui.closePopover();
}

function onToggleFlat(): void {
  ranking.toggleCollapseVersions();
  ui.closePopover();
}

onMounted(() => {
  document.addEventListener("click", onDocClick);
  window.addEventListener("resize", ui.closePopover);
  window.addEventListener("scroll", ui.closePopover, { passive: true });
});

onBeforeUnmount(() => {
  document.removeEventListener("click", onDocClick);
  window.removeEventListener("resize", ui.closePopover);
  window.removeEventListener("scroll", ui.closePopover);
});
</script>

<template>
  <div
    v-if="ui.activePopover"
    id="ktvPopover"
    ref="popRef"
    class="ktv-popover"
    :style="posStyle"
    role="dialog"
    :aria-label="ui.activePopover.type === 'ktv' ? '关联 KTV 字幕视频' : '同曲多版本列表'"
  >
    <template v-if="ui.activePopover.type === 'ktv'">
      <div class="ktv-pop-head">
        <span>KTV 字幕</span>
        <button type="button" class="ktv-pop-close" aria-label="关闭" @click="ui.closePopover()">
          ×
        </button>
      </div>
      <div class="ktv-pop-list">
        <a
          v-for="item in ktvRows"
          :key="`${item.tag}-${item.bvid}`"
          class="ktv-pop-item"
          :href="item.url"
          target="_blank"
          rel="noopener noreferrer"
        >
          <div class="ktv-pop-top">
            <span class="badge" :class="item.cls">{{ item.tag }}</span>
            <span v-if="item.singers" class="ktv-pop-singer">{{ item.singers }}</span>
            <span class="ktv-pop-meta">{{ item.meta }}</span>
          </div>
          <div class="ktv-pop-title">{{ item.title }}</div>
        </a>
      </div>
    </template>

    <template v-else>
      <div class="ktv-pop-head">
        <span>{{ versionRows.length }} 个版本</span>
        <button type="button" class="ktv-pop-close" aria-label="关闭" @click="ui.closePopover()">
          ×
        </button>
      </div>
      <div class="ktv-pop-list">
        <a
          v-for="row in versionRows"
          :key="row.song.id"
          class="ktv-pop-item"
          :href="row.url"
          target="_blank"
          rel="noopener noreferrer"
        >
          <div class="ktv-pop-top">
            <VersionBadge :song="row.song" :show-mv="true" />
            <span v-if="row.isPrimary" class="badge badge-ver-primary">主版本</span>
            <span class="ktv-pop-meta version-info">
              <span v-for="(part, i) in row.meta" :key="i">{{ part }}</span>
            </span>
          </div>
          <div class="ktv-pop-title">{{ row.song.title || row.song.id }}</div>
        </a>
      </div>
      <div class="ver-pop-foot">
        <button type="button" class="ver-pop-toggle-btn" @click="onToggleFlat">
          {{ ranking.collapseVersions ? "展开全部版本" : "折叠同曲版本" }}
        </button>
      </div>
    </template>
  </div>
</template>

<style scoped>
.ktv-pop-meta.version-info {
  display: flex;
  flex-wrap: wrap;
  gap: 2px 12px;
  white-space: normal;
}
</style>
