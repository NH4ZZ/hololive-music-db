import { computed, ref, shallowRef } from "vue";
import { defineStore } from "pinia";
import { loadAllCatalogData } from "@/data/loaders/catalogLoader";
import { resolveRuntimeAssetUrl } from "@/data/loaders/loadJson";
import { buildSearchIndexes } from "@/domain/search";
import type {
  AkatsukiSong,
  ArchivedSong,
  ArchivedSongMap,
  AvatarStore,
  KtvCoverageData,
  KtvData,
  KtvOverrides,
  KtvVideo,
  Member,
  MemberProfile,
  MemberProfileMap,
  MusicCatalogData,
  Song,
  SongTranslations,
} from "@/types";

export interface KtvAuditCounts {
  total: number;
  published: number;
  pending: number;
  rejected: number;
  invalidTitle: number;
}

/**
 * 统计原始 KTV 数据的审核分桶计数，口径与旧版 `app.js` `getPublishedKtvVideos()` 严格对齐：
 * - 空标题条目计入 `invalidTitle`，不计入 `published`（与旧版 `String(v.title || "").trim()` 过滤一致）；
 * - `reviewStatus === "rejected"` 计入 `rejected`；
 * - `reviewStatus === "pending"` 计入 `pending`；
 * - 其余（含 `reviewStatus === "published"` 以及旧数据未标注 `reviewStatus` 的情况）默认计入 `published`。
 */
export function computeKtvAuditCounts(videos: readonly KtvVideo[]): KtvAuditCounts {
  const counts: KtvAuditCounts = {
    total: 0,
    published: 0,
    pending: 0,
    rejected: 0,
    invalidTitle: 0,
  };
  for (const v of videos) {
    if (!v) continue;
    counts.total++;
    if (v.reviewStatus === "rejected") {
      counts.rejected++;
    } else if (v.reviewStatus === "pending") {
      counts.pending++;
    } else if (!String(v.title ?? "").trim()) {
      counts.invalidTitle++;
    } else {
      counts.published++;
    }
  }
  return counts;
}

function normalizeAssetUrl(raw: string | undefined): string {
  if (!raw) return "";
  if (/^https?:\/\//i.test(raw) || raw.startsWith("data:")) return raw;
  return resolveRuntimeAssetUrl(raw);
}

export const useCatalogStore = defineStore("catalog", () => {
  const loading = ref(false);
  const loaded = ref(false);
  const error = ref<string | null>(null);
  const warnings = shallowRef<string[]>([]);

  const music = shallowRef<MusicCatalogData | null>(null);
  const ktv = shallowRef<KtvData>({ uploaders: [], videos: [] });
  const coverage = shallowRef<KtvCoverageData | null>(null);
  const overrides = shallowRef<KtvOverrides | null>(null);
  const overridesLoaded = ref(false);
  const overridesError = ref<string | null>(null);
  const memberProfiles = shallowRef<MemberProfileMap>({});
  const songTranslations = shallowRef<SongTranslations>({ byId: {}, byBaseTitle: {} });
  const archivedSongs = shallowRef<ArchivedSongMap>({});
  const avatars = shallowRef<AvatarStore>({});

  const indexedMembers = shallowRef<Member[]>([]);
  const indexedSongs = shallowRef<Song[]>([]);
  const indexedAkatsukiSongs = shallowRef<AkatsukiSong[]>([]);
  const membersById = shallowRef<Map<string, Member>>(new Map());
  const songsById = shallowRef<Map<string, Song>>(new Map());

  const ktvAuditCounts = computed<KtvAuditCounts>(() => computeKtvAuditCounts(ktv.value.videos));
  const coverageAllTier = computed(() => coverage.value?.summary?.tiers?.all ?? null);

  function getMemberProfile(mid: string): MemberProfile | null {
    return memberProfiles.value[mid] ?? null;
  }

  function getMemberColor(mid: string): string {
    return memberProfiles.value[mid]?.color ?? "";
  }

  function getMemberAvatarUrl(mid: string): string {
    return normalizeAssetUrl(avatars.value.members?.[mid]);
  }

  function getAkatsukiAvatarUrl(aid: string): string {
    return normalizeAssetUrl(avatars.value.akatsuki?.[aid]);
  }

  function getUnitLogoUrl(unitName: string): string {
    return normalizeAssetUrl(avatars.value.units?.[unitName] ?? avatars.value.brand?.[unitName]);
  }

  function getMemberArchivedSongs(mid: string): ArchivedSong[] {
    const arr = archivedSongs.value[mid];
    return Array.isArray(arr) ? arr : [];
  }

  async function init(): Promise<void> {
    if (loading.value || loaded.value) return;
    loading.value = true;
    error.value = null;
    warnings.value = [];
    try {
      const bundle = await loadAllCatalogData();
      music.value = bundle.music;
      ktv.value = bundle.ktv;
      coverage.value = bundle.coverage;
      overrides.value = bundle.overrides;
      overridesLoaded.value = bundle.overridesLoaded;
      overridesError.value = bundle.overridesError;
      memberProfiles.value = bundle.memberProfiles;
      songTranslations.value = bundle.songTranslations;
      archivedSongs.value = bundle.archivedSongs;
      avatars.value = bundle.avatars;
      warnings.value = bundle.warnings;

      const idx = buildSearchIndexes(
        bundle.music,
        bundle.memberProfiles,
        bundle.songTranslations
      );
      indexedMembers.value = idx.members;
      indexedSongs.value = idx.songs;
      indexedAkatsukiSongs.value = idx.akatsukiSongs;
      membersById.value = idx.membersById;
      songsById.value = new Map(idx.songs.map((s) => [s.id, s]));

      loaded.value = true;
    } catch (err) {
      error.value = err instanceof Error ? err.message : String(err);
    } finally {
      loading.value = false;
    }
  }

  return {
    loading,
    loaded,
    error,
    warnings,
    music,
    ktv,
    coverage,
    overrides,
    overridesLoaded,
    overridesError,
    memberProfiles,
    songTranslations,
    archivedSongs,
    avatars,
    indexedMembers,
    indexedSongs,
    indexedAkatsukiSongs,
    membersById,
    songsById,
    ktvAuditCounts,
    coverageAllTier,
    getMemberProfile,
    getMemberColor,
    getMemberAvatarUrl,
    getAkatsukiAvatarUrl,
    getUnitLogoUrl,
    getMemberArchivedSongs,
    init,
  };
});
