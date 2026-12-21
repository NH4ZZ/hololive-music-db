import { computed, ref, shallowRef } from "vue";
import { defineStore } from "pinia";
import { loadAllCatalogData } from "@/data/loaders/catalogLoader";
import type {
  ArchivedSongMap,
  AvatarStore,
  KtvCoverageData,
  KtvData,
  KtvOverrides,
  Member,
  MemberProfileMap,
  MusicCatalogData,
  SongTranslations,
} from "@/types";

export const useCatalogStore = defineStore("catalog", () => {
  const loading = ref(false);
  const loaded = ref(false);
  const error = ref<string | null>(null);

  const music = shallowRef<MusicCatalogData | null>(null);
  const ktv = shallowRef<KtvData>({ uploaders: [], videos: [] });
  const coverage = shallowRef<KtvCoverageData | null>(null);
  const overrides = shallowRef<KtvOverrides | null>(null);
  const overridesLoaded = ref(false);
  const memberProfiles = shallowRef<MemberProfileMap>({});
  const songTranslations = shallowRef<SongTranslations>({ byId: {}, byBaseTitle: {} });
  const archivedSongs = shallowRef<ArchivedSongMap>({});
  const avatars = shallowRef<AvatarStore>({});

  const membersById = computed<Map<string, Member>>(() => {
    const map = new Map<string, Member>();
    for (const m of music.value?.members ?? []) {
      map.set(m.id, m);
    }
    return map;
  });

  const ktvAuditCounts = computed(() => {
    const counts = { total: 0, published: 0, pending: 0, rejected: 0 };
    for (const v of ktv.value.videos) {
      counts.total++;
      if (v.reviewStatus === "rejected") counts.rejected++;
      else if (v.reviewStatus === "pending") counts.pending++;
      else counts.published++;
    }
    return counts;
  });

  const coverageAllTier = computed(() => coverage.value?.summary?.tiers?.all ?? null);

  async function init(): Promise<void> {
    if (loading.value || loaded.value) return;
    loading.value = true;
    error.value = null;
    try {
      const bundle = await loadAllCatalogData();
      music.value = bundle.music;
      ktv.value = bundle.ktv;
      coverage.value = bundle.coverage;
      overrides.value = bundle.overrides;
      overridesLoaded.value = bundle.overridesLoaded;
      memberProfiles.value = bundle.memberProfiles;
      songTranslations.value = bundle.songTranslations;
      archivedSongs.value = bundle.archivedSongs;
      avatars.value = bundle.avatars;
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
    music,
    ktv,
    coverage,
    overrides,
    overridesLoaded,
    memberProfiles,
    songTranslations,
    archivedSongs,
    avatars,
    membersById,
    ktvAuditCounts,
    coverageAllTier,
    init,
  };
});
