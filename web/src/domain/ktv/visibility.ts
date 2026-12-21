import type { KtvOverrides, KtvUploader, KtvVideo } from "@/types";

/**
 * 外部 UP 主 `pending` 视频展示策略：
 * - `"hide"`：旧版兼容口径（P0–P5 对账基线使用）；
 * - `"show"`：冻结方案 A（P6 起默认启用：全部显示并标「待核验」，信任 UID 仅作标识与加权，不做排他拦截）。
 */
export type PendingPolicy = "hide" | "show";

/** P6 冻结方案 A 默认策略：外部 UP 主 pending 默认显示并标「待核验」 */
export const DEFAULT_PENDING_POLICY: PendingPolicy = "show";

export type KtvHiddenReason =
  | "empty-title"
  | "raw-rejected"
  | "override-rejected"
  | "admin-staged"
  | "user-hidden"
  | "pending-hidden";

export interface KtvVisibilityContext {
  overrides: KtvOverrides | null;
  adminStagedRejected: readonly string[];
  userHiddenBvids: readonly string[];
  /** 默认 `DEFAULT_PENDING_POLICY`（`"show"`，方案 A）；传 `"hide"` 可用于旧版基线对账 */
  pendingPolicy?: PendingPolicy;
  ownerUids?: ReadonlySet<string>;
}

export interface KtvVisibilityResult {
  visible: boolean;
  reason: KtvHiddenReason | null;
  /** 外部 UP 主待核验标记（reviewStatus === "pending" 且未被 overrides.approved_bvids 人工放行） */
  isPendingReview: boolean;
  /** 是否命中 data/ktv_overrides.json 的 approved_bvids 人工放行 */
  isOverrideApproved: boolean;
  /** 信任 UID / 核心白名单标识（仅作 UI 标识与排序加权，绝不作为排他可见性门槛） */
  isTrustedUploader: boolean;
  /** 站长账号标识 */
  isOwner: boolean;
}

/**
 * 清洗并去重保序 BV 号列表（对齐基线 §3.3：String(id).trim()、去空串、保留首次出现顺序）。
 */
export function normalizeBvidList(list: readonly unknown[] | null | undefined): string[] {
  if (!Array.isArray(list)) return [];
  const seen = new Set<string>();
  const out: string[] = [];
  for (const item of list) {
    const id = String(item ?? "").trim();
    if (id && !seen.has(id)) {
      seen.add(id);
      out.push(id);
    }
  }
  return out;
}

export function getOverridesRejectedBvids(overrides: KtvOverrides | null | undefined): string[] {
  if (!overrides || !Array.isArray(overrides.rejected_bvids)) return [];
  return normalizeBvidList(overrides.rejected_bvids);
}

export function getOverridesApprovedBvids(overrides: KtvOverrides | null | undefined): string[] {
  if (!overrides || !Array.isArray(overrides.approved_bvids)) return [];
  return normalizeBvidList(overrides.approved_bvids);
}

export function getTrustedUploaderUidSet(overrides: KtvOverrides | null | undefined): Set<string> {
  const set = new Set<string>();
  if (!overrides || !Array.isArray(overrides.trusted_uploaders)) return set;
  for (const entry of overrides.trusted_uploaders) {
    if (typeof entry === "string") {
      const uid = entry.trim();
      if (uid) set.add(uid);
    } else if (entry && typeof entry === "object") {
      const uid = String(entry.uid ?? "").trim();
      if (uid) set.add(uid);
    }
  }
  return set;
}

export function getOwnerUidSet(uploaders: readonly KtvUploader[] | null | undefined): Set<string> {
  const set = new Set<string>();
  for (const u of uploaders ?? []) {
    if (u && u.isOwner && u.uid != null) {
      set.add(String(u.uid));
    }
  }
  return set;
}

/**
 * 三层隐藏/剔除合并集（唯一真相源）：
 * `data/ktv_overrides.json` 的 `rejected_bvids` ∪ `ktv_admin_staged_rejected_bvids` ∪ `ktv_user_hidden_bvids`。
 * 同时作用于 KTV 列表、Tab 计数、`getSongKtvInfo()`（总榜/成员徽章与筛选）及版本弹窗剩余项。
 */
export function getHiddenKtvBvidSet(ctx: Pick<KtvVisibilityContext, "overrides" | "adminStagedRejected" | "userHiddenBvids">): Set<string> {
  const set = new Set<string>();
  for (const id of getOverridesRejectedBvids(ctx.overrides)) set.add(id);
  for (const id of normalizeBvidList(ctx.adminStagedRejected)) set.add(id);
  for (const id of normalizeBvidList(ctx.userHiddenBvids)) set.add(id);
  return set;
}

/**
 * 单条 KTV 视频可见性判定（三层边界统一收口，返回可追溯 reason）。
 * 优先级（与 scripts/ktv_audit.py 规则 1 对齐）：
 * 空标题 > overrides.rejected_bvids > 站长暂存剔除 > 用户本地隐藏 > overrides.approved_bvids（人工放行） > 原始 rejected > pendingPolicy。
 */
export function resolveKtvVisibility(
  video: KtvVideo | null | undefined,
  ctx: KtvVisibilityContext
): KtvVisibilityResult {
  const uid = String(video?.uid ?? "").trim();
  const bvid = String(video?.bvid ?? "").trim();
  const isOwner = Boolean(ctx.ownerUids?.has(uid));
  const trustedSet = getTrustedUploaderUidSet(ctx.overrides);
  const isTrustedUploader =
    isOwner ||
    video?.reviewTier === "core_whitelist" ||
    video?.reviewTier === "trusted_uploader" ||
    trustedSet.has(uid);

  const overrideApproved = new Set(getOverridesApprovedBvids(ctx.overrides));
  const isOverrideApproved = Boolean(bvid && overrideApproved.has(bvid));
  const isPending = video?.reviewStatus === "pending" && !isOverrideApproved;

  if (!video || !String(video.title ?? "").trim()) {
    return {
      visible: false,
      reason: "empty-title",
      isPendingReview: false,
      isOverrideApproved,
      isTrustedUploader,
      isOwner,
    };
  }

  const overrideRejected = new Set(getOverridesRejectedBvids(ctx.overrides));
  if (bvid && overrideRejected.has(bvid)) {
    return {
      visible: false,
      reason: "override-rejected",
      isPendingReview: false,
      isOverrideApproved,
      isTrustedUploader,
      isOwner,
    };
  }

  const stagedRejected = new Set(normalizeBvidList(ctx.adminStagedRejected));
  if (bvid && stagedRejected.has(bvid)) {
    return {
      visible: false,
      reason: "admin-staged",
      isPendingReview: false,
      isOverrideApproved,
      isTrustedUploader,
      isOwner,
    };
  }

  const userHidden = new Set(normalizeBvidList(ctx.userHiddenBvids));
  if (bvid && userHidden.has(bvid)) {
    return {
      visible: false,
      reason: "user-hidden",
      isPendingReview: false,
      isOverrideApproved,
      isTrustedUploader,
      isOwner,
    };
  }

  // 人工覆写 approved_bvids 优先于管线自动分类（消除待核验且不被自动 raw-rejected 误杀）
  if (isOverrideApproved) {
    return {
      visible: true,
      reason: null,
      isPendingReview: false,
      isOverrideApproved: true,
      isTrustedUploader,
      isOwner,
    };
  }

  if (video.reviewStatus === "rejected") {
    return {
      visible: false,
      reason: "raw-rejected",
      isPendingReview: false,
      isOverrideApproved: false,
      isTrustedUploader,
      isOwner,
    };
  }

  const pendingPolicy = ctx.pendingPolicy ?? DEFAULT_PENDING_POLICY;
  if (isPending && pendingPolicy === "hide") {
    return {
      visible: false,
      reason: "pending-hidden",
      isPendingReview: true,
      isOverrideApproved: false,
      isTrustedUploader,
      isOwner,
    };
  }

  return {
    visible: true,
    reason: null,
    isPendingReview: isPending,
    isOverrideApproved: false,
    isTrustedUploader,
    isOwner,
  };
}

/**
 * 批量过滤当前可见的 KTV 视频列表（与 `resolveKtvVisibility` 严格同构）。
 */
export function filterVisibleKtvVideos(
  videos: readonly KtvVideo[],
  ctx: KtvVisibilityContext
): KtvVideo[] {
  const overrideRejected = new Set(getOverridesRejectedBvids(ctx.overrides));
  const overrideApproved = new Set(getOverridesApprovedBvids(ctx.overrides));
  const stagedRejected = new Set(normalizeBvidList(ctx.adminStagedRejected));
  const userHidden = new Set(normalizeBvidList(ctx.userHiddenBvids));
  const pendingPolicy = ctx.pendingPolicy ?? DEFAULT_PENDING_POLICY;

  return videos.filter((v) => {
    if (!v || !String(v.title ?? "").trim()) return false;
    const bvid = String(v.bvid ?? "").trim();
    if (bvid && (overrideRejected.has(bvid) || stagedRejected.has(bvid) || userHidden.has(bvid))) {
      return false;
    }
    const isApproved = Boolean(bvid && overrideApproved.has(bvid));
    if (isApproved) return true;
    if (v.reviewStatus === "rejected") return false;
    if (v.reviewStatus === "pending" && pendingPolicy === "hide") return false;
    return true;
  });
}

/**
 * 构建站长导出 `ktv_overrides.json` 载荷（严格遵循基线 §3.3 并与 `tools/ktv_review.html` 互斥去重一致）：
 * - 先遍历已有 `baseOverrides.rejected_bvids`，再追加 `adminStagedRejected`；
 * - 每条做 `String(id).trim()`、过滤空串并用 `Set` 去重，保留首次出现顺序；
 * - `approved_bvids` 同样去重保序，并自动互斥移出已进入 `rejected_bvids` 的 BV 号，防止导出冲突；
 * - 其余字段保底为数组/对象，**不再硬编码 `trusted_uploaders` 兜底**（若远端覆写层未加载，由 UI 告警提示）。
 */
export function buildMergedKtvOverridesPayload(
  baseOverrides: KtvOverrides | null | undefined,
  adminStagedRejected: readonly string[]
): KtvOverrides {
  const base: KtvOverrides =
    baseOverrides && typeof baseOverrides === "object"
      ? (JSON.parse(JSON.stringify(baseOverrides)) as KtvOverrides)
      : {
          approved_bvids: [],
          rejected_bvids: [],
          trusted_uploaders: [],
          notes: {},
        };

  const mergedRejected = normalizeBvidList([
    ...(Array.isArray(base.rejected_bvids) ? base.rejected_bvids : []),
    ...(adminStagedRejected ?? []),
  ]);
  const rejectedSet = new Set(mergedRejected);
  const cleanedApproved = normalizeBvidList(
    Array.isArray(base.approved_bvids) ? base.approved_bvids : []
  ).filter((id) => !rejectedSet.has(id));

  return {
    ...base,
    approved_bvids: cleanedApproved,
    rejected_bvids: mergedRejected,
    trusted_uploaders: Array.isArray(base.trusted_uploaders) ? base.trusted_uploaders : [],
    notes: base.notes && typeof base.notes === "object" && !Array.isArray(base.notes) ? base.notes : {},
  };
}

export function serializeKtvOverridesJson(payload: KtvOverrides): string {
  return `${JSON.stringify(payload, null, 2)}\n`;
}
