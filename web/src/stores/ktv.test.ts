import { beforeEach, describe, expect, it } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import { parseHashRoute, serializeHashRoute } from "@/composables/useHashRoute";
import { STORAGE_KEYS } from "@/composables/useLocalStorageRef";
import { useCatalogStore } from "./catalog";
import { useKtvStore } from "./ktv";
import { useModerationStore } from "./moderation";
import { useRankingStore } from "./ranking";
import { useUiStore } from "./ui";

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

  it("keeps P4 pending policy hidden and exposes uploader grouping", () => {
    const moderation = useModerationStore();
    const ktv = useKtvStore();

    expect(moderation.pendingPolicy).toBe("hide");
    expect(moderation.visibleKtvVideos.map((v) => v.bvid)).toEqual(["BV1AAA", "BV1BBB"]);
    expect(ktv.uploaderGroups).toHaveLength(2);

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
    expect(ktv.filteredSortedVideos).toHaveLength(2);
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
});
