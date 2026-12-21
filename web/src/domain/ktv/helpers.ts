import type { KtvVideo } from "@/types";

export const KTV_OVERRIDES_EDIT_URL =
  "https://github.com/NH4ZZ/hololive-music-db/edit/main/data/ktv_overrides.json";

export interface ParsedKtvPerformer {
  scope: "all" | "member" | "unit";
  key: string;
}

export interface KtvPerformerCounts {
  singerCountMap: Map<string, number>;
  unitCountMap: Map<string, number>;
}

/**
 * 解析 `ktvPerformer` 状态串（`"ALL"` / `"member:<id>"` / `"unit:<groupId>"`）。
 */
export function parseKtvPerformer(raw: string | null | undefined): ParsedKtvPerformer {
  const val = String(raw || "ALL");
  if (val === "ALL") return { scope: "all", key: "" };
  const sep = val.indexOf(":");
  if (sep <= 0) return { scope: "all", key: "" };
  const scope = val.slice(0, sep);
  const key = val.slice(sep + 1);
  if ((scope === "member" || scope === "unit") && key) {
    return { scope, key };
  }
  return { scope: "all", key: "" };
}

/**
 * 统计当前可见 KTV 视频中各个人成员与组合/团体的收录条数（对齐旧版 `getKtvCountsSnapshot`）。
 */
export function computeKtvPerformerCounts(videos: readonly KtvVideo[]): KtvPerformerCounts {
  const singerCountMap = new Map<string, number>();
  const unitCountMap = new Map<string, number>();
  for (const v of videos) {
    for (const memberId of v.singerIds || []) {
      singerCountMap.set(memberId, (singerCountMap.get(memberId) || 0) + 1);
    }
    for (const unit of v.groupIds || []) {
      unitCountMap.set(unit, (unitCountMap.get(unit) || 0) + 1);
    }
  }
  return { singerCountMap, unitCountMap };
}

export function normalizeKtvCoverUrl(cover: string | null | undefined): string {
  return String(cover || "").replace(/^http:\/\//i, "https://");
}

export function getKtvVideoUrl(video: Pick<KtvVideo, "bvid" | "url">): string {
  return video.url || `https://www.bilibili.com/video/${encodeURIComponent(video.bvid)}/`;
}

export function getBiliSpaceUrl(uid: string | number | null | undefined): string {
  return `https://space.bilibili.com/${encodeURIComponent(String(uid ?? ""))}`;
}

/**
 * 构建 KTV 报错 / 非 KTV 的 GitHub Issue 预填链接（逐字对齐 assets/app.js `buildKtvReportUrl` L1085–1115）。
 */
export function buildKtvReportUrl(
  video: Partial<Pick<KtvVideo, "bvid" | "title" | "uploader" | "url">> | null | undefined
): string {
  const bvid = String((video && video.bvid) || "").trim();
  const title = String((video && video.title) || "").trim();
  const uploader = String((video && video.uploader) || "").trim();
  const videoUrl =
    (video && video.url) || (bvid ? `https://www.bilibili.com/video/${encodeURIComponent(bvid)}/` : "");
  const issueTitle = `[KTV纠错] ${bvid ? `${bvid} ` : ""}${title.slice(0, 60)}`;
  const body = [
    "## 问题视频信息",
    `- **BV 号**：${bvid || "（未填写）"}`,
    `- **视频标题**：${title || "（未填写）"}`,
    uploader ? `- **来源 UP 主**：${uploader}` : "",
    videoUrl ? `- **B 站链接**：${videoUrl}` : "",
    "",
    "## 问题类型",
    "- [ ] 非 KTV 字幕（录播 / 熟肉搬运 / 切片 / 非练歌）",
    "- [ ] 关联曲目或演唱者错误",
    "- [ ] 视频已失效",
    "",
    "## 补充说明",
    "（可选）",
  ]
    .filter((line) => line !== "")
    .join("\n");
  const params = new URLSearchParams({
    template: "ktv-report.md",
    labels: "ktv-review",
    title: issueTitle,
    body,
  });
  return `https://github.com/NH4ZZ/hololive-music-db/issues/new?${params.toString()}`;
}
