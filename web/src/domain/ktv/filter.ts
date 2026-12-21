import type { KtvVideo, Member } from "@/types";
import { normalizeKtvDate } from "@/domain/format";
import { matchesMultiKeywords } from "@/domain/search";

export type KtvSortKey = "date_desc" | "views_desc" | "date_asc";

export interface KtvFilterOptions {
  performer: string; // "ALL" | "member:<id>" | "unit:<groupId>"
  search: string;
}

export interface KtvUploaderGroup {
  uid: string;
  name: string;
  isOwner: boolean;
  /** 信任 UID / 核心白名单标识（仅作 UI 标识与平手加权，不作为排他门槛） */
  isTrusted: boolean;
  /** 当前分组内待核验（pending）条数 */
  pendingCount: number;
  totalViews: number;
  videos: KtvVideo[];
}

export interface KtvSortWeightContext {
  ownerUids?: ReadonlySet<string>;
  trustedUids?: ReadonlySet<string>;
  approvedBvids?: ReadonlySet<string>;
}

function getKtvTieBreakerWeight(video: KtvVideo, ctx?: KtvSortWeightContext): number {
  if (!ctx) return 0;
  const uid = String(video.uid ?? "").trim();
  const bvid = String(video.bvid ?? "").trim();
  const isOwner = Boolean(ctx.ownerUids?.has(uid));
  const isTrusted =
    isOwner ||
    video.reviewTier === "core_whitelist" ||
    video.reviewTier === "trusted_uploader" ||
    Boolean(ctx.trustedUids?.has(uid));
  const isPending =
    video.reviewStatus === "pending" && !(bvid && ctx.approvedBvids?.has(bvid));
  // 仅在主排序键平手时生效：已核验优先于待核验，站长/信任 UP 优先于普通外部 UP
  return (isPending ? 0 : 4) + (isOwner ? 2 : isTrusted ? 1 : 0);
}

export function filterKtvVideos(
  videos: readonly KtvVideo[],
  options: KtvFilterOptions,
  membersById: ReadonlyMap<string, Member>
): KtvVideo[] {
  const activePerformer = options.performer || "ALL";
  return videos.filter((v) => {
    if (activePerformer !== "ALL") {
      const sep = activePerformer.indexOf(":");
      const scope = sep > 0 ? activePerformer.slice(0, sep) : "";
      const key = sep > 0 ? activePerformer.slice(sep + 1) : "";
      const matched =
        (scope === "member" && (v.singerIds || []).includes(key)) ||
        (scope === "unit" && (v.groupIds || []).includes(key));
      if (!matched) return false;
    }

    const singerNames = (v.singerIds || [])
      .map((id) => membersById.get(id))
      .filter((m): m is Member => Boolean(m))
      .map((m) => `${m.zhName || ""} ${m.name || ""}`)
      .join(" ");
    const hay = `${v.title || ""} ${v.uploader || ""} ${v.bvid || ""} ${v.desc || ""} ${singerNames} ${(v.groupIds || []).join(" ")}`.toLowerCase();
    return matchesMultiKeywords(hay, options.search);
  });
}

export function sortKtvVideos(
  videos: readonly KtvVideo[],
  sortKey: KtvSortKey,
  weightCtx?: KtvSortWeightContext
): KtvVideo[] {
  const list = [...videos];
  const tieBreak = (a: KtvVideo, b: KtvVideo): number =>
    weightCtx ? getKtvTieBreakerWeight(b, weightCtx) - getKtvTieBreakerWeight(a, weightCtx) : 0;

  if (sortKey === "views_desc") {
    list.sort(
      (a, b) =>
        (Number(b.views) || 0) - (Number(a.views) || 0) ||
        tieBreak(a, b)
    );
  } else if (sortKey === "date_asc") {
    list.sort(
      (a, b) =>
        (normalizeKtvDate(a.publishDate) || "9999").localeCompare(
          normalizeKtvDate(b.publishDate) || "9999"
        ) ||
        tieBreak(a, b)
    );
  } else {
    list.sort(
      (a, b) =>
        normalizeKtvDate(b.publishDate).localeCompare(normalizeKtvDate(a.publishDate)) ||
        (Number(b.views) || 0) - (Number(a.views) || 0) ||
        tieBreak(a, b)
    );
  }
  return list;
}

export function groupKtvVideosByUploader(
  videos: readonly KtvVideo[],
  ownerUids: ReadonlySet<string>,
  options?: {
    trustedUids?: ReadonlySet<string>;
    approvedBvids?: ReadonlySet<string>;
  }
): KtvUploaderGroup[] {
  const groupMap = new Map<string, KtvUploaderGroup>();
  for (const v of videos) {
    const uid = String(v.uid || "unknown");
    const bvid = String(v.bvid || "").trim();
    const isOwner = ownerUids.has(uid);
    const isTrusted =
      isOwner ||
      v.reviewTier === "core_whitelist" ||
      v.reviewTier === "trusted_uploader" ||
      Boolean(options?.trustedUids?.has(uid));
    const isPending =
      v.reviewStatus === "pending" && !(bvid && options?.approvedBvids?.has(bvid));

    let g = groupMap.get(uid);
    if (!g) {
      g = {
        uid,
        name: v.uploader || `UID ${uid}`,
        isOwner,
        isTrusted,
        pendingCount: 0,
        totalViews: 0,
        videos: [],
      };
      groupMap.set(uid, g);
    } else if (isTrusted && !g.isTrusted) {
      g.isTrusted = true;
    }
    g.videos.push(v);
    if (isPending) g.pendingCount++;
    g.totalViews += Number(v.views) || 0;
  }
  return Array.from(groupMap.values()).sort(
    (a, b) =>
      b.videos.length - a.videos.length ||
      b.totalViews - a.totalViews ||
      (b.isOwner ? 2 : b.isTrusted ? 1 : 0) - (a.isOwner ? 2 : a.isTrusted ? 1 : 0)
  );
}

/**
 * 为 KTV 来源 UP 主二级栏选择展示胶囊：
 * - 默认取前 `limit`（18）位；
 * - 若当前选中的 `activeUploaderUid` 落在前 `limit` 位之后，则将其显式置于首位，
 *   避免出现“已选中该 UP 但筛选栏里看不到选中态”的问题。
 */
export function selectVisibleUploaderPills(
  groups: readonly KtvUploaderGroup[],
  activeUploaderUid: string,
  limit = 18
): KtvUploaderGroup[] {
  const top = groups.slice(0, limit);
  if (!activeUploaderUid || activeUploaderUid === "ALL") return top;
  if (top.some((g) => g.uid === activeUploaderUid)) return top;
  const active = groups.find((g) => g.uid === activeUploaderUid);
  if (!active) return top;
  return [active, ...top];
}
