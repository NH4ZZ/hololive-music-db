import type { KtvCoverageData, Member, Song } from "@/types";
import { matchesMultiKeywords } from "@/domain/search";
import { getSongKtvInfo, type SongKtvStatus } from "./coverage";
import { parseKtvPerformer } from "./helpers";

export const MAX_KTV_GAPS = 120;

export interface KtvGapTierOption {
  min: number;
  label: string;
}

export const KTV_GAP_TIERS: readonly KtvGapTierOption[] = [
  { min: 30_000_000, label: "30M+" },
  { min: 10_000_000, label: "10M+" },
  { min: 5_000_000, label: "5M+" },
  { min: 1_000_000, label: "1M+" },
  { min: 0, label: "全部" },
];

export interface KtvGapFilterOptions {
  minViews: number;
  includeOther: boolean;
  performer: string; // "ALL" | "member:<id>" | "unit:<groupId>"
  search: string;
}

export interface KtvGapFilterContext {
  coverage: KtvCoverageData | null | undefined;
  hiddenKtvSet: ReadonlySet<string>;
  membersById: ReadonlyMap<string, Member>;
  unitMembersMap?: Readonly<Record<string, readonly string[]>>;
}

export interface KtvGapSongItem {
  song: Song;
  ktvStatus: "missing" | "other";
}

/** 点歌台和从点歌台打开的主榜按同一范围筛选。 */
export function createGapScope(
  performer: string,
  search: string,
  ctx: Pick<KtvGapFilterContext, "membersById" | "unitMembersMap">
): (song: Song) => boolean {
  const perf = parseKtvPerformer(performer);
  const unitMembersMap = ctx.unitMembersMap ?? {};
  const query = search.trim();
  return (song) => {
    if (song.isPrimaryVersion === false) return false;
    if (perf.scope === "member") {
      if (!(song.members || []).includes(perf.key)) return false;
    } else if (perf.scope === "unit") {
      const uMems = unitMembersMap[perf.key] || [];
      const songMembers = song.members || [];
      if (uMems.length > 0) {
        if (!songMembers.some((mid) => uMems.includes(mid))) return false;
      } else {
        const titleHay = `${song.title || ""} ${song.channel || ""}`.toLowerCase();
        if (!titleHay.includes(perf.key.toLowerCase())) return false;
      }
    }

    if (query) {
      if (song._searchKey) return matchesMultiKeywords(song._searchKey, query);
      const mNames = (song.members || [])
        .map((mid) => {
          const m = ctx.membersById.get(mid);
          return m ? `${m.zhName || ""} ${m.name || ""}` : mid;
        })
        .join(" ");
      const hay = `${song.title || ""} ${song.title_ja || ""} ${song.title_en || ""} ${(song.aliases || []).join(" ")} ${song._zhTitle || ""} ${song.channel || ""} ${mNames}`.toLowerCase();
      if (!matchesMultiKeywords(hay, query)) return false;
    }
    return true;
  };
}

export function isKtvGap(status: SongKtvStatus, includeOther: boolean): status is KtvGapSongItem["ktvStatus"] {
  return status === "missing" || (includeOther && status === "other");
}

/**
 * 筛选未做同版 KTV 的热门缺口曲目。
 * - 仅统计主版本（`isPrimaryVersion !== false`），避免同曲多版本重复出现在缺口清单；
 * - 按播放量降序排列。
 */
export function filterKtvGapSongs(
  songs: readonly Song[],
  options: KtvGapFilterOptions,
  ctx: KtvGapFilterContext
): KtvGapSongItem[] {
  const inScope = createGapScope(options.performer, options.search, ctx);
  const results: KtvGapSongItem[] = [];

  for (const song of songs) {
    if ((Number(song.views) || 0) < options.minViews) continue;
    const info = getSongKtvInfo(song.id, ctx.coverage, ctx.hiddenKtvSet);
    if (!isKtvGap(info.status, options.includeOther) || !inScope(song)) continue;

    results.push({ song, ktvStatus: info.status });
  }

  results.sort((a, b) => (Number(b.song.views) || 0) - (Number(a.song.views) || 0));
  return results;
}
