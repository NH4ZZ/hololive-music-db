import { describe, expect, it } from "vitest";
import { formatSongsMarkdown } from "./markdown";
import { formatSongsCsv, getSongsCsvFilename } from "./csv";
import type { KtvCoverageData, Member, Song } from "@/types";

const MEMBERS = new Map<string, Member>([
  [
    "Hoshimachi Suisei",
    {
      id: "Hoshimachi Suisei",
      name: "Hoshimachi Suisei",
      zhName: "星街彗星",
      branch: "JP",
      status: "active",
      soloCount: 1,
      soloOriginalCount: 1,
      soloCoverCount: 0,
      soloViews: 100,
      collabCount: 0,
    },
  ],
]);

const COV: KtvCoverageData = {
  summary: {
    totalKtv: 1,
    matchedExactKtv: 1,
    matchedOtherKtv: 0,
    unmatchedKtv: 0,
    ignoredKtv: 0,
    tiers: { all: { total: 2, exact: 1, other: 1, missing: 0 } },
  },
  bySong: {
    ID1: { exact: ["BV1"], other: [] },
    ID2: { exact: [], other: ["BV2"] },
  },
};

const SONGS: Song[] = [
  {
    id: "ID1",
    title: 'A | "Quote" Song',
    type: "original",
    isCollab: false,
    members: ["Hoshimachi Suisei"],
    views: 1234567,
    publishDate: "2024-03-22",
    _zhTitle: "测试译名",
  },
  {
    id: "ID2",
    title: "Cover Song",
    type: "cover",
    isCollab: true,
    members: ["Hoshimachi Suisei"],
    views: 500,
    publishDate: "2025-01-01",
    _zhTitle: "",
  },
];

describe("domain/export (markdown & csv)", () => {
  it("覆盖文件缺失时，CSV 和 Markdown 的状态保持未知", () => {
    const ctx = { membersById: MEMBERS, coverage: null, hiddenKtvSet: new Set<string>() };
    const csv = formatSongsCsv(SONGS, ctx);
    const md = formatSongsMarkdown(SONGS, { ktvStatus: "ALL", minViews: 0 }, ctx);
    expect(csv.match(/,"未知",/g)).toHaveLength(2);
    expect(md.match(/\| 未知 \|/g)).toHaveLength(2);
    expect(csv + md).not.toContain("未做 KTV");
  });

  it("formatSongsMarkdown 正确输出表头、管道符转义与隐藏后的 KTV 状态", () => {
    const md = formatSongsMarkdown(
      SONGS,
      { ktvStatus: "missing", minViews: 10_000_000 },
      { membersById: MEMBERS, coverage: COV, hiddenKtvSet: new Set(["BV1"]) }
    );
    expect(md).toContain("# hololive 音乐库筛选歌单（2 首）");
    expect(md).toContain("筛选：未做 KTV / 10M+");
    // BV1 被隐藏后 ID1 状态变为「未做 KTV」，且 `|` 转义为 `\|`
    expect(md).toContain(
      '| 1 | 1,234,567 | 原创 | 未做 KTV | A \\| "Quote" Song | 星街彗星 | https://youtu.be/ID1 |'
    );
    expect(md).toContain(
      "| 2 | 500 | 翻唱 | 仅有他版 | Cover Song | 星街彗星 | https://youtu.be/ID2 |"
    );
  });

  it("formatSongsCsv 输出 UTF-8 BOM、CRLF 与双引号转义，文件名与旧版一致", () => {
    const csv = formatSongsCsv(SONGS, {
      membersById: MEMBERS,
      coverage: COV,
      hiddenKtvSet: new Set(),
    });
    expect(csv.startsWith("\uFEFF")).toBe(true);
    const lines = csv.slice(1).split("\r\n");
    expect(lines).toHaveLength(3);
    expect(lines[0]).toBe(
      '"名次","播放量","类型","合作","KTV状态","歌名","中文译名","演唱者","发布日期","YouTube链接"'
    );
    expect(lines[1]).toBe(
      '"1","1234567","原创","单人","已有同版","A | ""Quote"" Song","测试译名","星街彗星","2024-03-22","https://www.youtube.com/watch?v=ID1"'
    );
    expect(getSongsCsvFilename("ALL")).toBe("hololive-songs-filtered.csv");
    expect(getSongsCsvFilename("missing")).toBe("hololive-songs-missing.csv");
  });
});
