import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { gunzipSync } from "node:zlib";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import type {
  KtvCoverageData,
  KtvData,
  KtvOverrides,
  MemberProfileMap,
  MusicCatalogData,
  SongTranslations,
} from "@/types";
import { formatCompactViews, padRank } from "./format";
import { buildSearchIndexes, matchesMultiKeywords, shouldDisplayZh } from "./search";
import {
  DEFAULT_PENDING_POLICY,
  filterVisibleKtvVideos,
  getHiddenKtvBvidSet,
  getOwnerUidSet,
  getTrustedUploaderUidSet,
  resolveKtvVisibility,
} from "./ktv/visibility";
import { filterKtvVideos, groupKtvVideosByUploader, sortKtvVideos } from "./ktv/filter";
import { getSongKtvInfo } from "./ktv/coverage";
import { collapseVersionRows } from "./ranking/collapse";
import {
  filterAkatsukiSongs,
  filterMemberCollabSongs,
  filterMemberDirectory,
  filterMemberSoloSongs,
  filterRankingSongs,
  type RankingFilterParams,
} from "./ranking/filter";

const REPO_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..", "..");

function loadWindowGlobal<T>(relPath: string, globalKey: string): T {
  const code = fs.readFileSync(path.join(REPO_ROOT, relPath), "utf8");
  const sandbox: { window: Record<string, unknown> } = { window: {} };
  vm.runInNewContext(code, sandbox, { filename: relPath });
  return sandbox.window[globalKey] as T;
}

const snapshot = JSON.parse(
  fs.readFileSync(path.join(REPO_ROOT, "docs/baseline/legacy-snapshot.json"), "utf8")
);
// 旧版渲染结果只与当时的输入对账。日常抓取不能改写这对文件。
const { songsJson, ktvData, coverage, profiles, translations, overrides } = JSON.parse(
  gunzipSync(fs.readFileSync(path.join(REPO_ROOT, "docs/baseline/legacy-inputs.json.gz"))).toString("utf8")
) as {
  songsJson: MusicCatalogData;
  ktvData: KtvData;
  coverage: KtvCoverageData;
  profiles: MemberProfileMap;
  translations: SongTranslations;
  overrides: KtvOverrides;
};

const indexed = buildSearchIndexes(songsJson, profiles, translations);
const emptyHiddenSet = getHiddenKtvBvidSet({
  overrides,
  adminStagedRejected: [],
  userHiddenBvids: [],
});

function defaultRankingParams(overridesParams: Partial<RankingFilterParams> = {}): RankingFilterParams {
  return {
    tab: "all",
    branch: "ALL",
    collab: "ALL",
    collabType: "ALL",
    ktvStatus: "ALL",
    minViews: 0,
    search: "",
    sort: "views_desc",
    ...overridesParams,
  };
}

function parseSummary(summary: string): { total: number; collapsed: number } {
  const mTotal = summary.match(/找到\s*([\d,]+)\s*首/);
  const mCollapsed = summary.match(/另折叠\s*([\d,]+)\s*个同曲版本/);
  return {
    total: mTotal ? Number(mTotal[1].replace(/,/g, "")) : 0,
    collapsed: mCollapsed ? Number(mCollapsed[1].replace(/,/g, "")) : 0,
  };
}

it("当前曲库经搜索索引、默认筛选和同曲折叠后，每首歌都能且只能找到一次", () => {
  const live = JSON.parse(
    fs.readFileSync(path.join(REPO_ROOT, "data/songs.json"), "utf8")
  ) as MusicCatalogData;
  const current = buildSearchIndexes(
    live,
    loadWindowGlobal<MemberProfileMap>("assets/member_profiles.js", "__HOLO_MEMBER_PROFILES__"),
    loadWindowGlobal<SongTranslations>("assets/song_translations.js", "__HOLO_SONG_ZH__")
  );
  const raw = filterRankingSongs(current.songs, defaultRankingParams(), {
    membersById: current.membersById,
    coverage: loadWindowGlobal<KtvCoverageData>("assets/ktv_coverage.js", "__HOLO_KTV_COVERAGE__"),
    hiddenKtvSet: new Set(),
  });
  const { items, groupMap } = collapseVersionRows(raw, true);
  const ids = items.flatMap((song) => (groupMap.get(song.id)?.all ?? [song]).map((s) => s.id));
  expect(live.songs.length).toBeGreaterThan(0);
  expect(new Set(ids).size).toBe(live.songs.length);
  expect(ids.sort()).toEqual(live.songs.map((s) => s.id).sort());
});

describe("P2 Domain vs P0 legacy-snapshot.json 真实数据全量对账", () => {
  it("归档输入与旧版渲染快照时间戳一致", () => {
    expect(songsJson.updatedAt).toBe(snapshot.data.songs.updatedAt);
    expect(ktvData.updatedAt).toBe(snapshot.data.ktv.updatedAt);
    expect(coverage.updatedAt).toBe(snapshot.data.coverage.updatedAt);
    expect(formatCompactViews(songsJson.stats.totalViews)).toBe(snapshot.scenarios.tab_all.statViews);
  });

  const rankingScenarios: Array<[string, Partial<RankingFilterParams>]> = [
    ["tab_all", { tab: "all" }],
    ["tab_original", { tab: "original" }],
    ["tab_cover", { tab: "cover" }],
    ["tab_collab", { tab: "collab" }],
    ["all_ktv_missing", { tab: "all", ktvStatus: "missing" }],
    ["all_ktv_other", { tab: "all", ktvStatus: "other" }],
    ["all_ktv_exact", { tab: "all", ktvStatus: "exact" }],
    ["all_minViews_10M", { tab: "all", minViews: 10_000_000 }],
    ["all_ktv_missing_minViews_10M", { tab: "all", ktvStatus: "missing", minViews: 10_000_000 }],
    ["cover_ktv_exact", { tab: "cover", ktvStatus: "exact" }],
  ];

  it.each(rankingScenarios)(
    "总榜场景 %s：折叠计数、前 30 首顺序、排名号与额外版本数 100% 匹配基线",
    (scenarioKey, paramsPatch) => {
      const expected = snapshot.scenarios[scenarioKey].ranking;
      const expCounts = parseSummary(expected.summary);

      const raw = filterRankingSongs(indexed.songs, defaultRankingParams(paramsPatch), {
        membersById: indexed.membersById,
        coverage,
        hiddenKtvSet: emptyHiddenSet,
      });
      const { items, groupMap } = collapseVersionRows(raw, true);

      expect(items.length).toBe(expCounts.total);
      expect(raw.length - items.length).toBe(expCounts.collapsed);

      const top30 = items.slice(0, 30).map((song, idx) => ({
        id: song.id,
        rank: padRank(idx + 1),
        extraVersions: groupMap.get(song.id)?.others.length ?? 0,
      }));
      const expectedTop30 = expected.top.map(
        (r: { id: string; rank: string; extraVersions: number }) => ({
          id: r.id,
          rank: r.rank,
          extraVersions: r.extraVersions,
        })
      );
      expect(top30).toEqual(expectedTop30);
    }
  );

  it("成员目录与成员个人单人/合作榜 100% 匹配基线", () => {
    // 成员目录 77 人顺序
    const dir = filterMemberDirectory(indexed.members, {
      branch: "ALL",
      status: "ALL",
      search: "",
      sort: "views_desc",
    });
    expect(dir.length).toBe(snapshot.scenarios.members_directory.members.directoryCards);
    expect(dir.slice(0, 30).map((m) => m.id)).toEqual(
      snapshot.scenarios.members_directory.members.directoryOrder
    );

    const ctx = { coverage, hiddenKtvSet: emptyHiddenSet };
    const defaultMemberFilter = {
      subtype: "all" as const,
      ktvStatus: "ALL" as const,
      search: "",
      sort: "views_desc" as const,
    };

    // Sakura Miko 单人 & 合作
    const mikoSolo = collapseVersionRows(
      filterMemberSoloSongs(indexed.songs, "Sakura Miko", defaultMemberFilter, ctx),
      true
    );
    expect(mikoSolo.items.length).toBe(
      snapshot.scenarios.member_sakura_miko_solo.members.soloRendered
    );
    expect(mikoSolo.items.slice(0, 30).map((s) => s.id)).toEqual(
      snapshot.scenarios.member_sakura_miko_solo.members.soloTop
    );

    const mikoCollab = filterMemberCollabSongs(
      indexed.songs,
      "Sakura Miko",
      defaultMemberFilter,
      ctx
    );
    expect(mikoCollab.length).toBe(
      snapshot.scenarios.member_sakura_miko_collab.members.collabRendered
    );
    expect(mikoCollab.slice(0, 30).map((s) => s.id)).toEqual(
      snapshot.scenarios.member_sakura_miko_collab.members.collabTop
    );

    // Hoshimachi Suisei 单人含折叠版本（110 -> 107 首 + 3 折叠）
    const suiseiRaw = filterMemberSoloSongs(
      indexed.songs,
      "Hoshimachi Suisei",
      defaultMemberFilter,
      ctx
    );
    const suiseiCollapsed = collapseVersionRows(suiseiRaw, true);
    expect(suiseiRaw.length).toBe(110);
    expect(suiseiCollapsed.items.length).toBe(
      snapshot.scenarios.member_hoshimachi_suisei_solo.members.soloRendered
    );
    expect(suiseiCollapsed.items.slice(0, 30).map((s) => s.id)).toEqual(
      snapshot.scenarios.member_hoshimachi_suisei_solo.members.soloTop
    );

    // Usada Pekora（旧式 #member=Usada+Pekora）
    const pekoraSolo = collapseVersionRows(
      filterMemberSoloSongs(indexed.songs, "Usada Pekora", defaultMemberFilter, ctx),
      true
    );
    expect(pekoraSolo.items.length).toBe(
      snapshot.scenarios.legacy_member_without_tab.members.soloRendered
    );
  });

  it("KTV 专区（旧版 hide 口径）数量与前 30 条顺序 100% 匹配基线，且验证 P6 show 口径数量", () => {
    const ownerUids = getOwnerUidSet(ktvData.uploaders);

    // 旧版口径（pendingPolicy: "hide"）
    const publishedVideos = filterVisibleKtvVideos(ktvData.videos, {
      overrides,
      adminStagedRejected: [],
      userHiddenBvids: [],
      ownerUids,
      pendingPolicy: "hide",
    });
    const sortedAll = sortKtvVideos(
      filterKtvVideos(publishedVideos, { performer: "ALL", search: "" }, indexed.membersById),
      "date_desc"
    );
    expect(sortedAll.length).toBe(snapshot.scenarios.tab_ktv.ktv.cards);
    expect(sortedAll.slice(0, 30).map((v) => v.bvid)).toEqual(snapshot.scenarios.tab_ktv.ktv.top);

    // 按演唱者 Sakura Miko 筛选
    const mikoKtv = sortKtvVideos(
      filterKtvVideos(
        publishedVideos,
        { performer: "member:Sakura Miko", search: "" },
        indexed.membersById
      ),
      "date_desc"
    );
    expect(mikoKtv.length).toBe(snapshot.scenarios.ktv_performer_sakura_miko.ktv.cards);
    expect(mikoKtv.map((v) => v.bvid)).toEqual(snapshot.scenarios.ktv_performer_sakura_miko.ktv.top);

    // P6 冻结策略（默认 pendingPolicy = "show"）：验证 351 + 63 = 414 无重叠撞车、覆盖全部 51 位 UP 主
    expect(DEFAULT_PENDING_POLICY).toBe("show");
    const withPendingVideos = filterVisibleKtvVideos(ktvData.videos, {
      overrides,
      adminStagedRejected: [],
      userHiddenBvids: [],
      ownerUids,
    });
    expect(withPendingVideos.length).toBe(
      snapshot.data.ktv.auditSummary.published + snapshot.data.ktv.auditSummary.pending
    );
    expect(withPendingVideos.length).toBe(414);

    // 校验 63 条 pending 均标为 isPendingReview，且 12 条 rejected 仍完全不可见
    const trustedUids = getTrustedUploaderUidSet(overrides);
    const pendingItems = withPendingVideos.filter(
      (v) =>
        resolveKtvVisibility(v, {
          overrides,
          adminStagedRejected: [],
          userHiddenBvids: [],
          ownerUids,
        }).isPendingReview
    );
    expect(pendingItems.length).toBe(snapshot.data.ktv.auditSummary.pending);
    expect(pendingItems.length).toBe(63);
    expect(withPendingVideos.some((v) => v.reviewStatus === "rejected")).toBe(false);

    // 校验按来源 UP 主分组：可见 UP 数严格等于可见视频的唯一 UID 数（其余 UP 名下仅含 rejected 视频），
    // 且 pending 条目仍受 overrides.rejected / approved 覆写优先级控制
    const hideGroups = groupKtvVideosByUploader(publishedVideos, ownerUids, { trustedUids });
    const allGroups = groupKtvVideosByUploader(withPendingVideos, ownerUids, { trustedUids });
    const uniqueVisibleUids = new Set(withPendingVideos.map((v) => String(v.uid || "unknown")));
    expect(allGroups.length).toBe(uniqueVisibleUids.size);
    expect(allGroups.length).toBe(43);
    expect(allGroups.length).toBeGreaterThan(hideGroups.length);
    for (const u of ktvData.uploaders) {
      if (!uniqueVisibleUids.has(String(u.uid))) {
        const upVideos = ktvData.videos.filter((v) => String(v.uid) === String(u.uid));
        expect(upVideos.every((v) => v.reviewStatus === "rejected")).toBe(true);
      }
    }
    const samplePending = pendingItems[0]!;
    expect(
      resolveKtvVisibility(samplePending, {
        overrides: { ...overrides, rejected_bvids: [samplePending.bvid] },
        adminStagedRejected: [],
        userHiddenBvids: [],
        ownerUids,
      })
    ).toMatchObject({ visible: false, reason: "override-rejected" });
    expect(
      resolveKtvVisibility(samplePending, {
        overrides: { ...overrides, approved_bvids: [samplePending.bvid] },
        adminStagedRejected: [],
        userHiddenBvids: [],
        ownerUids,
      })
    ).toMatchObject({ visible: true, isPendingReview: false, isOverrideApproved: true });
  });

  it("晓组织列表数量与前 30 首顺序 100% 匹配基线", () => {
    const akList = filterAkatsukiSongs(indexed.akatsukiSongs, {
      memberId: "ALL",
      type: "ALL",
      search: "",
      sort: "views_desc",
    });
    expect(akList.length).toBe(snapshot.scenarios.tab_akatsuki.akatsuki.rendered);
    expect(akList.slice(0, 30).map((s) => s.id)).toEqual(
      snapshot.scenarios.tab_akatsuki.akatsuki.top
    );
  });

  it("搜索索引支持中文译名、成员别名、日文原生标题与多关键词 AND 搜索", () => {
    const bibbidiba = indexed.songs.find((s) => s.id === "8ZP5eqm4JqM");
    expect(bibbidiba).toBeDefined();
    expect(bibbidiba!._zhTitle).toBe("BIBBIDIBA（哔哔嘀吧）");
    expect(shouldDisplayZh(bibbidiba!, bibbidiba!._zhTitle)).toBe(true);
    expect(matchesMultiKeywords(bibbidiba!._searchKey!, "星街 哔哔嘀吧")).toBe(true);
    expect(matchesMultiKeywords(bibbidiba!._searchKey!, "星街 不存在的词")).toBe(false);

    // 验证 getSongKtvInfo 在三层隐藏集变动时即时降级状态
    const ktvBefore = getSongKtvInfo("KfZR9jVP6tw", coverage, new Set());
    expect(ktvBefore.status).toBe("exact");
    const ktvAfterHideAll = getSongKtvInfo(
      "KfZR9jVP6tw",
      coverage,
      new Set([...ktvBefore.exact, ...ktvBefore.other])
    );
    expect(ktvAfterHideAll.status).toBe("missing");
  });
});
