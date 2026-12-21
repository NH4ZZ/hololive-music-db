import type { Member, Song } from "@/types";

export interface PlaybackMilestone {
  min: number;
  code: string;
  label: string;
  tier: string;
}

export const PLAYBACK_MILESTONES: readonly PlaybackMilestone[] = [
  { min: 1e8, code: "100M+", label: "破亿再生", tier: "is-100m" },
  { min: 5e7, code: "50M+", label: "5,000 万再生", tier: "is-50m" },
  { min: 1e7, code: "10M+", label: "1,000 万再生", tier: "is-10m" },
  { min: 5e6, code: "5M+", label: "500 万再生", tier: "is-5m" },
  { min: 1e6, code: "1M+", label: "100 万再生", tier: "is-1m" },
];

export interface DebutAnniversaryHit {
  member: Member;
  years: number;
}

export interface OnThisDayAnniversaries {
  month: number;
  day: number;
  debutHits: DebutAnniversaryHit[];
  exactSongHits: Song[];
}

export interface CollabPartnerItem {
  memberId: string;
  count: number;
}

/**
 * 计算今日纪念（逐字对齐 assets/stage_features.js `renderAnniversaryStrip` L87–113）：
 * - 成员出道周年：精确匹配 YYYY-MM-DD 且年份小于今年（最多 3 位）；
 * - 曲目发布周年：同 MM-DD 命中数 ≤ 25（排除批量模糊抓取日期），年份小于今年，按播放量降序取前 3 首。
 */
export function computeOnThisDayAnniversaries(
  members: readonly Member[],
  songs: readonly Song[],
  now: Date = new Date()
): OnThisDayAnniversaries {
  const month = now.getMonth() + 1;
  const day = now.getDate();
  const mm = String(month).padStart(2, "0");
  const dd = String(day).padStart(2, "0");
  const todayYearNum = now.getFullYear();
  const todayYear = String(todayYearNum);
  const mmdd = `${mm}-${dd}`;

  const debutHits: DebutAnniversaryHit[] = [];
  for (const m of members) {
    const match = String(m.debut || "").match(/(\d{4})-(\d{2}-\d{2})/);
    if (match && match[2] === mmdd && match[1]! < todayYear) {
      debutHits.push({
        member: m,
        years: todayYearNum - Number(match[1]),
      });
    }
  }

  const allOnDate = songs.filter((s) => (s.publishDate || "").slice(5, 10) === mmdd);
  const exactSongHits =
    allOnDate.length <= 25
      ? allOnDate
          .filter((s) => (s.publishDate || "").slice(0, 4) < todayYear)
          .sort((a, b) => (b.views || 0) - (a.views || 0))
          .slice(0, 3)
      : [];

  return {
    month,
    day,
    debutHits: debutHits.slice(0, 3),
    exactSongHits,
  };
}

/**
 * 计算按播放量降序列表中的里程碑分割线插入位置（逐字对齐 `renderMilestones` L319–350）。
 * 返回 `Map<rowIndex, PlaybackMilestone>`，表示在 `rowIndex` 歌曲行之前插入对应里程碑。
 */
export function computeMilestoneInsertMap(
  songs: readonly Song[],
  options: { enabled: boolean; skipFirst: number }
): Map<number, PlaybackMilestone> {
  const map = new Map<number, PlaybackMilestone>();
  if (!options.enabled) return map;

  let lastTierLabel = "";
  songs.forEach((song, idx) => {
    if (idx < options.skipFirst) return;
    const views = Number(song.views) || 0;
    const tier = PLAYBACK_MILESTONES.find((t) => views >= t.min);
    const label = tier ? tier.label : "";
    if (tier && label && label !== lastTierLabel) {
      map.set(idx, tier);
      lastTierLabel = label;
    } else if (!label && lastTierLabel) {
      lastTierLabel = "";
    }
  });
  return map;
}

/**
 * 统计成员合作曲中的前 N 位常驻搭档（逐字对齐 `renderCollabPartners` L400–415）。
 */
export function computeTopCollabPartners(
  allMemberCollabs: readonly Song[],
  memberId: string | null | undefined,
  membersById: ReadonlyMap<string, Member>,
  limit = 6
): CollabPartnerItem[] {
  if (!memberId) return [];
  const counts = new Map<string, number>();
  for (const s of allMemberCollabs) {
    if (!s.isCollab) continue;
    const ms = s.members || [];
    if (!ms.includes(memberId)) continue;
    for (const other of ms) {
      if (other !== memberId && membersById.has(other)) {
        counts.set(other, (counts.get(other) || 0) + 1);
      }
    }
  }
  return Array.from(counts.entries())
    .sort((a, b) => b[1] - a[1])
    .slice(0, limit)
    .map(([id, count]) => ({ memberId: id, count }));
}

/**
 * 从候选池随机抽取一首歌，池子 > 1 时自动避开上一首（逐字对齐 `openRandomSongModal` L3705–3709）。
 */
export function pickRandomSong(
  pool: readonly Song[],
  lastSongId: string,
  rng: () => number = Math.random
): Song | null {
  if (pool.length === 0) return null;
  const idx = Math.min(pool.length - 1, Math.floor(rng() * pool.length));
  let pick = pool[idx]!;
  if (pool.length > 1 && pick.id === lastSongId) {
    const offset = 1 + Math.min(pool.length - 2, Math.floor(rng() * (pool.length - 1)));
    pick = pool[(idx + offset) % pool.length]!;
  }
  return pick;
}
