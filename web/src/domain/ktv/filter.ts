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
  totalViews: number;
  videos: KtvVideo[];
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
  sortKey: KtvSortKey
): KtvVideo[] {
  const list = [...videos];
  if (sortKey === "views_desc") {
    list.sort((a, b) => (Number(b.views) || 0) - (Number(a.views) || 0));
  } else if (sortKey === "date_asc") {
    list.sort((a, b) =>
      (normalizeKtvDate(a.publishDate) || "9999").localeCompare(
        normalizeKtvDate(b.publishDate) || "9999"
      )
    );
  } else {
    list.sort(
      (a, b) =>
        normalizeKtvDate(b.publishDate).localeCompare(normalizeKtvDate(a.publishDate)) ||
        (Number(b.views) || 0) - (Number(a.views) || 0)
    );
  }
  return list;
}

export function groupKtvVideosByUploader(
  videos: readonly KtvVideo[],
  ownerUids: ReadonlySet<string>
): KtvUploaderGroup[] {
  const groupMap = new Map<string, KtvUploaderGroup>();
  for (const v of videos) {
    const uid = String(v.uid || "unknown");
    let g = groupMap.get(uid);
    if (!g) {
      g = {
        uid,
        name: v.uploader || `UID ${uid}`,
        isOwner: ownerUids.has(uid),
        totalViews: 0,
        videos: [],
      };
      groupMap.set(uid, g);
    }
    g.videos.push(v);
    g.totalViews += Number(v.views) || 0;
  }
  return Array.from(groupMap.values()).sort(
    (a, b) => b.videos.length - a.videos.length || b.totalViews - a.totalViews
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
