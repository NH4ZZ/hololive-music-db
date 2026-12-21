import type { KtvCoverageData, Member, Song } from "@/types";
import { formatCompactViews } from "@/domain/format";
import { getSongKtvInfo } from "@/domain/ktv/coverage";
import type { KtvStatusFilter } from "@/domain/ranking/filter";

export interface ExportMarkdownOptions {
  ktvStatus: KtvStatusFilter;
  minViews: number;
  limit?: number;
}

export interface ExportSongContext {
  membersById: ReadonlyMap<string, Member>;
  coverage: KtvCoverageData | null | undefined;
  hiddenKtvSet: ReadonlySet<string>;
}

const KTV_LABEL_MAP: Record<KtvStatusFilter, string> = {
  ALL: "全部",
  exact: "已有同版 KTV",
  other: "仅有他版 KTV",
  missing: "未做 KTV",
};

/**
 * 生成 Markdown 筛选歌单文本（逐字对齐 app.js `exportFilteredSongs("md")` L1369–1393）。
 */
export function formatSongsMarkdown(
  list: readonly Song[],
  options: ExportMarkdownOptions,
  ctx: ExportSongContext
): string {
  if (list.length === 0) return "";
  const limit = options.limit ?? 500;
  const minViewsLabel =
    options.minViews > 0
      ? options.minViews >= 1e6 && options.minViews % 1e6 === 0
        ? `${options.minViews / 1e6}M+`
        : `${formatCompactViews(options.minViews)}+`
      : "";

  const lines = [
    `# hololive 音乐库筛选歌单（${list.length} 首）`,
    "",
    `筛选：${KTV_LABEL_MAP[options.ktvStatus] || "全部"}${minViewsLabel ? ` / ${minViewsLabel}` : ""}`,
    "",
    "| # | 播放量 | 类型 | 状态 | 歌名 | 演唱者 | 链接 |",
    "| ---: | ---: | --- | --- | --- | --- | --- |",
  ];

  list.slice(0, limit).forEach((s, idx) => {
    const ktvSt = getSongKtvInfo(s.id, ctx.coverage, ctx.hiddenKtvSet).status;
    const stLabel =
      ktvSt === "exact" ? "已有同版" : ktvSt === "other" ? "仅有他版" : "未做 KTV";
    const kind = s.type === "original" ? "原创" : "翻唱";
    const singers = (s.members || [])
      .map((mid) => {
        const m = ctx.membersById.get(mid);
        return m ? m.zhName || m.name : mid;
      })
      .slice(0, 4)
      .join(" / ");
    const safeTitle = String(s.title || "").replace(/\|/g, "\\|");
    lines.push(
      `| ${idx + 1} | ${Number(s.views).toLocaleString("en-US")} | ${kind} | ${stLabel} | ${safeTitle} | ${singers} | https://youtu.be/${s.id} |`
    );
  });

  return lines.join("\n");
}
