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
 * 同曲多版本折叠（逐字对齐 app.js `collapseVersionRows` L1273–1308）。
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
  const order: Array<{ type: "single"; song: Song } | { type: "group"; vg: string }> = [];

  for (const s of list) {
    const vg = s && s.versionGroup ? String(s.versionGroup) : "";
    if (!vg) {
      order.push({ type: "single", song: s });
    } else {
      let bucket = buckets.get(vg);
      if (!bucket) {
        bucket = [];
        buckets.set(vg, bucket);
        order.push({ type: "group", vg });
      }
      bucket.push(s);
    }
  }

  const items: Song[] = [];
  for (const entry of order) {
    if (entry.type === "single") {
      items.push(entry.song);
      continue;
    }
    const grp = buckets.get(entry.vg) || [];
    if (grp.length === 0) continue;
    const primary = grp.find((x) => x.isPrimaryVersion) || grp[0]!;
    items.push(primary);
    if (grp.length > 1) {
      const others = grp.filter((x) => x.id !== primary.id);
      groupMap.set(primary.id, { primary, all: [primary, ...others], others });
    }
  }

  return { items, groupMap };
}
