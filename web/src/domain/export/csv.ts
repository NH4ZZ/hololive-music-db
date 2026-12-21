import type { Song } from "@/types";
import { getSongKtvInfo } from "@/domain/ktv/coverage";
import type { KtvStatusFilter } from "@/domain/ranking/filter";
import type { ExportSongContext } from "./markdown";

function csvCell(val: unknown): string {
  return `"${String(val ?? "").replace(/"/g, '""')}"`;
}

/**
 * 生成带 UTF-8 BOM 与 CRLF 换行的 CSV 文本（逐字对齐 app.js `exportFilteredSongs("csv")` L1408–1430）。
 */
export function formatSongsCsv(list: readonly Song[], ctx: ExportSongContext): string {
  if (list.length === 0) return "";
  const rows: string[] = [
    [
      "名次",
      "播放量",
      "类型",
      "合作",
      "KTV状态",
      "歌名",
      "中文译名",
      "演唱者",
      "发布日期",
      "YouTube链接",
    ]
      .map(csvCell)
      .join(","),
  ];

  list.forEach((s, idx) => {
    const ktvSt = getSongKtvInfo(s.id, ctx.coverage, ctx.hiddenKtvSet).status;
    const stLabel =
      ktvSt === "exact" ? "已有同版" : ktvSt === "other" ? "仅有他版" : "未做 KTV";
    const singers = (s.members || [])
      .map((mid) => {
        const m = ctx.membersById.get(mid);
        return m ? m.zhName || m.name : mid;
      })
      .join(" / ");

    rows.push(
      [
        idx + 1,
        s.views || 0,
        s.type === "original" ? "原创" : "翻唱",
        s.isCollab ? "合作" : "单人",
        stLabel,
        s.title || "",
        s._zhTitle || "",
        singers,
        s.publishDate || "",
        `https://www.youtube.com/watch?v=${s.id}`,
      ]
        .map(csvCell)
        .join(",")
    );
  });

  return `\uFEFF${rows.join("\r\n")}`;
}

export function getSongsCsvFilename(ktvStatus: KtvStatusFilter): string {
  return `hololive-songs-${ktvStatus === "ALL" ? "filtered" : ktvStatus}.csv`;
}
