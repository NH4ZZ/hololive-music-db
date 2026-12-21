import { beforeEach, describe, expect, it } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import type { Member, Song } from "@/types";
import { useCatalogStore } from "./catalog";
import { useMembersStore } from "./members";
import { useRankingStore } from "./ranking";
import { useStageStore } from "./stage";
import { useUiStore } from "./ui";

const TEST_MEMBERS: Member[] = [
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
    collabCount: 2,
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
    soloViews: 20_000_000,
    collabCount: 2,
  },
];

const TEST_SONGS: Song[] = [
  {
    id: "s1",
    title: "Stellar Stellar",
    type: "original",
    isCollab: false,
    soloMember: "suisei",
    members: ["suisei"],
    views: 40_000_000,
    isPrimaryVersion: true,
    _searchKey: "stellar stellar suisei 星街彗星",
  },
  {
    id: "s2",
    title: "Bibideba",
    type: "original",
    isCollab: false,
    soloMember: "suisei",
    members: ["suisei"],
    views: 90_000_000,
    isPrimaryVersion: true,
    _searchKey: "bibideba suisei 星街彗星",
  },
  {
    id: "c1",
    title: "Animal",
    type: "cover",
    isCollab: true,
    members: ["suisei", "miko"],
    views: 15_000_000,
    isPrimaryVersion: true,
    _searchKey: "animal suisei miko",
  },
];

function seed() {
  const catalog = useCatalogStore();
  catalog.indexedMembers = TEST_MEMBERS;
  catalog.membersById = new Map(TEST_MEMBERS.map((m) => [m.id, m]));
  catalog.indexedSongs = TEST_SONGS;
  catalog.songsById = new Map(TEST_SONGS.map((s) => [s.id, s]));
  catalog.loaded = true;
}

describe("useStageStore & collab partners", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    seed();
  });

  it.each([false, true])("sorts visible ranking and member rows by their own values (collab=%s)", (isCollab) => {
    const catalog = useCatalogStore();
    const ranking = useRankingStore();
    const members = useMembersStore();
    const base = isCollab ? TEST_SONGS[2]! : TEST_SONGS[0]!;
    catalog.indexedSongs = [
      { ...base, id: "alt", views: 1, publishDate: "2025-03-01", versionGroup: "g", isPrimaryVersion: false },
      { ...base, id: "other", views: 2, publishDate: "2025-02-01" },
      { ...base, id: "main", views: 3, publishDate: "2025-01-01", versionGroup: "g" },
    ];
    members.selectedMemberId = "suisei";

    for (const key of ["views_asc", "date_desc"] as const) {
      ranking.sort = members.soloSort = members.collabSort = key;
      expect(ranking.visibleItems.map(s => s.id)).toEqual(["other", "main"]);
      expect(ranking.collapsed.groupMap.get("main")?.others.map(s => s.id)).toEqual(["alt"]);
      const rows = isCollab ? members.collabDisplayedSongs : members.soloCollapsed.items;
      expect(rows.map(s => s.id)).toEqual(["other", "main"]);
    }
    ranking.collapseVersions = false;
    expect(ranking.visibleItems.map(s => s.id)).toEqual(["alt", "other", "main"]);
    ranking.collapseVersions = true;
    ranking.minViews = 2;
    expect(ranking.visibleItems.map(s => s.id)).toEqual(["other", "main"]);
    expect(ranking.collapsed.groupMap.size).toBe(0);
  });

  it("manages MiniStageDock queue cycling, minimize and close cleanup", () => {
    const classes = new Set<string>(["vb-dock-open"]);
    const prevDoc = globalThis.document;
    Object.defineProperty(globalThis, "document", {
      value: {
        body: {
          style: { overflow: "" },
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
      const stage = useStageStore();
      stage.playSong("s1", ["s1", "s2", "c1"]);
      expect(stage.isDockOpen).toBe(true);
      expect(stage.playingSongId).toBe("s1");

      stage.playNext();
      expect(stage.playingSongId).toBe("s2");

      stage.playPrev();
      expect(stage.playingSongId).toBe("s1");

      stage.playPrev();
      expect(stage.playingSongId).toBe("c1");

      stage.toggleDockMinimize();
      expect(stage.dockMinimized).toBe(true);

      stage.closeDock();
      expect(stage.isDockOpen).toBe(false);
      expect(classes.has("vb-dock-open")).toBe(false);
    } finally {
      Object.defineProperty(globalThis, "document", { value: prevDoc, configurable: true });
    }
  });

  it("rolls random songs from all or current filtered pool and resets overflow on close", () => {
    const bodyStyle = { overflow: "hidden" };
    const prevDoc = globalThis.document;
    Object.defineProperty(globalThis, "document", {
      value: { body: { style: bodyStyle, classList: { remove: () => {} } } },
      configurable: true,
    });

    try {
      const stage = useStageStore();
      const ranking = useRankingStore();
      const ui = useUiStore();

      ui.activeTab = "cover"; // 仅 c1 为翻唱
      stage.toggleRandomScope(); // 切为 current 并抽一首
      expect(stage.randomScope).toBe("current");
      expect(ranking.filteredRaw.map((s) => s.id)).toEqual(["c1"]);
      expect(stage.randomSong?.id).toBe("c1");
      expect(stage.randomModalOpen).toBe(true);

      stage.closeRandomModal();
      expect(stage.randomModalOpen).toBe(false);
      expect(bodyStyle.overflow).toBe("");
    } finally {
      Object.defineProperty(globalThis, "document", { value: prevDoc, configurable: true });
    }
  });

  it("filters member collab list by partner and resets partner when switching member", () => {
    const members = useMembersStore();
    members.openMember("suisei", "collab");
    expect(members.topCollabPartners).toEqual([{ memberId: "miko", count: 1 }]);
    expect(members.collabDisplayedSongs.map((s) => s.id)).toEqual(["c1"]);

    members.toggleCollabPartner("miko");
    expect(members.activePartnerId).toBe("miko");
    expect(members.collabCountHint).toBe("与 樱巫女 合作 1 首");

    members.openMember("miko", "collab");
    expect(members.activePartnerId).toBeNull();
  });
});
