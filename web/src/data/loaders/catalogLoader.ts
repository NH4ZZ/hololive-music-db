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
import {
  resolveModerationRepository,
  type ModerationRepository,
} from "@/data/repositories";
import { loadJson } from "./loadJson";
import { loadLegacyGlobal } from "./loadLegacyGlobal";

export interface LoadCatalogOptions {
  moderationRepo?: ModerationRepository;
}

export interface LoadedCatalogBundle {
  music: MusicCatalogData;
  ktv: KtvData;
  coverage: KtvCoverageData | null;
  overrides: KtvOverrides | null;
  overridesLoaded: boolean;
  overridesError: string | null;
  memberProfiles: MemberProfileMap;
  songTranslations: SongTranslations;
  archivedSongs: ArchivedSongMap;
  avatars: AvatarStore;
  /** 可选数据源或覆写层加载失败时的轻量告警列表（不阻断页面主流程） */
  warnings: string[];
}

async function loadMusicCatalog(): Promise<MusicCatalogData> {
  try {
    const res = await loadJson<MusicCatalogData>("data/songs.json", { cache: "no-cache" });
    if (res.data) return res.data;
  } catch {
    // file:// 或 fetch 受限时回退到传统 script 产物 data/songs.js
  }
  const fallback = await loadLegacyGlobal("data/songs.js", "__HOLO_MUSIC_DATA__", { optional: true });
  if (!fallback) {
    throw new Error("曲库加载失败，请刷新页面再试。");
  }
  return fallback;
}

/**
 * 并发加载全站静态只读数据 + 第 2 层人工覆写仓储，并收集可选文件降级告警。
 */
export async function loadAllCatalogData(
  options: LoadCatalogOptions = {}
): Promise<LoadedCatalogBundle> {
  const warnings: string[] = [];
  let moderationRepo = options.moderationRepo;
  if (!moderationRepo) {
    const resolved = resolveModerationRepository();
    moderationRepo = resolved.repository;
    if (resolved.warning) {
      warnings.push(resolved.warning);
    }
  }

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
    moderationRepo.loadOverrides(),
    loadLegacyGlobal("assets/member_profiles.js", "__HOLO_MEMBER_PROFILES__", { optional: true }),
    loadLegacyGlobal("assets/song_translations.js", "__HOLO_SONG_ZH__", { optional: true }),
    loadLegacyGlobal("assets/archived_songs.js", "__HOLO_ARCHIVED_SONGS__", { optional: true }),
    loadLegacyGlobal("assets/member_avatars.js", "__HOLO_AVATARS__", { optional: true }),
  ]);

  let overridesError: string | null = null;
  if (!overridesRes.loaded) {
    overridesError = overridesRes.error ?? "无法加载 data/ktv_overrides.json";
    warnings.push("未能加载最新审核记录，部分字幕状态可能有误。");
  }

  if (!ktv) {
    warnings.push("KTV 字幕列表加载失败。");
  }
  if (!coverage?.bySong) {
    warnings.push("暂时无法筛选字幕或查看缺口，导出状态将显示为未知。");
  }
  if (!memberProfiles) {
    warnings.push("部分成员资料暂不可用。");
  }
  if (!songTranslations) {
    warnings.push("中文译名暂不可用。");
  }
  if (!archivedSongs) {
    warnings.push("站外补档暂不可用。");
  }
  if (!avatars) {
    warnings.push("成员头像暂不可用。");
  }

  return {
    music,
    ktv: ktv ?? { uploaders: [], videos: [] },
    coverage: coverage?.bySong ? coverage : null,
    overrides: overridesRes.overrides,
    overridesLoaded: overridesRes.loaded,
    overridesError,
    memberProfiles: memberProfiles ?? {},
    songTranslations: songTranslations ?? { byId: {}, byBaseTitle: {} },
    archivedSongs: archivedSongs ?? {},
    avatars: avatars ?? {},
    warnings,
  };
}
