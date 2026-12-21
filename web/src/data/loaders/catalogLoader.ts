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
  const fallback = await loadLegacyGlobal("data/songs.js", "__HOLO_MUSIC_DATA__");
  if (!fallback) {
    throw new Error("无法加载主曲库数据（data/songs.json 与 data/songs.js 均不可用）");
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
    warnings.push(`人工覆写层未加载（${overridesError}），将仅使用本地暂存与内嵌状态。`);
  }

  if (!ktv) {
    warnings.push("未能加载 KTV 视频数据（assets/ktv_videos.js），KTV 专区将显示为空。");
  }
  if (!coverage) {
    warnings.push("未能加载 KTV 覆盖率映射（assets/ktv_coverage.js），总榜将不显示 KTV 覆盖徽章。");
  }
  if (!memberProfiles) {
    warnings.push("未能加载成员档案字典（assets/member_profiles.js），将使用默认配色与基础信息。");
  }
  if (!songTranslations) {
    warnings.push("未能加载中文译名字典（assets/song_translations.js），将仅展示原始曲名。");
  }
  if (!archivedSongs) {
    warnings.push("未能加载站外补档字典（assets/archived_songs.js）。");
  }
  if (!avatars) {
    warnings.push("未能加载本地头像映射（assets/member_avatars.js），将回退至文字首字母徽标。");
  }

  return {
    music,
    ktv: ktv ?? { uploaders: [], videos: [] },
    coverage: coverage ?? null,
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
