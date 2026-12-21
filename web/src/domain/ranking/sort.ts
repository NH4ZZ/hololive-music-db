import type { Member } from "@/types";

export type SongSortKey = "views_desc" | "views_asc" | "date_desc" | "date_asc";
export type MemberSortKey = "views_desc" | "count_desc" | "gen";

export interface SortableSongLike {
  views: number;
  publishDate?: string;
}

/**
 * 曲目列表排序（逐字对齐 app.js `sortSongList` / `getFilteredRankingSongs` L1641–1649, L1782–1789）。
 */
export function sortSongList<T extends SortableSongLike>(
  list: readonly T[],
  sortKey: SongSortKey
): T[] {
  const arr = [...list];
  if (sortKey === "views_desc") {
    arr.sort((a, b) => b.views - a.views);
  } else if (sortKey === "views_asc") {
    arr.sort((a, b) => a.views - b.views);
  } else if (sortKey === "date_desc") {
    arr.sort(
      (a, b) => (b.publishDate || "").localeCompare(a.publishDate || "") || b.views - a.views
    );
  } else if (sortKey === "date_asc") {
    arr.sort(
      (a, b) =>
        (a.publishDate || "9999").localeCompare(b.publishDate || "9999") || b.views - a.views
    );
  }
  return arr;
}

/**
 * 成员目录排序（逐字对齐 app.js `renderMemberDirectory` L1738–1743）。
 */
export function sortMemberDirectory(
  list: readonly Member[],
  sortKey: MemberSortKey
): Member[] {
  const arr = [...list];
  if (sortKey === "views_desc") {
    arr.sort((a, b) => b.soloViews - a.soloViews || b.soloCount - a.soloCount);
  } else if (sortKey === "count_desc") {
    arr.sort((a, b) => b.soloCount - a.soloCount || b.soloViews - a.soloViews);
  }
  // sortKey === "gen" 保持原始数据中的期数顺序
  return arr;
}
