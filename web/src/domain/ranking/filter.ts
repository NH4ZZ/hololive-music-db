import type { AkatsukiSong, KtvCoverageData, Member, Song } from "@/types";
import { getSongKtvInfo, type SongKtvStatus } from "@/domain/ktv/coverage";
import { matchesMultiKeywords } from "@/domain/search";
import { sortMemberDirectory, sortSongList, type MemberSortKey, type SongSortKey } from "./sort";

export type RankingTab = "all" | "original" | "cover" | "collab";
export type CollabScopeFilter = "ALL" | "SOLO" | "COLLAB";
export type SongTypeFilter = "ALL" | "original" | "cover";
export type KtvStatusFilter = "ALL" | SongKtvStatus;
export type MemberSubtypeFilter = "all" | "original" | "cover";

export interface RankingFilterParams {
  tab: RankingTab;
  branch: string; // "ALL" | "JP" | "DEV_IS" | "ID" | "EN"
  collab: CollabScopeFilter;
  collabType: SongTypeFilter;
  ktvStatus: KtvStatusFilter;
  minViews: number;
  search: string;
  sort: SongSortKey;
}

export interface RankingFilterContext {
  membersById: ReadonlyMap<string, Member>;
  coverage: KtvCoverageData | null | undefined;
  hiddenKtvSet: ReadonlySet<string>;
}

export interface MemberDirectoryFilterParams {
  branch: string;
  status: string; // "ALL" | "active" | "graduated"
  search: string;
  sort: MemberSortKey;
}

export interface MemberSongFilterParams {
  subtype: MemberSubtypeFilter;
  ktvStatus: KtvStatusFilter;
  search: string;
  sort: SongSortKey;
}

export interface AkatsukiFilterParams {
  memberId: string; // "ALL" | akatsuki member id
  type: SongTypeFilter;
  search: string;
  sort: SongSortKey;
}

/**
 * 提取一首歌涉及的所有成员分部（对齐 app.js `getSongBranches` L803–810）。
 */
export function getSongBranches(
  song: Pick<Song, "members">,
  membersById: ReadonlyMap<string, Member>
): Set<string> {
  const set = new Set<string>();
  for (const mid of song.members || []) {
    const m = membersById.get(mid);
    if (m) set.add(m.branch);
  }
  return set;
}

/**
 * 总榜 / 原创 / 翻唱 / 合作 列表筛选与排序（逐字对齐 app.js `getFilteredRankingSongs` L1617–1651）。
 */
export function filterRankingSongs(
  songs: readonly Song[],
  params: RankingFilterParams,
  ctx: RankingFilterContext
): Song[] {
  const filtered = songs.filter((s) => {
    if (params.tab === "original" && s.type !== "original") return false;
    if (params.tab === "cover" && s.type !== "cover") return false;
    if (params.tab === "collab") {
      if (!s.isCollab) return false;
      if (params.collabType !== "ALL" && s.type !== params.collabType) return false;
    } else {
      if (params.collab === "SOLO" && s.isCollab) return false;
      if (params.collab === "COLLAB" && !s.isCollab) return false;
    }
    if (params.branch !== "ALL") {
      const branches = getSongBranches(s, ctx.membersById);
      if (!branches.has(params.branch)) return false;
    }
    if (params.ktvStatus !== "ALL") {
      if (getSongKtvInfo(s.id, ctx.coverage, ctx.hiddenKtvSet).status !== params.ktvStatus) {
        return false;
      }
    }
    if (params.minViews > 0 && (Number(s.views) || 0) < params.minViews) return false;
    if (!matchesMultiKeywords(s._searchKey || "", params.search)) return false;
    return true;
  });

  return sortSongList(filtered, params.sort);
}

/**
 * 成员目录筛选与排序（对齐 app.js `renderMemberDirectory` L1731–1743）。
 */
export function filterMemberDirectory(
  members: readonly Member[],
  params: MemberDirectoryFilterParams
): Member[] {
  const filtered = members.filter((m) => {
    if (params.branch !== "ALL" && m.branch !== params.branch) return false;
    if (params.status !== "ALL" && m.status !== params.status) return false;
    if (!matchesMultiKeywords(m._searchKey || "", params.search)) return false;
    return true;
  });
  return sortMemberDirectory(filtered, params.sort);
}

/**
 * 成员单人榜筛选与排序（对齐 app.js `renderMemberDetail` L1912–1919）。
 */
export function filterMemberSoloSongs(
  songs: readonly Song[],
  memberId: string,
  params: MemberSongFilterParams,
  ctx: Pick<RankingFilterContext, "coverage" | "hiddenKtvSet">
): Song[] {
  const filtered = songs
    .filter((s) => !s.isCollab && s.soloMember === memberId)
    .filter((s) => (params.subtype === "all" ? true : s.type === params.subtype))
    .filter((s) =>
      params.ktvStatus === "ALL"
        ? true
        : getSongKtvInfo(s.id, ctx.coverage, ctx.hiddenKtvSet).status === params.ktvStatus
    )
    .filter((s) => matchesMultiKeywords(s._searchKey || "", params.search));

  return sortSongList(filtered, params.sort);
}

/**
 * 成员合作曲筛选与排序（对齐 app.js `renderMemberDetail` L1903 & L1985–1994）。
 */
export function filterMemberCollabSongs(
  songs: readonly Song[],
  memberId: string,
  params: MemberSongFilterParams,
  ctx: Pick<RankingFilterContext, "coverage" | "hiddenKtvSet">
): Song[] {
  const filtered = songs
    .filter((s) => s.isCollab && (s.members || []).includes(memberId))
    .filter((s) => (params.subtype === "all" ? true : s.type === params.subtype))
    .filter((s) =>
      params.ktvStatus === "ALL"
        ? true
        : getSongKtvInfo(s.id, ctx.coverage, ctx.hiddenKtvSet).status === params.ktvStatus
    )
    .filter((s) => matchesMultiKeywords(s._searchKey || "", params.search));

  return sortSongList(filtered, params.sort);
}

/**
 * 晓组织曲目筛选与排序（对齐 app.js `renderAkatsukiView` L3439–3446）。
 */
export function filterAkatsukiSongs(
  songs: readonly AkatsukiSong[],
  params: AkatsukiFilterParams
): AkatsukiSong[] {
  const filtered = songs.filter((s) => {
    if (params.memberId !== "ALL" && s.memberId !== params.memberId) return false;
    if (params.type !== "ALL" && s.type !== params.type) return false;
    if (!matchesMultiKeywords(s._searchKey || "", params.search)) return false;
    return true;
  });
  return sortSongList(filtered, params.sort);
}
