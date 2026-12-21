import type {
  ArchivedSongMap,
  AvatarStore,
  KtvCoverageData,
  KtvData,
  KtvOverrides,
  MemberProfileMap,
  MusicCatalogData,
  SongTranslations,
} from "@/types";
import { loadJson } from "./loadJson";
import { loadLegacyGlobal } from "./loadLegacyGlobal";

export interface LoadedCatalogBundle {
  music: MusicCatalogData;
  ktv: KtvData;
  coverage: KtvCoverageData | null;
  overrides: KtvOverrides | null;
  overridesLoaded: boolean;
  memberProfiles: MemberProfileMap;
  songTranslations: SongTranslations;
  archivedSongs: ArchivedSongMap;
  avatars: AvatarStore;
}

async function loadMusicCatalog(): Promise<MusicCatalogData> {
  try {
    const res = await loadJson<MusicCatalogData>("data/songs.json", { cache: "no-cache" });
    if (res.data) return res.data;
  } catch {
    // file:// 或 fetch 受限时回退到传统 script 产物 data/songs.js
  }
  const fallback = await loadLegacyGlobal("data/songs.js", "__HOLO_MUSIC_DATA__");
  if (!fallback) {
    throw new Error("无法加载主曲库数据（data/songs.json 与 data/songs.js 均不可用）");
  }
  return fallback;
}

/**
 * 并发加载全站静态只读数据 + 人工覆写层。
 */
export async function loadAllCatalogData(): Promise<LoadedCatalogBundle> {
  const [
    music,
    ktv,
    coverage,
    overridesRes,
    memberProfiles,
    songTranslations,
    archivedSongs,
    avatars,
  ] = await Promise.all([
    loadMusicCatalog(),
    loadLegacyGlobal("assets/ktv_videos.js", "__HOLO_KTV_DATA__", { optional: true }),
    loadLegacyGlobal("assets/ktv_coverage.js", "__HOLO_KTV_COVERAGE__", { optional: true }),
    loadJson<KtvOverrides>("data/ktv_overrides.json", { cache: "no-store", optional: true }),
    loadLegacyGlobal("assets/member_profiles.js", "__HOLO_MEMBER_PROFILES__", { optional: true }),
    loadLegacyGlobal("assets/song_translations.js", "__HOLO_SONG_ZH__", { optional: true }),
    loadLegacyGlobal("assets/archived_songs.js", "__HOLO_ARCHIVED_SONGS__", { optional: true }),
    loadLegacyGlobal("assets/member_avatars.js", "__HOLO_AVATARS__", { optional: true }),
  ]);

  return {
    music,
    ktv: ktv ?? { uploaders: [], videos: [] },
    coverage: coverage ?? null,
    overrides: overridesRes.data,
    overridesLoaded: overridesRes.loaded,
    memberProfiles: memberProfiles ?? {},
    songTranslations: songTranslations ?? { byId: {}, byBaseTitle: {} },
    archivedSongs: archivedSongs ?? {},
    avatars: avatars ?? {},
  };
}
