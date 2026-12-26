import { describe, expect, it } from "vitest";
import type { Member, Song, ViewTrendsData } from "@/types";
import { parseViewTrendsPayload } from "@/data/loaders/trendsLoader";
import {
  buildNewSongEntries,
  buildRisingEntries,
  formatWindowRangeLabel,
  passesPctBaselineGuard,
  resolveActiveTrendWindowKey,
} from "./trends";

function makeSong(id: string, views: number, overrides: Partial<Song> = {}): Song {
  return {
    id,
    title: `Song ${id}`,
    type: "original",
    isCollab: false,
    soloMember: "Sakura Miko",
    members: ["Sakura Miko"],
    views,
    publishDate: "2026-12-01",
    channel: "Miko Ch.",
    duration: 210,
    versionKind: "mv",
    versionGroup: "",
    isPrimaryVersion: true,
    _searchKey: `song ${id} miko`.toLowerCase(),
    ...overrides,
  };
}

const MEMBERS_MAP = new Map<string, Member>([
  [
    "Sakura Miko",
    {
      id: "Sakura Miko",
      name: "Sakura Miko",
      zhName: "樱巫女",
      branch: "JP",
      gen: "0期生",
      status: "active",
      soloCount: 1,
      soloOriginalCount: 1,
      soloCoverCount: 0,
      soloViews: 100000,
      collabCount: 0,
    },
  ],
]);

const CTX = {
  membersById: MEMBERS_MAP,
  unitMembersMap: undefined,
  coverage: null,
  hiddenKtvSet: new Set<string>(),
};

describe("trends 领域逻辑与运行时校验", () => {
  it("严格隔离新曲、过滤负增量/零增量，并校验增长率基数保护与 prevViews=0 除零安全", () => {
    const songs = [
      makeSong("big_delta", 200_000),
      makeSong("high_pct_ok", 30_000),
      makeSong("low_base_spike", 50_200),
      makeSong("tiny_noise", 1_500),
      makeSong("zero_prev", 8_000),
      makeSong("negative", 45_000),
      makeSong("brand_new", 900_000),
    ];
    const songsById = new Map(songs.map((s) => [s.id, s]));

    const window7d = {
      available: true,
      targetDays: 7,
      actualDays: 6,
      fromDate: "2026-12-20",
      toDate: "2026-12-26",
      reason: "",
      eligibleCount: 6,
      newSongCount: 1,
      newSongIds: ["brand_new"],
      bySong: {
        big_delta: { delta: 50_000, pct: 33.33, prevViews: 150_000, dailyAvg: 8333 },
        high_pct_ok: { delta: 15_000, pct: 100.0, prevViews: 15_000, dailyAvg: 2500 },
        low_base_spike: { delta: 50_000, pct: 25000.0, prevViews: 200, dailyAvg: 8333 },
        tiny_noise: { delta: 1_000, pct: 200.0, prevViews: 500, dailyAvg: 167 },
        zero_prev: { delta: 8_000, pct: null, prevViews: 0, dailyAvg: 1333 },
        negative: { delta: -5_000, pct: null, prevViews: 50_000, dailyAvg: 0 },
      },
    };

    // 1. 按增量排序：排除负增量与新曲，保留正常正增长、low_base_spike 与 zero_prev
    const byDelta = buildRisingEntries(
      songs,
      window7d,
      {
        sort: "delta",
        songType: "ALL",
        branch: "ALL",
        ktvStatus: "ALL",
        search: "",
        minPctPrevViews: 10_000,
        minPctDelta: 5_000,
      },
      CTX
    );
    expect(byDelta.map((e) => e.song.id)).toEqual([
      "low_base_spike",
      "big_delta",
      "high_pct_ok",
      "zero_prev",
      "tiny_noise",
    ]);

    // 2. 按增长率排序：要求同时满足旧基线 >= 1万 且 增量 >= 5千，挡掉 low_base_spike、tiny_noise 与 zero_prev
    const byPct = buildRisingEntries(
      songs,
      window7d,
      {
        sort: "pct",
        songType: "ALL",
        branch: "ALL",
        ktvStatus: "ALL",
        search: "",
        minPctPrevViews: 10_000,
        minPctDelta: 5_000,
      },
      CTX
    );
    expect(byPct.map((e) => e.song.id)).toEqual(["high_pct_ok", "big_delta"]);
    expect(
      passesPctBaselineGuard({ delta: 8_000, pct: null, prevViews: 0, dailyAvg: 1333 }, 10_000, 5_000)
    ).toBe(false);

    // 3. 新曲单独归类展示
    const newEntries = buildNewSongEntries(
      songsById,
      window7d,
      { songType: "ALL", branch: "ALL", ktvStatus: "ALL", search: "" },
      CTX
    );
    expect(newEntries.map((e) => e.song.id)).toEqual(["brand_new"]);
    expect(newEntries[0]?.isNew).toBe(true);
  });

  it("窗口回退与区间展示文案准确反映实际跨度天数", () => {
    const data: ViewTrendsData = {
      schemaVersion: 1,
      generatedAt: "2026-12-26T17:30:00+08:00",
      snapshotDates: ["2026-12-18", "2026-12-20", "2026-12-26"],
      defaultWindow: "7d",
      minPctPrevViews: 10_000,
      minPctDelta: 5_000,
      windows: {
        "1d": {
          available: false,
          targetDays: 1,
          actualDays: 6,
          fromDate: null,
          toDate: "2026-12-26",
          reason: "待明日日更后解锁",
          eligibleCount: 0,
          newSongCount: 0,
          newSongIds: [],
          bySong: {},
        },
        "7d": {
          available: true,
          targetDays: 7,
          actualDays: 6,
          fromDate: "2026-12-20",
          toDate: "2026-12-26",
          reason: "",
          eligibleCount: 10,
          newSongCount: 2,
          newSongIds: [],
          bySong: {},
        },
        "30d": {
          available: false,
          targetDays: 30,
          actualDays: 8,
          fromDate: null,
          toDate: "2026-12-26",
          reason: "需积累 15 天",
          eligibleCount: 0,
          newSongCount: 0,
          newSongIds: [],
          bySong: {},
        },
      },
    };

    expect(resolveActiveTrendWindowKey(data, "1d")).toBe("7d");
    expect(formatWindowRangeLabel("7d", data.windows["7d"])).toBe(
      "近 7 日 · 实际 6 天 (12/20 → 12/26)"
    );
  });

  it("parseViewTrendsPayload 对损坏 JSON 或非有限数值能安全过滤或降级返回 null", () => {
    expect(parseViewTrendsPayload(null)).toBeNull();
    expect(parseViewTrendsPayload({ windows: {} })).toBeNull();

    const parsed = parseViewTrendsPayload({
      schemaVersion: 1,
      generatedAt: "2026-12-26T17:30:00+08:00",
      snapshotDates: ["2026-12-20", "2026-12-26"],
      defaultWindow: "7d",
      windows: {
        "1d": { available: false, bySong: {}, newSongIds: [] },
        "7d": {
          available: true,
          targetDays: 7,
          actualDays: 6,
          fromDate: "2026-12-20",
          toDate: "2026-12-26",
          bySong: {
            good: { delta: 1000, pct: 5.5, prevViews: 20000, dailyAvg: 167 },
            broken_nan: { delta: Number.NaN, pct: 1, prevViews: 100, dailyAvg: 1 },
            broken_neg: { delta: -10, pct: 1, prevViews: 100, dailyAvg: 1 },
          },
          newSongIds: ["n1", 123, ""],
        },
        "30d": { available: false, bySong: {}, newSongIds: [] },
      },
    });
    expect(parsed).not.toBeNull();
    expect(Object.keys(parsed!.windows["7d"].bySong)).toEqual(["good"]);
    expect(parsed!.windows["7d"].newSongIds).toEqual(["n1"]);
  });
});
