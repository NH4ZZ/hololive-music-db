import { describe, expect, it } from "vitest";
import type { KtvCoverageData, KtvVideo, Member, Song } from "@/types";
import { selectVisibleUploaderPills, type KtvUploaderGroup } from "./filter";
import { filterKtvGapSongs } from "./gaps";
import {
  buildKtvReportUrl,
  computeKtvPerformerCounts,
  normalizeKtvCoverUrl,
  parseKtvPerformer,
} from "./helpers";

const MEMBERS: Member[] = [
  {
    id: "suisei",
    name: "Hoshimachi Suisei",
    zhName: "星街彗星",
    branch: "JP",
    status: "active",
    soloCount: 2,
    soloOriginalCount: 2,
    soloCoverCount: 0,
    soloViews: 50_000_000,
    collabCount: 1,
  },
  {
    id: "miko",
    name: "Sakura Miko",
    zhName: "樱巫女",
    branch: "JP",
    status: "active",
    soloCount: 1,
    soloOriginalCount: 1,
    soloCoverCount: 0,
    soloViews: 12_000_000,
    collabCount: 1,
  },
];

const MEMBERS_BY_ID = new Map(MEMBERS.map((m) => [m.id, m]));

const SONGS: Song[] = [
  {
    id: "s-exact",
    title: "Bibideba",
    type: "original",
    isCollab: false,
    members: ["suisei"],
    views: 90_000_000,
    isPrimaryVersion: true,
  },
  {
    id: "s-missing-high",
    title: "Stellar Stellar",
    type: "original",
    isCollab: false,
    members: ["suisei"],
    views: 35_000_000,
    isPrimaryVersion: true,
    _zhTitle: "群星璀璨",
  },
  {
    id: "s-missing-secondary",
    title: "Stellar Stellar (Live)",
    type: "original",
    isCollab: false,
    members: ["suisei"],
    views: 25_000_000,
    isPrimaryVersion: false,
  },
  {
    id: "s-other",
    title: "Sakura Kaze",
    type: "original",
    isCollab: false,
    members: ["miko"],
    views: 15_000_000,
    isPrimaryVersion: true,
  },
  {
    id: "s-missing-low",
    title: "Small Song",
    type: "cover",
    isCollab: false,
    members: ["miko"],
    views: 500_000,
    isPrimaryVersion: true,
  },
];

const COVERAGE: KtvCoverageData = {
  summary: {
    totalKtv: 2,
    matchedExactKtv: 1,
    matchedOtherKtv: 1,
    unmatchedKtv: 0,
    ignoredKtv: 0,
    tiers: { all: { total: 4, exact: 1, other: 1, missing: 2 } },
  },
  bySong: {
    "s-exact": { exact: ["BV1EXACT"], other: [] },
    "s-other": { exact: [], other: ["BV1OTHER"] },
  },
};

describe("domain/ktv/gaps", () => {
  it("excludes exact and non-primary versions, filters by minViews and includeOther", () => {
    const missingOnly = filterKtvGapSongs(
      SONGS,
      { minViews: 10_000_000, includeOther: false, performer: "ALL", search: "" },
      { coverage: COVERAGE, hiddenKtvSet: new Set(), membersById: MEMBERS_BY_ID }
    );
    expect(missingOnly.map((x) => x.song.id)).toEqual(["s-missing-high"]);

    const withOther = filterKtvGapSongs(
      SONGS,
      { minViews: 10_000_000, includeOther: true, performer: "ALL", search: "" },
      { coverage: COVERAGE, hiddenKtvSet: new Set(), membersById: MEMBERS_BY_ID }
    );
    expect(withOther.map((x) => [x.song.id, x.ktvStatus])).toEqual([
      ["s-missing-high", "missing"],
      ["s-other", "other"],
    ]);
  });

  it("uses the ranking index for translated titles and member aliases", () => {
    const songs = SONGS.map((song) =>
      song.id === "s-missing-high" ? { ...song, _searchKey: "stellar stellar 星姐 群星璀璨" } : song
    );
    const results = filterKtvGapSongs(
      songs,
      { minViews: 10_000_000, includeOther: false, performer: "ALL", search: "星姐 群星" },
      { coverage: COVERAGE, hiddenKtvSet: new Set(), membersById: MEMBERS_BY_ID }
    );
    expect(results.map(({ song }) => song.id)).toEqual(["s-missing-high"]);
  });

  it("releases a song into gaps when its exact bvid is hidden", () => {
    const hiddenSet = new Set(["BV1EXACT"]);
    const res = filterKtvGapSongs(
      SONGS,
      { minViews: 30_000_000, includeOther: false, performer: "ALL", search: "" },
      { coverage: COVERAGE, hiddenKtvSet: hiddenSet, membersById: MEMBERS_BY_ID }
    );
    expect(res.map((x) => x.song.id)).toEqual(["s-exact", "s-missing-high"]);
  });

  it("supports member, unit and multi-keyword search filtering", () => {
    const byMember = filterKtvGapSongs(
      SONGS,
      { minViews: 0, includeOther: true, performer: "member:miko", search: "" },
      { coverage: COVERAGE, hiddenKtvSet: new Set(), membersById: MEMBERS_BY_ID }
    );
    expect(byMember.map((x) => x.song.id)).toEqual(["s-other", "s-missing-low"]);

    const byUnit = filterKtvGapSongs(
      SONGS,
      { minViews: 0, includeOther: false, performer: "unit:miComet", search: "星街 群星" },
      {
        coverage: COVERAGE,
        hiddenKtvSet: new Set(),
        membersById: MEMBERS_BY_ID,
        unitMembersMap: { miComet: ["suisei", "miko"] },
      }
    );
    expect(byUnit.map((x) => x.song.id)).toEqual(["s-missing-high"]);
  });
});

describe("domain/ktv/helpers", () => {
  it("parses performer scopes safely", () => {
    expect(parseKtvPerformer("ALL")).toEqual({ scope: "all", key: "" });
    expect(parseKtvPerformer("member:suisei")).toEqual({ scope: "member", key: "suisei" });
    expect(parseKtvPerformer("unit:miComet")).toEqual({ scope: "unit", key: "miComet" });
    expect(parseKtvPerformer("invalid")).toEqual({ scope: "all", key: "" });
  });

  it("counts singers and units across visible videos", () => {
    const videos: KtvVideo[] = [
      { bvid: "BV1", uid: "1", title: "A", singerIds: ["suisei", "miko"], groupIds: ["miComet"] },
      { bvid: "BV2", uid: "1", title: "B", singerIds: ["suisei"], groupIds: [] },
    ];
    const { singerCountMap, unitCountMap } = computeKtvPerformerCounts(videos);
    expect(singerCountMap.get("suisei")).toBe(2);
    expect(singerCountMap.get("miko")).toBe(1);
    expect(unitCountMap.get("miComet")).toBe(1);
  });

  it("normalizes cover URLs and builds GitHub issue report URL", () => {
    expect(normalizeKtvCoverUrl("http://i0.hdslb.com/a.jpg")).toBe("https://i0.hdslb.com/a.jpg");
    const url = buildKtvReportUrl({
      bvid: "BV1TEST",
      title: "【KTV】测试歌曲",
      uploader: "测试UP",
    });
    expect(url).toContain("https://github.com/NH4ZZ/hololive-music-db/issues/new?");
    expect(url).toContain("template=ktv-report.md");
    expect(url).toContain("labels=ktv-review");
    expect(url).toContain("BV1TEST");
  });
});

describe("domain/ktv/filter selectVisibleUploaderPills", () => {
  const makeGroups = (n: number): KtvUploaderGroup[] =>
    Array.from({ length: n }, (_, i) => ({
      uid: String(1000 + i),
      name: `UP_${i + 1}`,
      isOwner: i === 0,
      isTrusted: i === 0,
      pendingCount: 0,
      totalViews: (n - i) * 100,
      videos: [],
    }));

  it("returns top 18 when ALL or when active uploader is already inside top 18", () => {
    const groups = makeGroups(22);
    const allPills = selectVisibleUploaderPills(groups, "ALL", 18);
    expect(allPills).toHaveLength(18);
    expect(allPills[0]?.uid).toBe("1000");

    const topHit = selectVisibleUploaderPills(groups, "1005", 18);
    expect(topHit).toHaveLength(18);
    expect(topHit.filter((g) => g.uid === "1005")).toHaveLength(1);
  });

  it("pins an active uploader ranked beyond top 18 to the front without duplicates", () => {
    const groups = makeGroups(22);
    const pills = selectVisibleUploaderPills(groups, "1020", 18);
    expect(pills[0]?.uid).toBe("1020");
    expect(pills).toHaveLength(19);
    expect(new Set(pills.map((g) => g.uid)).size).toBe(19);
  });
});
