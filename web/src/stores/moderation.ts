import { computed, ref } from "vue";
import { defineStore } from "pinia";
import {
  detectInitialAdminMode,
  readBvidArrayStorage,
  STORAGE_KEYS,
  writeBvidArrayStorage,
} from "@/composables/useLocalStorageRef";
import { getSongKtvInfo, type SongKtvInfo } from "@/domain/ktv/coverage";
import {
  buildMergedKtvOverridesPayload,
  filterVisibleKtvVideos,
  getHiddenKtvBvidSet,
  getOwnerUidSet,
  type PendingPolicy,
} from "@/domain/ktv/visibility";
import type { KtvOverrides, KtvVideo } from "@/types";
import { useCatalogStore } from "./catalog";

/**
 * KTV 三层隐藏/剔除与审核策略 Store（唯一真相源）。
 * - P3–P5 默认 `pendingPolicy = "hide"` 以对齐 P0 基线；
 * - P6 切换 `pendingPolicy = "show"`（外部 UP pending 默认显示并标「待核验」）。
 */
export const useModerationStore = defineStore("moderation", () => {
  const catalog = useCatalogStore();

  const userHiddenBvids = ref<string[]>(readBvidArrayStorage(STORAGE_KEYS.KTV_USER_HIDDEN));
  const adminStagedRejected = ref<string[]>(readBvidArrayStorage(STORAGE_KEYS.KTV_ADMIN_STAGED));
  // 站长模式纯内存态：仅初始读取 ?admin=1，刷新不保留（对齐基线 §3.1）
  const adminMode = ref<boolean>(detectInitialAdminMode());
  const pendingPolicy = ref<PendingPolicy>("hide");

  const ownerUids = computed<Set<string>>(() => getOwnerUidSet(catalog.ktv.uploaders));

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

  function getSongKtv(songId: string): SongKtvInfo {
    return getSongKtvInfo(songId, catalog.coverage, hiddenBvidSet.value);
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

  function stageAdminReject(bvid: string): void {
    const id = String(bvid || "").trim();
    if (!id || adminStagedRejected.value.includes(id)) return;
    adminStagedRejected.value = [...adminStagedRejected.value, id];
    writeBvidArrayStorage(STORAGE_KEYS.KTV_ADMIN_STAGED, adminStagedRejected.value);
  }

  function undoLastAdminReject(): string | null {
    if (adminStagedRejected.value.length === 0) return null;
    const removed = adminStagedRejected.value[adminStagedRejected.value.length - 1] ?? null;
    adminStagedRejected.value = adminStagedRejected.value.slice(0, -1);
    writeBvidArrayStorage(STORAGE_KEYS.KTV_ADMIN_STAGED, adminStagedRejected.value);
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
    return buildMergedKtvOverridesPayload(catalog.overrides, adminStagedRejected.value);
  }

  return {
    userHiddenBvids,
    adminStagedRejected,
    adminMode,
    pendingPolicy,
    ownerUids,
    hiddenBvidSet,
    visibleKtvVideos,
    visibleKtvMap,
    getSongKtv,
    hideForUser,
    restoreAllUserHidden,
    stageAdminReject,
    undoLastAdminReject,
    toggleAdminMode,
    buildExportPayload,
  };
});
