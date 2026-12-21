import { beforeEach, describe, expect, it } from "vitest";
import { computed, effectScope, nextTick } from "vue";
import { createPinia, setActivePinia } from "pinia";
import { useKtvVersions } from "@/components/ktv/useKtvVersions";
import { parseHashRoute, serializeHashRoute } from "@/composables/useHashRoute";
import { STORAGE_KEYS } from "@/composables/useLocalStorageRef";
import { useCatalogStore } from "./catalog";
import { useKtvStore } from "./ktv";
import { useModerationStore } from "./moderation";
import { useRankingStore } from "./ranking";
import { useUiStore } from "./ui";
import type { ModerationRepository, SubtitleRequestRepository } from "@/data/repositories";
import { sortKtvVideos } from "@/domain/ktv/filter";

function createMemoryStorage() {
  const map = new Map<string, string>();
  return {
    getItem: (k: string) => (map.has(k) ? map.get(k)! : null),
    setItem: (k: string, v: string) => {
      map.set(k, String(v));
    },
    removeItem: (k: string) => {
      map.delete(k);
    },
    clear: () => map.clear(),
  };
}

function seedCatalog() {
  const catalog = useCatalogStore();
  catalog.ktv = {
    uploaders: [
      { uid: "399214913", name: "站长", isOwner: true },
      { uid: "510429025", name: "HanayumeCh", isOwner: false },
    ],
    videos: [
      {
        bvid: "BV1AAA",
        uid: "399214913",
        uploader: "站长",
        title: "【KTV】Stellar Stellar / 星街すいせい (on vocal)",
        views: 12000,
        publishDate: "2025-01-10",
        singerIds: ["suisei"],
        groupIds: [],
        reviewStatus: "published",
      },
      {
        bvid: "BV1BBB",
        uid: "510429025",
        uploader: "HanayumeCh",
        title: "【纯K】Stellar Stellar 星街彗星 (off vocal)",
        views: 8000,
        publishDate: "2025-01-12",
        singerIds: ["suisei"],
        groupIds: [],
        reviewStatus: "published",
      },
      {
        bvid: "BV1PEND",
        uid: "999999",
        uploader: "外部UP",
        title: "【KTV】待审核测试曲",
        views: 500,
        publishDate: "2025-02-01",
        singerIds: ["suisei"],
        groupIds: [],
        reviewStatus: "pending",
      },
    ],
  };
  catalog.coverage = {
    summary: {
      totalKtv: 2,
      matchedExactKtv: 2,
      matchedOtherKtv: 0,
      unmatchedKtv: 0,
      ignoredKtv: 0,
      tiers: { all: { total: 2, exact: 1, other: 0, missing: 1 } },
    },
    bySong: {
      "song-1": { exact: ["BV1AAA", "BV1BBB"], other: [] },
    },
  };
  catalog.indexedMembers = [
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
      collabCount: 0,
    },
  ];
  catalog.membersById = new Map(catalog.indexedMembers.map((m) => [m.id, m]));
  catalog.indexedSongs = [
    {
      id: "song-1",
      title: "Stellar Stellar",
      type: "original",
      isCollab: false,
      members: ["suisei"],
      views: 35_000_000,
      isPrimaryVersion: true,
    },
    {
      id: "song-2",
      title: "Ghost",
      type: "original",
      isCollab: false,
      members: ["suisei"],
      views: 20_000_000,
      isPrimaryVersion: true,
    },
  ];
  catalog.songsById = new Map(catalog.indexedSongs.map((s) => [s.id, s]));
  catalog.loaded = true;
}

describe("useKtvStore", () => {
  beforeEach(() => {
    const storage = createMemoryStorage();
    Object.defineProperty(globalThis, "localStorage", {
      value: storage,
      configurable: true,
    });
    setActivePinia(createPinia());
    seedCatalog();
  });

  it("enables P6 plan-A pending policy by default and tags trusted/pending uploaders", () => {
    const catalog = useCatalogStore();
    catalog.overrides = {
      approved_bvids: [],
      rejected_bvids: [],
      trusted_uploaders: [{ uid: "510429025", name: "HanayumeCh" }],
      notes: {},
    };
    const moderation = useModerationStore();
    const ktv = useKtvStore();

    expect(moderation.pendingPolicy).toBe("show");
    expect(moderation.visibleKtvVideos.map((v) => v.bvid)).toEqual(["BV1AAA", "BV1BBB", "BV1PEND"]);
    expect(moderation.pendingKtvCount).toBe(1);
    expect(ktv.uploaderGroups).toHaveLength(3);

    const pendingVis = moderation.getVideoVisibility(catalog.ktv.videos[2]);
    expect(pendingVis).toMatchObject({
      visible: true,
      isPendingReview: true,
      isTrustedUploader: false,
      isOwner: false,
    });
    const trustedVis = moderation.getVideoVisibility(catalog.ktv.videos[1]);
    expect(trustedVis).toMatchObject({
      visible: true,
      isPendingReview: false,
      isTrustedUploader: true,
      isOwner: false,
    });

    const extGroup = ktv.uploaderGroups.find((g) => g.uid === "999999");
    expect(extGroup).toMatchObject({ isOwner: false, isTrusted: false, pendingCount: 1 });
    const trustedGroup = ktv.uploaderGroups.find((g) => g.uid === "510429025");
    expect(trustedGroup).toMatchObject({ isOwner: false, isTrusted: true, pendingCount: 0 });

    // pending 条目支持同等用户隐藏与站长剔除
    ktv.hideForUser("BV1PEND");
    expect(moderation.visibleKtvVideos.map((v) => v.bvid)).toEqual(["BV1AAA", "BV1BBB"]);
    expect(moderation.pendingKtvCount).toBe(0);
    ktv.restoreAllUserHidden();
    expect(moderation.pendingKtvCount).toBe(1);

    // overrides.approved_bvids 优先消除 pending 标记
    catalog.overrides = {
      ...catalog.overrides,
      approved_bvids: ["BV1PEND"],
    };
    expect(moderation.pendingKtvCount).toBe(0);
    expect(moderation.getVideoVisibility(catalog.ktv.videos[2]).isPendingReview).toBe(false);

    ktv.selectUploader("510429025");
    expect(ktv.mode).toBe("uploader");
    expect(ktv.activeUploaderGroup?.name).toBe("HanayumeCh");

    ktv.setMode("all");
    expect(ktv.uploader).toBe("ALL");
  });

  it("persists pickerSection and pickerOnlyWithKtv without polluting storage when viewing gaps", () => {
    const ktv = useKtvStore();

    ktv.setPickerSection("members");
    expect(localStorage.getItem(STORAGE_KEYS.KTV_PICKER_SECTION)).toBe("members");

    ktv.openPickerGaps();
    expect(ktv.pickerShowGaps).toBe(true);
    // 热门缺口视图保持内存态，不污染既有 storage 键
    expect(localStorage.getItem(STORAGE_KEYS.KTV_PICKER_SECTION)).toBe("members");

    ktv.togglePickerOnlyWithKtv();
    expect(ktv.pickerOnlyWithKtv).toBe(true);
    expect(localStorage.getItem(STORAGE_KEYS.KTV_PICKER_ONLY_KTV)).toBe("1");
  });

  it("updates version modal items reactively on hide/reject and closes when empty", () => {
    const ktv = useKtvStore();

    ktv.openVersionModal("BV1AAA");
    expect(ktv.activeVersionModalBundle?.items.map((v) => v.bvid)).toEqual(["BV1AAA", "BV1BBB"]);

    ktv.hideForUser("BV1AAA");
    expect(ktv.activeVersionModalBundle?.items.map((v) => v.bvid)).toEqual(["BV1BBB"]);
    expect(ktv.userHiddenActiveCount).toBe(1);

    ktv.stageAdminReject("BV1BBB");
    expect(ktv.activeVersionModalBundle).toBeNull();
    expect(ktv.isVersionModalOpen).toBe(false);

    ktv.undoLastAdminReject();
    ktv.restoreAllUserHidden();
    expect(ktv.userHiddenActiveCount).toBe(0);
    expect(ktv.filteredSortedVideos).toHaveLength(3);
  });

  it("keeps preview, language counts and report links in sync after filtering, hiding and reopening", async () => {
    const catalog = useCatalogStore();
    catalog.ktv = {
      ...catalog.ktv,
      videos: catalog.ktv.videos.map((video) => video.bvid === "BV1BBB"
        ? { ...video, title: "【英语填词】Stellar Stellar 星街彗星" }
        : video),
    };
    const ktv = useKtvStore();
    const scope = effectScope();
    const modal = scope.run(useKtvVersions)!;
    try {
      ktv.openVersionModal("BV1AAA");
      expect(modal.languageOptions.value.map(({ key, count }) => [key, count])).toEqual([
        ["ALL", 2], ["plain", 1], ["en_adapt", 1],
      ]);
      ktv.setVersionModalLangFilter("en_adapt");
      expect(modal.visible.value.map((item) => item.video.bvid)).toEqual(["BV1BBB"]);
      expect(modal.preview.value?.url).toContain("BV1BBB");
      expect(modal.preview.value?.reportUrl).toContain("BV1BBB");

      ktv.hideForUser("BV1BBB");
      await nextTick();
      expect(ktv.versionModalLangFilter).toBe("ALL");
      expect(modal.languageOptions.value).toEqual([]);
      expect(modal.preview.value?.video.bvid).toBe("BV1AAA");

      ktv.closeVersionModal();
      expect(modal.preview.value).toBeUndefined();
      ktv.openVersionModal("BV1PEND");
      expect(modal.preview.value?.isPendingReview).toBe(true);
      expect(modal.matchNotice.value).toContain("核验");
      expect(modal.matchNotice.value).not.toContain("库外");
    } finally {
      scope.stop();
    }
  });

  it("does not count unavailable coverage as gaps, even with other versions included", () => {
    const catalog = useCatalogStore();
    const ktv = useKtvStore();
    const ranking = useRankingStore();
    catalog.coverage = null;
    expect(ktv.gapSongs).toHaveLength(0);
    ktv.gapIncludeOther = true;
    expect(ktv.gapSongs).toHaveLength(0);
    ranking.ktvStatus = "missing";
    expect(ranking.totalCount).toBe(0);
    ranking.ktvStatus = "noExact";
    expect(ranking.totalCount).toBe(0);
  });

  it("jumps from gaps to main ranking tab with missing KTV filter and drawer open", () => {
    const ktv = useKtvStore();
    const ui = useUiStore();
    const ranking = useRankingStore();

    ui.activeTab = "ktv";
    ktv.openPicker(true);
    expect(ktv.gapSongs.map((g) => g.song.id)).toEqual(["song-2"]);

    ktv.openRankingGaps(10_000_000);
    expect(ktv.pickerOpen).toBe(false);
    expect(ui.activeTab).toBe("all");
    expect(ranking.ktvStatus).toBe("missing");
    expect(ranking.minViews).toBe(10_000_000);
    expect(ranking.filterDrawerOpen).toBe(true);
  });

  it.each(["member:suisei", "unit:miComet"])("keeps the full gap scope on the ranking for %s", (performer) => {
    const catalog = useCatalogStore();
    const ktv = useKtvStore();
    const ranking = useRankingStore();
    const ui = useUiStore();
    const ghost = catalog.indexedSongs[1]!;
    catalog.indexedSongs = [
      ghost,
      { ...ghost, id: "other", title: "GHOST (MV)" },
      { ...ghost, id: "different", title: "Another Song" },
      { ...ghost, id: "elsewhere", members: ["other-member"] },
      { ...ghost, id: "secondary", isPrimaryVersion: false },
      { ...ghost, id: "too-low", views: 2 },
    ];
    catalog.coverage!.bySong.other = { exact: [], other: ["BV1AAA"] };
    catalog.avatars = { ...catalog.avatars, unitMembers: { miComet: ["suisei", "miko"] } };

    ui.activeTab = "ktv";
    ui.ktvPerformer = performer;
    ktv.openPicker(true);
    ktv.pickerSearch = "ghost";
    ktv.gapIncludeOther = true;
    expect(ktv.gapSongs.map((g) => g.song.id)).toEqual(["song-2", "other"]);
    ktv.openRankingGaps(10_000_000);
    expect(ranking.visibleItems.map(s => s.id)).toEqual(["song-2", "other"]);
    expect(ranking.search).toBe("ghost");
    expect(ranking.buildMarkdownExport()).toContain("含仅有他版");

    ranking.ktvStatus = "missing";
    expect(ranking.visibleItems.map(s => s.id)).toEqual(["song-2"]);
    ranking.search = "";
    expect(ranking.visibleItems.map(s => s.id)).toEqual(["song-2", "different"]);
    ranking.resetFilters();
    expect(ranking.totalCount).toBe(6);

    // 从覆盖概览跳转时，不应沿用上一次点歌台的范围。
    ktv.openRankingGaps(10_000_000);
    expect(ranking.visibleItems.map(s => s.id)).toEqual(["song-2", "different", "elsewhere", "secondary"]);
  });

  it("clears body overlay classes on close and keeps hash route contract consistent when leaving ktv", () => {
    const classes = new Set<string>(["ktv-modal-open", "ktv-picker-open"]);
    const prevDoc = globalThis.document;
    Object.defineProperty(globalThis, "document", {
      value: {
        body: {
          classList: {
            remove: (cls: string) => classes.delete(cls),
            add: (cls: string) => classes.add(cls),
            toggle: (cls: string, force?: boolean) => {
              if (force) classes.add(cls);
              else classes.delete(cls);
            },
          },
        },
      },
      configurable: true,
    });
    try {
      const ktv = useKtvStore();
      const ui = useUiStore();
      const catalog = useCatalogStore();

      ktv.openPicker(false);
      ktv.closePicker();
      expect(classes.has("ktv-picker-open")).toBe(false);

      ktv.openVersionModal("BV1AAA");
      ktv.closeVersionModal();
      expect(classes.has("ktv-modal-open")).toBe(false);

      ui.activeTab = "ktv";
      ui.ktvPerformer = "member:suisei";
      expect(
        serializeHashRoute({
          tab: ui.activeTab,
          selectedMemberId: null,
          memberViewMode: "solo",
          ktvStatus: "ALL",
          minViews: 0,
          ktvPerformer: ui.ktvPerformer,
          akatsukiMember: "ALL",
        })
      ).toBe("#tab=ktv&ktvPerformer=member%3Asuisei");

      // 切出 ktv 时不向其他 Tab 泄漏 ktvPerformer；浏览器后退回 #tab=ktv 时按契约恢复 ALL
      ui.activeTab = "all";
      expect(
        serializeHashRoute({
          tab: ui.activeTab,
          selectedMemberId: null,
          memberViewMode: "solo",
          ktvStatus: "ALL",
          minViews: 0,
          ktvPerformer: ui.ktvPerformer,
          akatsukiMember: "ALL",
        })
      ).toBe("#tab=all");
      expect(parseHashRoute("#tab=ktv", catalog.membersById).ktvPerformer).toBe("ALL");
    } finally {
      Object.defineProperty(globalThis, "document", {
        value: prevDoc,
        configurable: true,
      });
    }
  });

  it("delegates reject/undo/report to injected repositories and preserves tie-breaker weighting", async () => {
    const moderation = useModerationStore();
    const ktv = useKtvStore();
    const ui = useUiStore();

    const remoteRejected: string[] = [];
    const mockModerationRepo: ModerationRepository = {
      backend: "cloudflare",
      capabilities: {
        realtime: true,
        requiresAuth: true,
        canExportFile: false,
        modeLabel: "Cloudflare Workers + D1",
      },
      loadOverrides: async () => ({ overrides: null, loaded: true, error: null }),
      listPendingRejects: async () => [...remoteRejected],
      readPendingRejectsSync: () => [...remoteRejected],
      reject: async (bvid) => {
        if (!remoteRejected.includes(bvid)) remoteRejected.push(bvid);
        return [...remoteRejected];
      },
      undoReject: async () => {
        const removed = remoteRejected.pop() ?? null;
        return { removed, remaining: [...remoteRejected] };
      },
      buildExportPayload: async () => ({
        approved_bvids: [],
        rejected_bvids: [...remoteRejected],
        trusted_uploaders: [],
        notes: {},
      }),
      buildExportPayloadSync: () => ({
        approved_bvids: [],
        rejected_bvids: [...remoteRejected],
        trusted_uploaders: [],
        notes: {},
      }),
      getEditOverridesUrl: () => null,
    };

    const mockSubtitleRepo: SubtitleRequestRepository = {
      backend: "cloudflare",
      capabilities: {
        realtime: true,
        requiresAuth: false,
        supportsListing: true,
        supportsVoting: true,
        channelLabel: "Workers Queue",
      },
      list: async () => [],
      buildExternalUrl: (draft) => `https://example.test/report/${draft.video?.bvid || "none"}`,
      submit: async (draft) => ({
        mode: "external-url",
        url: `https://example.test/report/${draft.video?.bvid || "none"}`,
      }),
    };

    moderation.setRepositories({
      moderation: mockModerationRepo,
      subtitleRequest: mockSubtitleRepo,
    });

    expect(moderation.capabilities.realtime).toBe(true);
    expect(moderation.editOverridesUrl).toBeNull();
    expect(moderation.buildReportUrl({ bvid: "BV1PEND" })).toBe("https://example.test/report/BV1PEND");

    ktv.stageAdminReject("BV1PEND");
    await Promise.resolve();
    expect(remoteRejected).toEqual(["BV1PEND"]);
    expect(ui.toastMessage).toContain("已全站剔除 BV1PEND");

    ktv.undoLastAdminReject();
    await Promise.resolve();
    expect(remoteRejected).toEqual([]);

    // 平手加权：同日期同播放量时，已核验站长 > 已核验信任 UP > 外部待核验 UP
    const tied = sortKtvVideos(
      [
        { bvid: "BV_EXT", uid: "999", title: "X", views: 1000, publishDate: "2025-03-01", reviewStatus: "pending" },
        { bvid: "BV_TRUST", uid: "510429025", title: "Y", views: 1000, publishDate: "2025-03-01", reviewStatus: "published" },
        { bvid: "BV_OWN", uid: "399214913", title: "Z", views: 1000, publishDate: "2025-03-01", reviewStatus: "published" },
      ],
      "date_desc",
      {
        ownerUids: new Set(["399214913"]),
        trustedUids: new Set(["510429025"]),
      }
    );
    expect(tied.map((v) => v.bvid)).toEqual(["BV_OWN", "BV_TRUST", "BV_EXT"]);
  });

  it("reactively updates buildExportPayload when staging/undoing rejects over remote overrides", () => {
    const catalog = useCatalogStore();
    catalog.overrides = {
      approved_bvids: [],
      rejected_bvids: ["BV_REMOTE_1"],
      trusted_uploaders: [{ uid: "510429025", name: "HanayumeCh" }],
      notes: {},
    };
    const moderation = useModerationStore();
    const ktv = useKtvStore();

    const mergedCount = computed(() => moderation.buildExportPayload().rejected_bvids.length);
    expect(mergedCount.value).toBe(1);

    ktv.stageAdminReject("BV1PEND");
    expect(mergedCount.value).toBe(2);
    expect(moderation.buildExportPayload().rejected_bvids).toEqual(["BV_REMOTE_1", "BV1PEND"]);

    ktv.undoLastAdminReject();
    expect(mergedCount.value).toBe(1);
    expect(moderation.buildExportPayload().rejected_bvids).toEqual(["BV_REMOTE_1"]);
  });
});
