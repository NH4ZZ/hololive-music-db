import { describe, expect, it } from "vitest";
import type { Member, Song } from "@/types";
import {
  computeMilestoneInsertMap,
  computeOnThisDayAnniversaries,
  computeTopCollabPartners,
  pickRandomSong,
} from "./index";

const MEMBERS: Member[] = [
  {
    id: "suisei",
    name: "Hoshimachi Suisei",
    zhName: "星街彗星",
    branch: "JP",
    status: "active",
    debut: "2018-03-22",
    soloCount: 10,
    soloOriginalCount: 5,
    soloCoverCount: 5,
    soloViews: 100_000_000,
    collabCount: 4,
  },
  {
    id: "miko",
    name: "Sakura Miko",
    zhName: "樱巫女",
    branch: "JP",
    status: "active",
    debut: "2026-03-22", // 同年不计入周年
    soloCount: 5,
    soloOriginalCount: 2,
    soloCoverCount: 3,
    soloViews: 50_000_000,
    collabCount: 4,
  },
  {
    id: "towa",
    name: "Tokoyami Towa",
    zhName: "常暗永远",
    branch: "JP",
    status: "active",
    debut: "2020-01-03",
    soloCount: 5,
    soloOriginalCount: 2,
    soloCoverCount: 3,
    soloViews: 40_000_000,
    collabCount: 2,
  },
];

const MEMBERS_BY_ID = new Map(MEMBERS.map((m) => [m.id, m]));

function makeSong(id: string, views: number, extra: Partial<Song> = {}): Song {
  return {
    id,
    title: `Song ${id}`,
    type: "original",
    isCollab: false,
    members: ["suisei"],
    views,
    ...extra,
  };
}

describe("domain/stage", () => {
  it("computes exact debut and song anniversaries and guards fuzzy bulk dates (>25)", () => {
    const now = new Date(2026, 2, 22); // 2026-03-22
    const songs = [
      makeSong("s1", 2_000_000, { publishDate: "2021-03-22" }),
      makeSong("s2", 8_000_000, { publishDate: "2023-03-22" }),
      makeSong("s3", 500_000, { publishDate: "2026-03-22" }), // 同年排除
    ];
    const res = computeOnThisDayAnniversaries(MEMBERS, songs, now);
    expect(res.month).toBe(3);
    expect(res.day).toBe(22);
    expect(res.debutHits.map((h) => [h.member.id, h.years])).toEqual([["suisei", 8]]);
    expect(res.exactSongHits.map((s) => s.id)).toEqual(["s2", "s1"]);

    // 同一 MM-DD 命中 >25 条时判定为批量模糊日期，跳过曲目周年
    const bulkSongs = Array.from({ length: 26 }, (_, i) =>
      makeSong(`b${i}`, 1_000_000 + i, { publishDate: "2022-03-22" })
    );
    const bulkRes = computeOnThisDayAnniversaries(MEMBERS, bulkSongs, now);
    expect(bulkRes.exactSongHits).toEqual([]);
  });

  it("computes milestone dividers respecting skipFirst and descending thresholds", () => {
    const songs = [
      makeSong("r1", 150_000_000),
      makeSong("r2", 90_000_000),
      makeSong("r3", 60_000_000),
      makeSong("r4", 55_000_000), // idx 3 -> 50M+
      makeSong("r5", 45_000_000), // idx 4 -> 10M+
      makeSong("r6", 12_000_000), // 同档不重复
      makeSong("r7", 6_000_000), // idx 6 -> 5M+
      makeSong("r8", 1_500_000), // idx 7 -> 1M+
      makeSong("r9", 500_000), // <1M 无里程碑
    ];

    const map = computeMilestoneInsertMap(songs, { enabled: true, skipFirst: 3 });
    expect(Array.from(map.entries()).map(([idx, m]) => [idx, m.code])).toEqual([
      [3, "50M+"],
      [4, "10M+"],
      [6, "5M+"],
      [7, "1M+"],
    ]);

    expect(computeMilestoneInsertMap(songs, { enabled: false, skipFirst: 0 }).size).toBe(0);
  });

  it("ranks top collab partners excluding self and unknown members", () => {
    const collabs: Song[] = [
      makeSong("c1", 10, { isCollab: true, members: ["suisei", "miko"] }),
      makeSong("c2", 10, { isCollab: true, members: ["suisei", "miko", "towa"] }),
      makeSong("c3", 10, { isCollab: true, members: ["suisei", "unknown_guest"] }),
    ];
    const partners = computeTopCollabPartners(collabs, "suisei", MEMBERS_BY_ID, 6);
    expect(partners).toEqual([
      { memberId: "miko", count: 2 },
      { memberId: "towa", count: 1 },
    ]);
  });

  it("avoids repeating lastSongId when random pool has multiple songs", () => {
    const pool = [makeSong("a", 10), makeSong("b", 20), makeSong("c", 30)];
    expect(pickRandomSong([], "a")).toBeNull();
    expect(pickRandomSong([pool[0]!], "a")?.id).toBe("a");
    // rng 始终返回 0 -> 初选 "a"，因与 lastSongId 撞车自动顺移避开
    const picked = pickRandomSong(pool, "a", () => 0);
    expect(picked?.id).toBe("b");
  });
});
