import { computed, ref, shallowRef } from "vue";
import { defineStore } from "pinia";
import {
  detectInitialAdminMode,
  readBvidArrayStorage,
  STORAGE_KEYS,
  writeBvidArrayStorage,
} from "@/composables/useLocalStorageRef";
import {
  resolveModerationRepository,
  resolveSubtitleRequestRepository,
  type ModerationCapabilities,
  type ModerationRepository,
  type SubtitleRequestCapabilities,
  type SubtitleRequestRepository,
} from "@/data/repositories";
import { getSongKtvInfo, type SongKtvInfo } from "@/domain/ktv/coverage";
import {
  DEFAULT_PENDING_POLICY,
  filterVisibleKtvVideos,
  getHiddenKtvBvidSet,
  getOverridesApprovedBvids,
  getOwnerUidSet,
  getTrustedUploaderUidSet,
  resolveKtvVisibility,
  type KtvVisibilityResult,
  type PendingPolicy,
} from "@/domain/ktv/visibility";
import type { KtvOverrides, KtvVideo } from "@/types";
import { useCatalogStore } from "./catalog";

/**
 * KTV 三层隐藏/剔除与审核策略 Store（唯一真相源）。
 * - 第 1 层（只读抓取）：`catalog.ktv.videos`
 * - 第 2 层（人工覆写与站长暂存）：经 `ModerationRepository` 读写
 * - 第 3 层（用户本地隐藏）：经 `useLocalStorageRef` 读写
 * - P6 起默认启用方案 A（`pendingPolicy = "show"`）：外部 UP 主 pending 默认显示并标「待核验」，
 *   信任 UID 仅作 UI 标识与平手加权，绝不作为排他拦截条件。
 */
export const useModerationStore = defineStore("moderation", () => {
  const catalog = useCatalogStore();

  const initialModerationRepo = resolveModerationRepository();
  const initialSubtitleRepo = resolveSubtitleRequestRepository();

  const moderationRepo = shallowRef<ModerationRepository>(initialModerationRepo.repository);
  const subtitleRequestRepo = shallowRef<SubtitleRequestRepository>(initialSubtitleRepo.repository);
  const repositoryWarnings = shallowRef<string[]>(
    [initialModerationRepo.warning, initialSubtitleRepo.warning].filter((w): w is string => Boolean(w))
  );

  const userHiddenBvids = ref<string[]>(readBvidArrayStorage(STORAGE_KEYS.KTV_USER_HIDDEN));
  const adminStagedRejected = ref<string[]>(moderationRepo.value.readPendingRejectsSync());
  // 站长模式纯内存态：仅初始读取 ?admin=1，刷新不保留（对齐基线 §3.1）
  const adminMode = ref<boolean>(detectInitialAdminMode());
  const pendingPolicy = ref<PendingPolicy>(DEFAULT_PENDING_POLICY);

  const capabilities = computed<ModerationCapabilities>(() => moderationRepo.value.capabilities);
  const subtitleRequestCapabilities = computed<SubtitleRequestCapabilities>(
    () => subtitleRequestRepo.value.capabilities
  );
  const editOverridesUrl = computed<string | null>(() => moderationRepo.value.getEditOverridesUrl());

  const ownerUids = computed<Set<string>>(() => getOwnerUidSet(catalog.ktv.uploaders));
  const trustedUploaderUids = computed<Set<string>>(() =>
    getTrustedUploaderUidSet(catalog.overrides)
  );
  const approvedOverrideBvids = computed<Set<string>>(
    () => new Set(getOverridesApprovedBvids(catalog.overrides))
  );

  const hiddenBvidSet = computed<Set<string>>(() =>
    getHiddenKtvBvidSet({
      overrides: catalog.overrides,
      adminStagedRejected: adminStagedRejected.value,
      userHiddenBvids: userHiddenBvids.value,
    })
  );

  const visibleKtvVideos = computed<KtvVideo[]>(() =>
    filterVisibleKtvVideos(catalog.ktv.videos, {
      overrides: catalog.overrides,
      adminStagedRejected: adminStagedRejected.value,
      userHiddenBvids: userHiddenBvids.value,
      ownerUids: ownerUids.value,
      pendingPolicy: pendingPolicy.value,
    })
  );

  const visibleKtvMap = computed<Map<string, KtvVideo>>(() => {
    const map = new Map<string, KtvVideo>();
    for (const v of visibleKtvVideos.value) {
      if (v.bvid) map.set(v.bvid, v);
    }
    return map;
  });

  function getVideoVisibility(video: KtvVideo | null | undefined): KtvVisibilityResult {
    return resolveKtvVisibility(video, {
      overrides: catalog.overrides,
      adminStagedRejected: adminStagedRejected.value,
      userHiddenBvids: userHiddenBvids.value,
      ownerUids: ownerUids.value,
      pendingPolicy: pendingPolicy.value,
    });
  }

  const pendingKtvCount = computed<number>(() => {
    let count = 0;
    const approved = approvedOverrideBvids.value;
    for (const v of visibleKtvVideos.value) {
      if (v.reviewStatus === "pending" && !approved.has(String(v.bvid || "").trim())) {
        count++;
      }
    }
    return count;
  });

  function getSongKtv(songId: string): SongKtvInfo {
    return getSongKtvInfo(songId, catalog.coverage, hiddenBvidSet.value);
  }

  function buildReportUrl(
    video: Partial<Pick<KtvVideo, "bvid" | "title" | "uploader" | "url">> | null | undefined
  ): string {
    return subtitleRequestRepo.value.buildExternalUrl({
      kind: "ktv-report",
      video,
    });
  }

  function buildSubtitleRequestUrl(songId: string, songTitle: string, note?: string): string {
    return subtitleRequestRepo.value.buildExternalUrl({
      kind: "subtitle-request",
      songId,
      songTitle,
      note,
    });
  }

  function hideForUser(bvid: string): void {
    const id = String(bvid || "").trim();
    if (!id || userHiddenBvids.value.includes(id)) return;
    userHiddenBvids.value = [...userHiddenBvids.value, id];
    writeBvidArrayStorage(STORAGE_KEYS.KTV_USER_HIDDEN, userHiddenBvids.value);
  }

  function restoreAllUserHidden(): number {
    const count = userHiddenBvids.value.length;
    if (count === 0) return 0;
    userHiddenBvids.value = [];
    writeBvidArrayStorage(STORAGE_KEYS.KTV_USER_HIDDEN, []);
    return count;
  }

  function stageAdminReject(bvid: string, note?: string): void {
    const id = String(bvid || "").trim();
    if (!id || adminStagedRejected.value.includes(id)) return;
    adminStagedRejected.value = [...adminStagedRejected.value, id];
    void moderationRepo.value.reject(id, note).then((next) => {
      adminStagedRejected.value = next;
    });
  }

  function undoLastAdminReject(bvid?: string): string | null {
    if (adminStagedRejected.value.length === 0) return null;
    const target = typeof bvid === "string" ? bvid.trim() : "";
    let removed: string | null = null;
    if (target) {
      const idx = adminStagedRejected.value.lastIndexOf(target);
      if (idx < 0) return null;
      removed = adminStagedRejected.value[idx] ?? null;
      adminStagedRejected.value = [
        ...adminStagedRejected.value.slice(0, idx),
        ...adminStagedRejected.value.slice(idx + 1),
      ];
    } else {
      removed = adminStagedRejected.value[adminStagedRejected.value.length - 1] ?? null;
      adminStagedRejected.value = adminStagedRejected.value.slice(0, -1);
    }
    void moderationRepo.value.undoReject(target || undefined).then((res) => {
      adminStagedRejected.value = res.remaining;
    });
    return removed;
  }

  function toggleAdminMode(forceVal?: boolean): boolean {
    const next = typeof forceVal === "boolean" ? forceVal : !adminMode.value;
    adminMode.value = next;
    if (typeof document !== "undefined") {
      document.body.classList.toggle("ktv-admin-mode", next);
    }
    return next;
  }

  function buildExportPayload(): KtvOverrides {
    // 显式读取响应式 adminStagedRejected.value，保证 KtvAdminDock 的 mergedCount 计算属性实时响应
    return moderationRepo.value.buildExportPayloadSync(
      catalog.overrides,
      adminStagedRejected.value
    );
  }

  function setRepositories(next: {
    moderation?: ModerationRepository;
    subtitleRequest?: SubtitleRequestRepository;
  }): void {
    if (next.moderation) {
      moderationRepo.value = next.moderation;
      adminStagedRejected.value = next.moderation.readPendingRejectsSync();
    }
    if (next.subtitleRequest) {
      subtitleRequestRepo.value = next.subtitleRequest;
    }
  }

  return {
    moderationRepo,
    subtitleRequestRepo,
    repositoryWarnings,
    capabilities,
    subtitleRequestCapabilities,
    editOverridesUrl,
    userHiddenBvids,
    adminStagedRejected,
    adminMode,
    pendingPolicy,
    ownerUids,
    trustedUploaderUids,
    approvedOverrideBvids,
    hiddenBvidSet,
    visibleKtvVideos,
    visibleKtvMap,
    pendingKtvCount,
    getVideoVisibility,
    getSongKtv,
    buildReportUrl,
    buildSubtitleRequestUrl,
    hideForUser,
    restoreAllUserHidden,
    stageAdminReject,
    undoLastAdminReject,
    toggleAdminMode,
    buildExportPayload,
    setRepositories,
  };
});
