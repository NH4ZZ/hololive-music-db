import { computed, ref, shallowRef } from "vue";
import { defineStore } from "pinia";
import { isRankingTab } from "@/composables/useHashRoute";
import { computeOnThisDayAnniversaries, pickRandomSong } from "@/domain/stage";
import type { Song } from "@/types";
import { useCatalogStore } from "./catalog";
import { useMembersStore } from "./members";
import { useRankingStore } from "./ranking";
import { useUiStore } from "./ui";

export type RandomSongScope = "all" | "current";

export const useStageStore = defineStore("stage", () => {
  const catalog = useCatalogStore();
  const ranking = useRankingStore();
  const members = useMembersStore();
  const ui = useUiStore();

  // 1. 今日纪念条状态
  const annivDismissed = ref(false);
  const anniversaries = computed(() =>
    computeOnThisDayAnniversaries(catalog.indexedMembers, catalog.indexedSongs)
  );
  const hasAnniversaries = computed(
    () =>
      !annivDismissed.value &&
      (anniversaries.value.debutHits.length > 0 || anniversaries.value.exactSongHits.length > 0)
  );

  function dismissAnniversary(): void {
    annivDismissed.value = true;
  }

  // 2. 迷你舞台连播 Dock 状态
  const queue = ref<string[]>([]);
  const currentIndex = ref<number>(-1);
  const playingSongId = ref<string>("");
  const dockMinimized = ref<boolean>(false);

  const playingSong = computed<Song | null>(() => {
    if (!playingSongId.value) return null;
    return catalog.songsById.get(playingSongId.value) ?? null;
  });

  const isDockOpen = computed<boolean>(() => Boolean(playingSong.value));

  function resolveFallbackQueue(songId: string): string[] {
    if (ui.activeTab === "members" && members.selectedMemberId) {
      const list =
        members.memberViewMode === "collab"
          ? members.collabDisplayedSongs
          : members.soloCollapsed.items;
      const ids = list.map((s) => s.id);
      if (ids.includes(songId)) return ids;
    } else if (isRankingTab(ui.activeTab)) {
      const ids = ranking.visibleItems.map((s) => s.id);
      if (ids.includes(songId)) return ids;
    }
    return [songId];
  }

  function playSong(songId: string, explicitQueue?: readonly string[]): void {
    const song = catalog.songsById.get(songId);
    if (!song) return;
    const nextQueue =
      explicitQueue && explicitQueue.length > 0 && explicitQueue.includes(songId)
        ? [...explicitQueue]
        : resolveFallbackQueue(songId);
    queue.value = nextQueue;
    currentIndex.value = nextQueue.indexOf(songId);
    playingSongId.value = songId;
  }

  function playPrev(): void {
    if (queue.value.length === 0) return;
    const prevIdx = (currentIndex.value - 1 + queue.value.length) % queue.value.length;
    const nextId = queue.value[prevIdx];
    if (nextId) {
      currentIndex.value = prevIdx;
      playingSongId.value = nextId;
    }
  }

  function playNext(): void {
    if (queue.value.length === 0) return;
    const nextIdx = (currentIndex.value + 1) % queue.value.length;
    const nextId = queue.value[nextIdx];
    if (nextId) {
      currentIndex.value = nextIdx;
      playingSongId.value = nextId;
    }
  }

  function toggleDockMinimize(): void {
    dockMinimized.value = !dockMinimized.value;
  }

  function closeDock(): void {
    playingSongId.value = "";
    currentIndex.value = -1;
    queue.value = [];
    dockMinimized.value = false;
    if (typeof document !== "undefined") {
      document.body.classList.remove("vb-dock-open");
    }
  }

  // 3. 随机抽歌弹窗状态
  const randomModalOpen = ref<boolean>(false);
  const randomScope = ref<RandomSongScope>("all");
  const randomSong = shallowRef<Song | null>(null);
  const lastRandomSongId = ref<string>("");
  const randomRollSeq = ref<number>(0);

  function getCurrentRandomPool(): readonly Song[] {
    if (randomScope.value === "all") {
      return catalog.indexedSongs;
    }
    if (ui.activeTab === "members" && members.selectedMemberId) {
      const list =
        members.memberViewMode === "collab" ? members.collabDisplayedSongs : members.soloRaw;
      if (list.length > 0) return list;
    } else if (isRankingTab(ui.activeTab)) {
      if (ranking.filteredRaw.length > 0) return ranking.filteredRaw;
    }
    return catalog.indexedSongs;
  }

  function rollRandomSong(rng: () => number = Math.random): Song | null {
    const pool = getCurrentRandomPool();
    const pick = pickRandomSong(pool, lastRandomSongId.value, rng);
    if (!pick) return null;
    lastRandomSongId.value = pick.id;
    randomSong.value = pick;
    randomRollSeq.value += 1;
    randomModalOpen.value = true;
    ui.closePopover();
    return pick;
  }

  function toggleRandomScope(): Song | null {
    randomScope.value = randomScope.value === "all" ? "current" : "all";
    return rollRandomSong();
  }

  function closeRandomModal(): void {
    randomModalOpen.value = false;
    if (typeof document !== "undefined") {
      document.body.style.overflow = "";
    }
  }

  return {
    annivDismissed,
    anniversaries,
    hasAnniversaries,
    dismissAnniversary,
    queue,
    currentIndex,
    playingSongId,
    dockMinimized,
    playingSong,
    isDockOpen,
    playSong,
    playPrev,
    playNext,
    toggleDockMinimize,
    closeDock,
    randomModalOpen,
    randomScope,
    randomSong,
    lastRandomSongId,
    randomRollSeq,
    getCurrentRandomPool,
    rollRandomSong,
    toggleRandomScope,
    closeRandomModal,
  };
});
