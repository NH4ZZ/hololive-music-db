<script setup lang="ts">
import { computed } from "vue";
import { useModerationStore } from "@/stores/moderation";
import { useUiStore } from "@/stores/ui";

const props = defineProps<{
  songId: string;
}>();

const moderation = useModerationStore();
const ui = useUiStore();

const info = computed(() => moderation.getSongKtv(props.songId));

const singleDirectVideo = computed(() => {
  if (info.value.status !== "exact") return null;
  if (info.value.exact.length !== 1 || info.value.other.length !== 0) return null;
  const bvid = info.value.exact[0]!;
  const v = moderation.visibleKtvMap.get(bvid);
  const url = v?.url || `https://www.bilibili.com/video/${encodeURIComponent(bvid)}/`;
  const upText = v?.uploader ? `（UP：${v.uploader}）` : "";
  const title = v?.title ? `KTV 字幕：${v.title}${upText}` : "打开 B 站 KTV 字幕";
  return { url, title };
});

function onOpenPopover(e: MouseEvent): void {
  const el = e.currentTarget as HTMLElement | null;
  if (!el) return;
  ui.openKtvPopover(props.songId, el);
}
</script>

<template>
  <a
    v-if="singleDirectVideo"
    class="badge badge-ktv-exact"
    :href="singleDirectVideo.url"
    target="_blank"
    rel="noopener noreferrer"
    :title="singleDirectVideo.title"
  >
    KTV
  </a>
  <button
    v-else-if="info.status === 'exact'"
    type="button"
    class="badge badge-ktv-exact"
    :data-ktv-pop="songId"
    title="查看关联的 KTV 字幕视频"
    @click.stop="onOpenPopover"
  >
    KTV {{ info.exact.length }}
  </button>
  <button
    v-else-if="info.status === 'other'"
    type="button"
    class="badge badge-ktv-other"
    :data-ktv-pop="songId"
    title="暂无同演唱者版本，点击查看同曲其他版本"
    @click.stop="onOpenPopover"
  >
    他版 KTV
  </button>
</template>
