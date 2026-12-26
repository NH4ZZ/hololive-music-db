import type {
  Song,
  SongTrendStat,
  ViewTrendSortKey,
  ViewTrendWindow,
  ViewTrendWindowKey,
  ViewTrendsData,
} from "@/types";
import { getSongKtvInfo, type SongKtvStatus } from "@/domain/ktv/coverage";
import { isKtvGap } from "@/domain/ktv/gaps";
import { getSongBranches, type RankingFilterContext } from "@/domain/ranking/filter";
import { matchesMultiKeywords } from "@/domain/search";
import { formatCompactViews } from "@/domain/format";

export type TrendingSongTypeFilter = "ALL" | "original" | "cover" | "collab";
export type TrendingKtvFilter = "ALL" | Exclude<SongKtvStatus, "unknown"> | "noExact";
export type TrendingSectionMode = "rising" | "new";

export interface TrendingFilterParams {
  sort: ViewTrendSortKey;
  songType: TrendingSongTypeFilter;
  branch: string;
  ktvStatus: TrendingKtvFilter;
  search: string;
  minPctPrevViews: number;
  minPctDelta: number;
}

export interface TrendingEntry {
  song: Song;
  stat: SongTrendStat | null;
  isNew: boolean;
}

const WINDOW_FALLBACK_ORDER: readonly ViewTrendWindowKey[] = ["7d", "1d", "30d"];

/**
 * 解析当前应选中的可用时间窗：优先使用请求的窗口，不可用时按推荐顺序回退。
 */
export function resolveActiveTrendWindowKey(
  data: ViewTrendsData | null,
  preferred?: ViewTrendWindowKey
): ViewTrendWindowKey {
  if (!data) return preferred ?? "7d";
  if (preferred && data.windows[preferred]?.available) {
    return preferred;
  }
  if (data.windows[data.defaultWindow]?.available) {
    return data.defaultWindow;
  }
  for (const key of WINDOW_FALLBACK_ORDER) {
    if (data.windows[key]?.available) return key;
  }
  return preferred ?? data.defaultWindow ?? "7d";
}

/**
 * 校验单条涨幅数据是否满足增长率榜单的基数下限保护，避免极小基数噪声霸榜。
 */
export function passesPctBaselineGuard(
  stat: SongTrendStat,
  minPctPrevViews: number,
  minPctDelta: number
): boolean {
  if (stat.pct === null || !Number.isFinite(stat.pct) || stat.prevViews <= 0) {
    return false;
  }
  return stat.prevViews >= minPctPrevViews && stat.delta >= minPctDelta;
}

function matchesCommonFilters(
  song: Song,
  params: Pick<TrendingFilterParams, "songType" | "branch" | "ktvStatus" | "search">,
  ctx: RankingFilterContext
): boolean {
  if (params.songType === "original" && song.type !== "original") return false;
  if (params.songType === "cover" && song.type !== "cover") return false;
  if (params.songType === "collab" && !song.isCollab) return false;

  if (params.branch !== "ALL") {
    const branches = getSongBranches(song, ctx.membersById);
    if (!branches.has(params.branch)) return false;
  }

  if (params.ktvStatus !== "ALL") {
    const { status } = getSongKtvInfo(song.id, ctx.coverage, ctx.hiddenKtvSet);
    if (
      params.ktvStatus === "noExact" ? !isKtvGap(status, true) : status !== params.ktvStatus
    ) {
      return false;
    }
  }

  return matchesMultiKeywords(song._searchKey || "", params.search);
}

/**
 * 过滤并排序近期飙升曲目（严格排除无基线新曲、负增量/零增量，增长率口径附加基数下限保护）。
 */
export function buildRisingEntries(
  songs: readonly Song[],
  windowData: ViewTrendWindow | null,
  params: TrendingFilterParams,
  ctx: RankingFilterContext
): TrendingEntry[] {
  if (!windowData || !windowData.available) return [];
  const newSet = new Set(windowData.newSongIds);
  const out: TrendingEntry[] = [];

  for (const song of songs) {
    if (newSet.has(song.id)) continue;
    const stat = windowData.bySong[song.id];
    if (!stat || !Number.isFinite(stat.delta) || stat.delta <= 0) continue;
    if (
      params.sort === "pct" &&
      !passesPctBaselineGuard(stat, params.minPctPrevViews, params.minPctDelta)
    ) {
      continue;
    }
    if (!matchesCommonFilters(song, params, ctx)) continue;
    out.push({ song, stat, isNew: false });
  }

  out.sort((a, b) => {
    const sa = a.stat!;
    const sb = b.stat!;
    if (params.sort === "pct") {
      return (
        (sb.pct ?? -1) - (sa.pct ?? -1) ||
        sb.delta - sa.delta ||
        b.song.views - a.song.views
      );
    }
    if (params.sort === "dailyAvg") {
      return sb.dailyAvg - sa.dailyAvg || sb.delta - sa.delta || b.song.views - a.song.views;
    }
    return sb.delta - sa.delta || (sb.pct ?? -1) - (sa.pct ?? -1) || b.song.views - a.song.views;
  });

  return out;
}

/**
 * 提取同一时间窗内无旧基线的新入库曲目（独立展示，不混入飙升涨幅榜）。
 */
export function buildNewSongEntries(
  songsById: ReadonlyMap<string, Song>,
  windowData: ViewTrendWindow | null,
  params: Pick<TrendingFilterParams, "songType" | "branch" | "ktvStatus" | "search">,
  ctx: RankingFilterContext
): TrendingEntry[] {
  if (!windowData || !windowData.available) return [];
  const out: TrendingEntry[] = [];
  for (const sid of windowData.newSongIds) {
    const song = songsById.get(sid);
    if (!song) continue;
    if (!matchesCommonFilters(song, params, ctx)) continue;
    out.push({ song, stat: null, isNew: true });
  }
  out.sort((a, b) => b.song.views - a.song.views);
  return out;
}

export function formatShortDate(isoDate: string | null): string {
  if (!isoDate) return "--/--";
  const parts = isoDate.split("-");
  if (parts.length !== 3) return isoDate;
  return `${parts[1]}/${parts[2]}`;
}

export function formatWindowRangeLabel(
  key: ViewTrendWindowKey,
  win: ViewTrendWindow | null
): string {
  const titleMap: Record<ViewTrendWindowKey, string> = {
    "1d": "近 1 日",
    "7d": "近 7 日",
    "30d": "近 30 日",
  };
  if (!win || !win.available || !win.fromDate || !win.toDate) {
    return `${titleMap[key]} · 暂不可用`;
  }
  const fromShort = formatShortDate(win.fromDate);
  const toShort = formatShortDate(win.toDate);
  return `${titleMap[key]} · 实际 ${win.actualDays} 天 (${fromShort} → ${toShort})`;
}

export function formatDeltaCompact(delta: number): string {
  if (!Number.isFinite(delta) || delta <= 0) return "+0";
  return `+${formatCompactViews(delta)}`;
}

export function formatPctBadge(pct: number | null): string {
  if (pct === null || !Number.isFinite(pct)) return "";
  if (pct >= 100) return `+${Math.round(pct)}%`;
  if (pct >= 10) return `+${pct.toFixed(1)}%`;
  return `+${pct.toFixed(2)}%`;
}

export function buildTrendTooltip(
  song: Song,
  stat: SongTrendStat | null,
  win: ViewTrendWindow | null
): string {
  if (!stat) {
    return `本期新入库曲目（当前 ${song.views.toLocaleString("en-US")} 次播放）`;
  }
  const range =
    win?.fromDate && win?.toDate ? `${win.fromDate} → ${win.toDate}（${win.actualDays}天）` : "近期";
  const pctStr = stat.pct !== null ? `（+${stat.pct.toFixed(2)}%）` : "";
  return `${range}：${stat.prevViews.toLocaleString("en-US")} → ${song.views.toLocaleString("en-US")}，增长 +${stat.delta.toLocaleString("en-US")}${pctStr}，日均 +${stat.dailyAvg.toLocaleString("en-US")}`;
}
