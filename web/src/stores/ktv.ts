import { computed, ref, shallowRef, watch } from "vue";
import { defineStore } from "pinia";
import { readStorage, STORAGE_KEYS, writeStorage } from "@/composables/useLocalStorageRef";
import { buildKtvCoverageReverseMap } from "@/domain/ktv/coverage";
import {
  filterKtvVideos,
  groupKtvVideosByUploader,
  sortKtvVideos,
  type KtvSortKey,
  type KtvUploaderGroup,
} from "@/domain/ktv/filter";
import { filterKtvGapSongs, type KtvGapSongItem } from "@/domain/ktv/gaps";
import { computeKtvPerformerCounts } from "@/domain/ktv/helpers";
import {
  collectKtvVersionGroup,
  type KtvVersionGroupBundle,
} from "@/domain/ktv/versionGroup";
import type { KtvVideo } from "@/types";
import { useCatalogStore } from "./catalog";
import { useModerationStore } from "./moderation";
import { useRankingStore } from "./ranking";
import { useUiStore } from "./ui";

/**
 * KTV 主列表模式（冻结约束：主列表右侧切换栏仅保留「全部曲目 / 按来源 UP 主」，
 * 「热门缺口」保留在点歌台 `KtvArtistPicker` 视图内，绝不恢复到主列表切换栏）。
 */
export type KtvMainMode = "all" | "uploader";
export type KtvPickerSection = "all" | "members" | "units";
export type KtvModalLangFilter = "ALL" | "plain" | "en_adapt" | "ja_adapt" | "bilingual";

interface VersionModalSeed {
  clicked: KtvVideo;
  orderedBvids: string[];
  matchedSongs: KtvVersionGroupBundle["matchedSongs"];
  headingTitle: string;
}

function readInitialPickerSection(): KtvPickerSection {
  const saved = readStorage(STORAGE_KEYS.KTV_PICKER_SECTION, "all");
  return saved === "members" || saved === "units" ? saved : "all";
}

export const useKtvStore = defineStore("ktv", () => {
  const catalog = useCatalogStore();
  const moderation = useModerationStore();
  const ranking = useRankingStore();
  const ui = useUiStore();

  // 主列表筛选状态
  const mode = ref<KtvMainMode>("all");
  const uploader = ref<string>("ALL");
  const sort = ref<KtvSortKey>("date_desc");
  const search = ref<string>("");
  const covExpanded = ref<boolean>(false);

  // 全屏点歌台状态（复用既有 localStorage 键名，热门缺口视图保持内存态避免污染既有存储键）
  const pickerOpen = ref<boolean>(false);
  const pickerSection = ref<KtvPickerSection>(readInitialPickerSection());
  const pickerShowGaps = ref<boolean>(false);
  const pickerSearch = ref<string>("");
  const pickerBranch = ref<string>("ALL");
  const pickerStatus = ref<string>("ALL");
  const pickerOnlyWithKtv = ref<boolean>(readStorage(STORAGE_KEYS.KTV_PICKER_ONLY_KTV, "0") === "1");

  // 热门缺口筛选状态（位于点歌台内）
  const gapMinViews = ref<number>(10_000_000);
  const gapIncludeOther = ref<boolean>(false);

  // 版本选择弹窗状态
  const versionModalSeed = shallowRef<VersionModalSeed | null>(null);
  const versionModalLangFilter = ref<KtvModalLangFilter>("ALL");
  const versionModalPreviewBvid = ref<string>("");

  const coverageReverseMap = computed(() => buildKtvCoverageReverseMap(catalog.coverage));

  const performerCounts = computed(() => computeKtvPerformerCounts(moderation.visibleKtvVideos));

  const totalVisibleViews = computed(() =>
    moderation.visibleKtvVideos.reduce((acc, v) => acc + (Number(v.views) || 0), 0)
  );

  const filteredSortedVideos = computed<KtvVideo[]>(() => {
    const filtered = filterKtvVideos(
      moderation.visibleKtvVideos,
      { performer: ui.ktvPerformer, search: search.value },
      catalog.membersById
    );
    return sortKtvVideos(filtered, sort.value, {
      ownerUids: moderation.ownerUids,
      trustedUids: moderation.trustedUploaderUids,
      approvedBvids: moderation.approvedOverrideBvids,
    });
  });

  const uploaderGroups = computed<KtvUploaderGroup[]>(() =>
    groupKtvVideosByUploader(filteredSortedVideos.value, moderation.ownerUids, {
      trustedUids: moderation.trustedUploaderUids,
      approvedBvids: moderation.approvedOverrideBvids,
    })
  );

  const activeUploaderGroup = computed<KtvUploaderGroup | null>(() => {
    if (uploader.value === "ALL") return null;
    return uploaderGroups.value.find((g) => g.uid === String(uploader.value)) ?? null;
  });

  // 若筛选变化导致当前选中的 UP 已无匹配条目，自动回退为 ALL（对齐旧版 app.js L3334–3336）
  watch(uploaderGroups, (groups) => {
    if (uploader.value !== "ALL" && !groups.some((g) => g.uid === String(uploader.value))) {
      uploader.value = "ALL";
    }
  });

  const summaryText = computed<string>(() => {
    if (moderation.visibleKtvVideos.length === 0) {
      return "暂无可显示的字幕";
    }
    if (mode.value === "uploader") {
      if (uploaderGroups.value.length === 0) return "0 条字幕";
      if (activeUploaderGroup.value) {
        return `${activeUploaderGroup.value.name} 的 ${activeUploaderGroup.value.videos.length.toLocaleString()} 条字幕`;
      }
      return `${uploaderGroups.value.length} 位 UP 主共 ${filteredSortedVideos.value.length.toLocaleString()} 条字幕`;
    }
    return `${filteredSortedVideos.value.length.toLocaleString()} 条字幕`;
  });

  // 本地隐藏条计数（仅统计在原始 KTV 曲库中存在的 BV，对齐旧版 app.js L1018–1020）
  const rawKtvBvidSet = computed<Set<string>>(() => {
    const set = new Set<string>();
    for (const v of catalog.ktv.videos) {
      const id = String(v?.bvid || "").trim();
      if (id) set.add(id);
    }
    return set;
  });

  const userHiddenActiveCount = computed<number>(() => {
    const rawSet = rawKtvBvidSet.value;
    return moderation.userHiddenBvids.filter((id) => rawSet.size === 0 || rawSet.has(id)).length;
  });

  // 热门缺口曲目列表（点歌台内视图）
  const gapSongs = computed<KtvGapSongItem[]>(() =>
    filterKtvGapSongs(
      catalog.indexedSongs,
      {
        minViews: gapMinViews.value,
        includeOther: gapIncludeOther.value,
        performer: ui.ktvPerformer,
        search: pickerSearch.value,
      },
      {
        coverage: catalog.coverage,
        hiddenKtvSet: moderation.hiddenBvidSet,
        membersById: catalog.membersById,
        unitMembersMap: catalog.avatars.unitMembers,
      }
    )
  );

  // 版本弹窗响应当前可见视频集（在弹窗内隐藏/剔除后自动更新剩余项或关闭）
  const activeVersionModalBundle = computed<KtvVersionGroupBundle | null>(() => {
    const seed = versionModalSeed.value;
    if (!seed) return null;
    const visMap = moderation.visibleKtvMap;
    const items: KtvVideo[] = [];
    for (const bvid of seed.orderedBvids) {
      const found = visMap.get(bvid);
      if (found) items.push(found);
    }
    if (items.length === 0) return null;
    return {
      clicked: visMap.get(seed.clicked.bvid) ?? items[0] ?? seed.clicked,
      items,
      matchedSongs: seed.matchedSongs,
      headingTitle: seed.headingTitle,
      uploaders: [...catalog.ktv.uploaders],
    };
  });

  const isVersionModalOpen = computed(() => activeVersionModalBundle.value !== null);

  watch(activeVersionModalBundle, (bundle) => {
    if (versionModalSeed.value && !bundle) {
      closeVersionModal();
      return;
    }
    if (bundle && !bundle.items.some((v) => v.bvid === versionModalPreviewBvid.value)) {
      versionModalPreviewBvid.value = bundle.items[0]?.bvid ?? "";
    }
  });

  function setMode(next: KtvMainMode): void {
    if (mode.value === next) return;
    mode.value = next;
    if (next !== "uploader") {
      uploader.value = "ALL";
    }
  }

  function selectUploader(uid: string): void {
    mode.value = "uploader";
    uploader.value = uid || "ALL";
  }

  function openPicker(showGaps = false): void {
    ui.closePopover();
    closeVersionModal();
    pickerShowGaps.value = showGaps;
    pickerOpen.value = true;
  }

  function closePicker(): void {
    pickerOpen.value = false;
    if (typeof document !== "undefined") {
      document.body.classList.remove("ktv-picker-open");
    }
  }

  function setPickerSection(sec: KtvPickerSection): void {
    pickerShowGaps.value = false;
    pickerSection.value = sec;
    writeStorage(STORAGE_KEYS.KTV_PICKER_SECTION, sec);
  }

  function openPickerGaps(): void {
    pickerShowGaps.value = true;
  }

  function togglePickerOnlyWithKtv(): void {
    pickerOnlyWithKtv.value = !pickerOnlyWithKtv.value;
    writeStorage(STORAGE_KEYS.KTV_PICKER_ONLY_KTV, pickerOnlyWithKtv.value ? "1" : "0");
  }

  function selectPerformer(performer: string): void {
    ui.activeTab = "ktv";
    ui.ktvPerformer = performer || "ALL";
    closePicker();
    if (typeof window !== "undefined") {
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  }

  function clearPerformer(): void {
    ui.ktvPerformer = "ALL";
  }

  function openVersionModal(bvid: string): void {
    const bundle = collectKtvVersionGroup(bvid, {
      visibleVideos: moderation.visibleKtvVideos,
      uploaders: catalog.ktv.uploaders,
      coverage: catalog.coverage,
      reverseMap: coverageReverseMap.value,
      songsById: catalog.songsById,
      membersById: catalog.membersById,
    });
    if (!bundle || bundle.items.length === 0) return;

    ui.closePopover();
    versionModalLangFilter.value = "ALL";
    versionModalPreviewBvid.value = bvid;
    versionModalSeed.value = {
      clicked: bundle.clicked,
      orderedBvids: bundle.items.map((v) => v.bvid),
      matchedSongs: bundle.matchedSongs,
      headingTitle: bundle.headingTitle,
    };
  }

  function closeVersionModal(): void {
    versionModalSeed.value = null;
    versionModalLangFilter.value = "ALL";
    versionModalPreviewBvid.value = "";
    if (typeof document !== "undefined") {
      document.body.classList.remove("ktv-modal-open");
    }
  }

  function setVersionModalLangFilter(filter: KtvModalLangFilter): void {
    versionModalLangFilter.value = filter;
  }

  function setVersionModalPreviewBvid(bvid: string): void {
    versionModalPreviewBvid.value = bvid;
  }

  function hideForUser(bvid: string): void {
    const id = String(bvid || "").trim();
    if (!id) return;
    moderation.hideForUser(id);
    ui.showToast("已隐藏，可在顶部恢复");
  }

  function restoreAllUserHidden(): void {
    const count = moderation.restoreAllUserHidden();
    if (count > 0) {
      ui.showToast(`已恢复 ${count} 条字幕`);
    }
  }

  function stageAdminReject(bvid: string): void {
    const id = String(bvid || "").trim();
    if (!id) return;
    moderation.stageAdminReject(id);
    const verb = moderation.capabilities.realtime ? "已全站剔除" : "已暂存全站剔除";
    ui.showToast(`${verb} ${id}（共 ${moderation.adminStagedRejected.length} 条）`);
  }

  function stageAdminApprove(bvid: string): void {
    const id = String(bvid || "").trim();
    if (!id) return;
    moderation.stageAdminApprove(id);
    const verb = moderation.capabilities.realtime ? "已核验通过" : "已暂存核验通过";
    ui.showToast(`${verb} ${id}（共 ${moderation.adminStagedApproved.length} 条）`);
  }

  function undoLastAdminReject(): void {
    const removed = moderation.undoLastAdminReject();
    if (removed) {
      ui.showToast(`已撤销剔除 ${removed}`);
    }
  }

  function undoLastAdminAction(): void {
    const res = moderation.undoLastAdminAction();
    if (!res) return;
    if (res.kind === "approve") {
      ui.showToast(`已撤销通过 ${res.bvid}`);
    } else {
      ui.showToast(`已撤销剔除 ${res.bvid}`);
    }
  }

  function openRankingGaps(minViews: number): void {
    const fromPicker = pickerOpen.value && pickerShowGaps.value;
    closePicker();
    closeVersionModal();
    ui.closePopover();
    ui.activeTab = "all";
    ranking.resetFilters();
    ranking.ktvStatus = fromPicker && gapIncludeOther.value ? "noExact" : "missing";
    if (fromPicker) {
      ranking.gapPerformer = ui.ktvPerformer;
      ranking.search = pickerSearch.value;
    }
    ranking.minViews = Number.isFinite(minViews) && minViews > 0 ? minViews : 0;
    ranking.filterDrawerOpen = true;
    if (typeof window !== "undefined") {
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  }

  return {
    mode,
    uploader,
    sort,
    search,
    covExpanded,
    pickerOpen,
    pickerSection,
    pickerShowGaps,
    pickerSearch,
    pickerBranch,
    pickerStatus,
    pickerOnlyWithKtv,
    gapMinViews,
    gapIncludeOther,
    versionModalLangFilter,
    versionModalPreviewBvid,
    coverageReverseMap,
    performerCounts,
    totalVisibleViews,
    filteredSortedVideos,
    uploaderGroups,
    activeUploaderGroup,
    summaryText,
    userHiddenActiveCount,
    gapSongs,
    activeVersionModalBundle,
    isVersionModalOpen,
    setMode,
    selectUploader,
    openPicker,
    closePicker,
    setPickerSection,
    openPickerGaps,
    togglePickerOnlyWithKtv,
    selectPerformer,
    clearPerformer,
    openVersionModal,
    closeVersionModal,
    setVersionModalLangFilter,
    setVersionModalPreviewBvid,
    hideForUser,
    restoreAllUserHidden,
    stageAdminReject,
    stageAdminApprove,
    undoLastAdminReject,
    undoLastAdminAction,
    openRankingGaps,
  };
});
