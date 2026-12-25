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
  adminStagedApproved?: readonly string[];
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

export interface KtvReviewContext {
  ownerUids?: ReadonlySet<string>;
  trustedUids?: ReadonlySet<string>;
  approvedBvids?: ReadonlySet<string>;
}

/** 列表、来源分组、平手排序与单条详情共用同一套核验标记。 */
export function getKtvReviewFlags(video: KtvVideo | null | undefined, ctx: KtvReviewContext) {
  const uid = String(video?.uid ?? "").trim();
  const bvid = String(video?.bvid ?? "").trim();
  const isOwner = Boolean(ctx.ownerUids?.has(uid));
  const isTrustedUploader =
    isOwner ||
    video?.reviewTier === "core_whitelist" ||
    video?.reviewTier === "trusted_uploader" ||
    Boolean(ctx.trustedUids?.has(uid));
  const isOverrideApproved = Boolean(bvid && ctx.approvedBvids?.has(bvid));
  const isPendingReview = video?.reviewStatus === "pending" && !isOverrideApproved;
  return { isOwner, isTrustedUploader, isOverrideApproved, isPendingReview };
}

/**
 * 同一次数据或设置变动只建立一次查找集合，判定顺序同时决定展示和隐藏原因。
 * 优先级（与 scripts/ktv_audit.py 规则 1 对齐）：
 * 空标题 > overrides.rejected_bvids > 站长暂存剔除 > 用户本地隐藏 > overrides.approved_bvids（人工放行） > 原始 rejected > pendingPolicy。
 */
export function createKtvVisibility(ctx: KtvVisibilityContext) {
  const { ownerUids, pendingPolicy = DEFAULT_PENDING_POLICY } = ctx;
  const trustedUids = getTrustedUploaderUidSet(ctx.overrides);
  const approvedBvids = new Set([
    ...getOverridesApprovedBvids(ctx.overrides),
    ...normalizeBvidList(ctx.adminStagedApproved),
  ]);
  const review = { ownerUids, trustedUids, approvedBvids };
  const rejected = new Set(getOverridesRejectedBvids(ctx.overrides));
  const staged = new Set(normalizeBvidList(ctx.adminStagedRejected));
  const hidden = new Set(normalizeBvidList(ctx.userHiddenBvids));
  const hiddenBvidSet = new Set([...rejected, ...staged, ...hidden]);

  function resolve(video: KtvVideo | null | undefined): KtvVisibilityResult {
    const bvid = String(video?.bvid ?? "").trim();
    const flags = getKtvReviewFlags(video, review);
    let reason: KtvHiddenReason | null = null;
    if (!video || !String(video.title ?? "").trim()) reason = "empty-title";
    else if (rejected.has(bvid)) reason = "override-rejected";
    else if (staged.has(bvid)) reason = "admin-staged";
    else if (hidden.has(bvid)) reason = "user-hidden";
    else if (!flags.isOverrideApproved && video.reviewStatus === "rejected") reason = "raw-rejected";
    else if (flags.isPendingReview && pendingPolicy === "hide") reason = "pending-hidden";

    return {
      ...flags,
      visible: reason === null,
      reason,
      isPendingReview: flags.isPendingReview && (reason === null || reason === "pending-hidden"),
    };
  }

  function select(videos: readonly KtvVideo[]) {
    let pendingCount = 0;
    const visible = videos.filter((video) => {
      const result = resolve(video);
      if (result.visible && result.isPendingReview) pendingCount++;
      return result.visible;
    });
    return { visible, pendingCount };
  }

  return { resolve, select, trustedUids, approvedBvids, hiddenBvidSet };
}

export function getHiddenKtvBvidSet(ctx: KtvVisibilityContext): Set<string> {
  return createKtvVisibility(ctx).hiddenBvidSet;
}

export function resolveKtvVisibility(
  video: KtvVideo | null | undefined,
  ctx: KtvVisibilityContext
): KtvVisibilityResult {
  return createKtvVisibility(ctx).resolve(video);
}

export function filterVisibleKtvVideos(
  videos: readonly KtvVideo[],
  ctx: KtvVisibilityContext
): KtvVideo[] {
  return createKtvVisibility(ctx).select(videos).visible;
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
  adminStagedRejected: readonly string[],
  adminStagedApproved: readonly string[] = []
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
  const cleanedApproved = normalizeBvidList([
    ...(Array.isArray(base.approved_bvids) ? base.approved_bvids : []),
    ...(adminStagedApproved ?? []),
  ]).filter((id) => !rejectedSet.has(id));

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
