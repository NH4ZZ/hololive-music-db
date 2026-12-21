import type { KtvCoverageData } from "@/types";

export type SongKtvStatus = "exact" | "other" | "missing" | "unknown";

export const SONG_KTV_LABEL: Record<SongKtvStatus, string> = {
  exact: "已有同版",
  other: "仅有他版",
  missing: "未做 KTV",
  unknown: "未知",
};

export interface SongKtvInfo {
  status: SongKtvStatus;
  exact: string[];
  other: string[];
}

export interface KtvCoverageReverseEntry {
  exactSongIds: Set<string>;
  otherSongIds: Set<string>;
}

/**
 * 查询某首主曲库歌曲在当前隐藏集下的 KTV 覆盖状态（对齐旧版 app.js `getSongKtvInfo`）。
 */
export function getSongKtvInfo(
  songId: string,
  coverage: KtvCoverageData | null | undefined,
  hiddenSet: ReadonlySet<string>
): SongKtvInfo {
  if (!coverage?.bySong) return { status: "unknown", exact: [], other: [] };
  const entry = coverage.bySong[songId];
  if (!entry) return { status: "missing", exact: [], other: [] };

  const exact = (Array.isArray(entry.exact) ? entry.exact : []).filter(
    (b) => !hiddenSet.has(String(b || "").trim())
  );
  const other = (Array.isArray(entry.other) ? entry.other : []).filter(
    (b) => !hiddenSet.has(String(b || "").trim())
  );

  if (exact.length > 0) return { status: "exact", exact, other };
  if (other.length > 0) return { status: "other", exact, other };
  return { status: "missing", exact: [], other: [] };
}

/**
 * 构建 KTV bvid -> 关联歌曲 ID 反向映射（对齐旧版 app.js `getKtvCoverageReverseMap`）。
 */
export function buildKtvCoverageReverseMap(
  coverage: KtvCoverageData | null | undefined
): Map<string, KtvCoverageReverseEntry> {
  const map = new Map<string, KtvCoverageReverseEntry>();
  const bySong = coverage?.bySong ?? {};
  for (const [songId, entry] of Object.entries(bySong)) {
    if (!entry) continue;
    for (const bvid of entry.exact ?? []) {
      let slot = map.get(bvid);
      if (!slot) {
        slot = { exactSongIds: new Set(), otherSongIds: new Set() };
        map.set(bvid, slot);
      }
      slot.exactSongIds.add(songId);
    }
    for (const bvid of entry.other ?? []) {
      let slot = map.get(bvid);
      if (!slot) {
        slot = { exactSongIds: new Set(), otherSongIds: new Set() };
        map.set(bvid, slot);
      }
      slot.otherSongIds.add(songId);
    }
  }
  return map;
}
