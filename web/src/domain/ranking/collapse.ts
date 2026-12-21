import type { Song } from "@/types";

export type NormalizedVersionKind = "mv" | "topic" | "live" | "short";

export interface VersionGroupEntry {
  primary: Song;
  all: Song[];
  others: Song[];
}

export interface CollapseVersionRowsResult {
  items: Song[];
  groupMap: Map<string, VersionGroupEntry>;
}

/**
 * 识别曲目版本类型（逐字对齐 app.js `getSongVersionKind` L1226–1257）。
 */
export function getSongVersionKind(song: Song | null | undefined): NormalizedVersionKind {
  if (!song) return "mv";
  if (
    song.versionKind === "mv" ||
    song.versionKind === "topic" ||
    song.versionKind === "live" ||
    song.versionKind === "short"
  ) {
    return song.versionKind;
  }
  const ch = String(song.channel || "").trim().toLowerCase();
  const title = String(song.title || "");
  const tl = title.toLowerCase();
  const dur = Number(song.duration) || 0;
  if (ch.includes("- topic") || ch.endsWith(" topic") || tl.includes("provided to youtube")) {
    return "topic";
  }
  if (
    tl.includes("#shorts") ||
    tl.includes("#short") ||
    tl.includes("short ver") ||
    tl.includes("1chorus") ||
    tl.includes("1 chorus") ||
    title.includes("ショート") ||
    (dur > 0 && dur <= 65)
  ) {
    return "short";
  }
  if (
    /\b3d\s*live\b|\blive\s*ver\.?\b|\blive\s*clip\b|\blive\s*at\b|\bband\s*live\b|\bconcert\b|\brehearsal\b|ライブ映像|ソロライブ|生誕祭|誕生祭|リハ映像|固定カメラ|定点カメラ|\bfes\.?\b|performance\s*video|the\s*first\s*take|3d\s*showcase/i.test(
      tl
    )
  ) {
    return "live";
  }
  return "mv";
}

/**
 * 折叠已排序的曲目，主版本被筛掉时保留组内第一首。
 */
export function collapseVersionRows(
  list: readonly Song[],
  collapseEnabled: boolean
): CollapseVersionRowsResult {
  const groupMap = new Map<string, VersionGroupEntry>();
  if (!collapseEnabled) {
    return { items: [...list], groupMap };
  }

  const buckets = new Map<string, Song[]>();
  for (const song of list) {
    const key = song.versionGroup;
    if (!key) continue;
    const bucket = buckets.get(key);
    if (bucket) bucket.push(song);
    else buckets.set(key, [song]);
  }

  // 保留主版本自己的排序位置，不能让它占用更靠前的其他版本的位置。
  const hidden = new Set<string>();
  for (const group of buckets.values()) {
    if (group.length < 2) continue;
    const primary = group.find((song) => song.isPrimaryVersion) || group[0]!;
    const others = group.filter((song) => song.id !== primary.id);
    for (const song of others) hidden.add(song.id);
    groupMap.set(primary.id, { primary, all: [primary, ...others], others });
  }
  return { items: list.filter((song) => !hidden.has(song.id)), groupMap };
}
