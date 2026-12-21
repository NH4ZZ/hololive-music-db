import { computed, ref, watch } from "vue";
import { defineStore } from "pinia";
import type { MemberViewMode } from "@/composables/useHashRoute";
import { collapseVersionRows } from "@/domain/ranking/collapse";
import {
  filterMemberCollabSongs,
  filterMemberDirectory,
  filterMemberSoloSongs,
  type KtvStatusFilter,
  type MemberSubtypeFilter,
} from "@/domain/ranking/filter";
import type { MemberSortKey, SongSortKey } from "@/domain/ranking/sort";
import { matchesMultiKeywords } from "@/domain/search";
import { computeTopCollabPartners } from "@/domain/stage";
import type { Member } from "@/types";
import { useCatalogStore } from "./catalog";
import { useModerationStore } from "./moderation";
import { useRankingStore } from "./ranking";
import { useUiStore } from "./ui";

export const useMembersStore = defineStore("members", () => {
  const catalog = useCatalogStore();
  const moderation = useModerationStore();
  const ranking = useRankingStore();
  const ui = useUiStore();

  // 目录筛选状态
  const memberSearch = ref("");
  const memberBranch = ref("ALL");
  const memberStatus = ref("ALL");
  const memberSort = ref<MemberSortKey>("views_desc");

  // 个人页状态
  const selectedMemberId = ref<string | null>(null);
  const memberViewMode = ref<MemberViewMode>("solo");
  const memberBioOpen = ref(false);

  // 单人页筛选状态
  const soloSubtype = ref<MemberSubtypeFilter>("all");
  const soloSearch = ref("");
  const soloKtv = ref<KtvStatusFilter>("ALL");
  const soloSort = ref<SongSortKey>("views_desc");

  // 合作页筛选状态
  const collabSubtype = ref<MemberSubtypeFilter>("all");
  const collabSearch = ref("");
  const collabKtv = ref<KtvStatusFilter>("ALL");
  const collabSort = ref<SongSortKey>("views_desc");
  // 常驻搭档筛选（原 stage_features.js，切成员时自动重置）
  const activePartnerId = ref<string | null>(null);

  watch(selectedMemberId, () => {
    activePartnerId.value = null;
  });

  const filteredMembers = computed(() =>
    filterMemberDirectory(catalog.indexedMembers, {
      branch: memberBranch.value,
      status: memberStatus.value,
      search: memberSearch.value,
      sort: memberSort.value,
    })
  );

  const selectedMember = computed<Member | null>(() => {
    if (!selectedMemberId.value) return null;
    return catalog.membersById.get(selectedMemberId.value) ?? null;
  });

  const membersGroupedByBranch = computed(() => {
    const byBranch = new Map<string, Member[]>();
    for (const m of catalog.indexedMembers) {
      let arr = byBranch.get(m.branch);
      if (!arr) {
        arr = [];
        byBranch.set(m.branch, arr);
      }
      arr.push(m);
    }
    return Array.from(byBranch.entries());
  });

  const soloAllSongs = computed(() => {
    const mid = selectedMemberId.value;
    if (!mid) return [];
    return catalog.indexedSongs.filter((s) => !s.isCollab && s.soloMember === mid);
  });

  const soloExactKtvCount = computed(
    () => soloAllSongs.value.filter((s) => moderation.getSongKtv(s.id).status === "exact").length
  );

  const soloRaw = computed(() => {
    const mid = selectedMemberId.value;
    if (!mid) return [];
    return filterMemberSoloSongs(
      catalog.indexedSongs,
      mid,
      {
        subtype: soloSubtype.value,
        ktvStatus: soloKtv.value,
        search: soloSearch.value,
        sort: soloSort.value,
      },
      { coverage: catalog.coverage, hiddenKtvSet: moderation.hiddenBvidSet }
    );
  });

  const soloCollapsed = computed(() =>
    collapseVersionRows(soloRaw.value, ranking.collapseVersions)
  );

  const soloCountHint = computed(() => {
    const shown = soloCollapsed.value.items.length;
    const extra = soloRaw.value.length - shown;
    return extra > 0 ? `${shown} 首（+${extra} 版本）` : `${shown} 首`;
  });

  const archivedAll = computed(() =>
    selectedMemberId.value ? catalog.getMemberArchivedSongs(selectedMemberId.value) : []
  );

  const archivedFiltered = computed(() =>
    archivedAll.value
      .filter((a) => (soloSubtype.value === "all" ? true : a.type === soloSubtype.value))
      .filter((a) =>
        matchesMultiKeywords(
          `${a.title || ""} ${a.zhTitle || ""} ${a.note || ""} ${a.platform || ""}`.toLowerCase(),
          soloSearch.value
        )
      )
  );

  const allMemberCollabs = computed(() => {
    const mid = selectedMemberId.value;
    if (!mid) return [];
    return catalog.indexedSongs.filter((s) => s.isCollab && (s.members || []).includes(mid));
  });

  const collabStats = computed(() => {
    const list = allMemberCollabs.value;
    const original = list.filter((s) => s.type === "original").length;
    const totalViews = list.reduce((acc, s) => acc + (s.views || 0), 0);
    return {
      total: list.length,
      original,
      cover: list.length - original,
      totalViews,
    };
  });

  const collabRaw = computed(() => {
    const mid = selectedMemberId.value;
    if (!mid) return [];
    return filterMemberCollabSongs(
      catalog.indexedSongs,
      mid,
      {
        subtype: collabSubtype.value,
        ktvStatus: collabKtv.value,
        search: collabSearch.value,
        sort: collabSort.value,
      },
      { coverage: catalog.coverage, hiddenKtvSet: moderation.hiddenBvidSet }
    );
  });

  const collabCollapsed = computed(() =>
    collapseVersionRows(collabRaw.value, ranking.collapseVersions)
  );

  const topCollabPartners = computed(() =>
    computeTopCollabPartners(allMemberCollabs.value, selectedMemberId.value, catalog.membersById, 6)
  );

  const collabDisplayedSongs = computed(() => {
    const items = collabCollapsed.value.items;
    const pid = activePartnerId.value;
    if (!pid) return items;
    return items.filter((s) => (s.members || []).includes(pid));
  });

  const collabCountHint = computed(() => {
    const pid = activePartnerId.value;
    if (pid) {
      const pm = catalog.membersById.get(pid);
      const pName = pm ? pm.zhName || pm.name : pid;
      return `与 ${pName} 合作 ${collabDisplayedSongs.value.length} 首`;
    }
    const shown = collabCollapsed.value.items.length;
    const extra = collabRaw.value.length - shown;
    return extra > 0 ? `${shown} 首（+${extra} 版本）` : `${shown} 首`;
  });

  function toggleCollabPartner(partnerId: string): void {
    activePartnerId.value = activePartnerId.value === partnerId ? null : partnerId;
  }

  function openMember(mid: string, mode: MemberViewMode = "solo"): void {
    if (!catalog.membersById.has(mid)) return;
    ui.activeTab = "members";
    selectedMemberId.value = mid;
    memberBioOpen.value = false;
    memberViewMode.value = mode === "collab" ? "collab" : "solo";
    soloSubtype.value = "all";
    soloSearch.value = "";
    soloKtv.value = "ALL";
    soloSort.value = "views_desc";
    collabSubtype.value = "all";
    collabSearch.value = "";
    collabKtv.value = "ALL";
    collabSort.value = "views_desc";
    activePartnerId.value = null;
    ui.closePopover();
    if (typeof window !== "undefined") {
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  }

  function backToDirectory(): void {
    selectedMemberId.value = null;
    memberViewMode.value = "solo";
    memberBioOpen.value = false;
    activePartnerId.value = null;
    ui.setPageStageAccent("");
  }

  return {
    memberSearch,
    memberBranch,
    memberStatus,
    memberSort,
    selectedMemberId,
    memberViewMode,
    memberBioOpen,
    soloSubtype,
    soloSearch,
    soloKtv,
    soloSort,
    collabSubtype,
    collabSearch,
    collabKtv,
    collabSort,
    activePartnerId,
    filteredMembers,
    selectedMember,
    membersGroupedByBranch,
    soloAllSongs,
    soloExactKtvCount,
    soloRaw,
    soloCollapsed,
    soloCountHint,
    archivedAll,
    archivedFiltered,
    allMemberCollabs,
    collabStats,
    collabRaw,
    collabCollapsed,
    topCollabPartners,
    collabDisplayedSongs,
    collabCountHint,
    toggleCollabPartner,
    openMember,
    backToDirectory,
  };
});
