import { describe, expect, it } from "vitest";
import {
  buildMergedKtvOverridesPayload,
  DEFAULT_PENDING_POLICY,
  filterVisibleKtvVideos,
  getHiddenKtvBvidSet,
  normalizeBvidList,
  resolveKtvVisibility,
  serializeKtvOverridesJson,
} from "./visibility";
import type { KtvOverrides, KtvVideo } from "@/types";

const BASE_OVERRIDES: KtvOverrides = {
  approved_bvids: ["BV_APP_1"],
  rejected_bvids: ["BV_OV_REJ_1", "BV_OV_REJ_2"],
  trusted_uploaders: [{ uid: "510429025", name: "HanayumeCh", note: "信任" }],
  notes: { BV_OV_REJ_1: "非KTV" },
};

describe("domain/ktv/visibility", () => {
  it("normalizeBvidList 清洗空格、滤空串并去重保序", () => {
    expect(normalizeBvidList([" BV1 ", "", "BV2", "BV1", "  ", "BV3", "BV2"])).toEqual([
      "BV1",
      "BV2",
      "BV3",
    ]);
  });

  it("getHiddenKtvBvidSet 合并三层隐藏/剔除集", () => {
    const hidden = getHiddenKtvBvidSet({
      overrides: BASE_OVERRIDES,
      adminStagedRejected: ["BV_STAGED_1", "BV_OV_REJ_1"],
      userHiddenBvids: ["BV_USER_1", "BV_STAGED_1"],
    });
    expect([...hidden]).toEqual(["BV_OV_REJ_1", "BV_OV_REJ_2", "BV_STAGED_1", "BV_USER_1"]);
  });

  it("resolveKtvVisibility 准确返回每种隐藏 reason 与信任/站长/待核验标识", () => {
    const ownerUids = new Set(["399214913"]);
    const baseCtx = {
      overrides: BASE_OVERRIDES,
      adminStagedRejected: ["BV_STAGED"],
      userHiddenBvids: ["BV_USER"],
      ownerUids,
      pendingPolicy: "hide" as const,
    };

    const mk = (partial: Partial<KtvVideo>): KtvVideo => ({
      bvid: "BV_OK",
      uid: "999",
      title: "【KTV】测试歌曲",
      reviewStatus: "published",
      ...partial,
    });

    // 1. 空标题
    expect(resolveKtvVisibility(mk({ title: "   " }), baseCtx)).toMatchObject({
      visible: false,
      reason: "empty-title",
    });

    // 2. 原始管线 rejected
    expect(resolveKtvVisibility(mk({ reviewStatus: "rejected" }), baseCtx)).toMatchObject({
      visible: false,
      reason: "raw-rejected",
    });

    // 3. overrides rejected
    expect(resolveKtvVisibility(mk({ bvid: "BV_OV_REJ_1" }), baseCtx)).toMatchObject({
      visible: false,
      reason: "override-rejected",
    });

    // 4. 站长暂存剔除
    expect(resolveKtvVisibility(mk({ bvid: "BV_STAGED" }), baseCtx)).toMatchObject({
      visible: false,
      reason: "admin-staged",
    });

    // 5. 普通用户本地隐藏
    expect(resolveKtvVisibility(mk({ bvid: "BV_USER" }), baseCtx)).toMatchObject({
      visible: false,
      reason: "user-hidden",
    });

    // 6. pending 默认采用方案 A（show）：默认显示并标待核验；显式 hide 时隐藏
    expect(DEFAULT_PENDING_POLICY).toBe("show");
    const extPending = mk({ bvid: "BV_EXT_PENDING", uid: "123456", reviewStatus: "pending" });
    expect(resolveKtvVisibility(extPending, baseCtx)).toMatchObject({
      visible: false,
      reason: "pending-hidden",
      isPendingReview: true,
      isOverrideApproved: false,
      isTrustedUploader: false,
      isOwner: false,
    });
    expect(
      resolveKtvVisibility(extPending, {
        overrides: BASE_OVERRIDES,
        adminStagedRejected: ["BV_STAGED"],
        userHiddenBvids: ["BV_USER"],
        ownerUids,
      })
    ).toMatchObject({
      visible: true,
      reason: null,
      isPendingReview: true,
      isOverrideApproved: false,
      isTrustedUploader: false,
      isOwner: false,
    });

    // 7. pending 视频在 show 策略下依然可被 overrides.rejected / 站长暂存 / 用户本地隐藏
    expect(
      resolveKtvVisibility(mk({ bvid: "BV_USER", reviewStatus: "pending" }), {
        ...baseCtx,
        pendingPolicy: "show",
      })
    ).toMatchObject({ visible: false, reason: "user-hidden" });
    expect(
      resolveKtvVisibility(mk({ bvid: "BV_STAGED", reviewStatus: "pending" }), {
        ...baseCtx,
        pendingPolicy: "show",
      })
    ).toMatchObject({ visible: false, reason: "admin-staged" });
    expect(
      resolveKtvVisibility(mk({ bvid: "BV_OV_REJ_1", reviewStatus: "pending" }), {
        ...baseCtx,
        pendingPolicy: "show",
      })
    ).toMatchObject({ visible: false, reason: "override-rejected" });

    // 8. overrides.approved_bvids 优先于 pending 与管线误判的 raw-rejected（消除待核验且不被误剔除）
    const approvedPending = mk({ bvid: "BV_APP_1", uid: "123456", reviewStatus: "pending" });
    expect(resolveKtvVisibility(approvedPending, baseCtx)).toMatchObject({
      visible: true,
      reason: null,
      isPendingReview: false,
      isOverrideApproved: true,
    });
    const approvedRawRejected = mk({ bvid: "BV_APP_1", uid: "123456", reviewStatus: "rejected" });
    expect(resolveKtvVisibility(approvedRawRejected, baseCtx)).toMatchObject({
      visible: true,
      reason: null,
      isPendingReview: false,
      isOverrideApproved: true,
    });
    // 若同一 BV 同时被站长暂存或覆写剔除，剔除优先级高于 approved_bvids
    expect(
      resolveKtvVisibility(approvedPending, {
        ...baseCtx,
        adminStagedRejected: ["BV_APP_1"],
      })
    ).toMatchObject({ visible: false, reason: "admin-staged" });

    // 9. 站长与信任 UID 仅作标识
    expect(
      resolveKtvVisibility(mk({ uid: "399214913", reviewTier: "core_whitelist" }), baseCtx)
    ).toMatchObject({ visible: true, isOwner: true, isTrustedUploader: true });
    expect(resolveKtvVisibility(mk({ uid: "510429025" }), baseCtx)).toMatchObject({
      visible: true,
      isOwner: false,
      isTrustedUploader: true,
    });
  });

  it("filterVisibleKtvVideos 与 resolveKtvVisibility 结果完全一致", () => {
    const videos: KtvVideo[] = [
      { bvid: "BV_PUB", uid: "399214913", title: "A", reviewStatus: "published" },
      { bvid: "BV_PEND", uid: "888", title: "B", reviewStatus: "pending" },
      { bvid: "BV_APP_1", uid: "888", title: "B2", reviewStatus: "pending" },
      { bvid: "BV_APP_REJ", uid: "888", title: "B3", reviewStatus: "rejected" },
      { bvid: "BV_REJ", uid: "888", title: "C", reviewStatus: "rejected" },
      { bvid: "BV_USER", uid: "399214913", title: "D", reviewStatus: "published" },
    ];
    const overridesWithBoth: KtvOverrides = {
      ...BASE_OVERRIDES,
      approved_bvids: ["BV_APP_1", "BV_APP_REJ"],
    };
    const ctxHide = {
      overrides: overridesWithBoth,
      adminStagedRejected: [],
      userHiddenBvids: ["BV_USER"],
      pendingPolicy: "hide" as const,
    };
    expect(filterVisibleKtvVideos(videos, ctxHide).map((v) => v.bvid)).toEqual([
      "BV_PUB",
      "BV_APP_1",
      "BV_APP_REJ",
    ]);

    const ctxDefault = {
      overrides: overridesWithBoth,
      adminStagedRejected: [],
      userHiddenBvids: ["BV_USER"],
    };
    expect(filterVisibleKtvVideos(videos, ctxDefault).map((v) => v.bvid)).toEqual([
      "BV_PUB",
      "BV_PEND",
      "BV_APP_1",
      "BV_APP_REJ",
    ]);
  });

  it.each(["show", "hide"] as const)("keeps the same decision per video and in bulk under %s", (pendingPolicy) => {
    const ctx = {
      overrides: BASE_OVERRIDES,
      adminStagedRejected: ["BV_OV_REJ_1", "BV_APP_1"],
      userHiddenBvids: ["BV_APP_1", "BV_OTHER"],
      pendingPolicy,
    };
    const videos = ["BV_OV_REJ_1", " BV_APP_1 ", "BV_OTHER", "BV_NEW"].map((bvid): KtvVideo => ({
      bvid, uid: "510429025", title: "KTV", reviewStatus: "pending",
    }));
    const expected = pendingPolicy === "show" ? ["BV_NEW"] : [];
    const single = videos.map((video) => resolveKtvVisibility(video, ctx));
    expect(single.map((it) => it.reason)).toEqual([
      "override-rejected", "admin-staged", "user-hidden", pendingPolicy === "show" ? null : "pending-hidden",
    ]);
    expect(single.map((it) => it.isPendingReview)).toEqual([false, false, false, true]);
    expect(filterVisibleKtvVideos(videos, ctx).map((video) => video.bvid)).toEqual(expected);
  });

  it("buildMergedKtvOverridesPayload 遵循去重保序且不硬编码 trusted_uploaders 兜底", () => {
    const merged = buildMergedKtvOverridesPayload(BASE_OVERRIDES, [
      " BV_STAGED_A ",
      "BV_OV_REJ_2",
      "BV_STAGED_B",
      "BV_STAGED_A",
      "",
    ]);
    expect(merged.rejected_bvids).toEqual([
      "BV_OV_REJ_1",
      "BV_OV_REJ_2",
      "BV_STAGED_A",
      "BV_STAGED_B",
    ]);
    expect(merged.approved_bvids).toEqual(["BV_APP_1"]);
    expect(merged.trusted_uploaders).toEqual(BASE_OVERRIDES.trusted_uploaders);
    expect(merged.notes).toEqual({ BV_OV_REJ_1: "非KTV" });
    // 不修改原始对象
    expect(BASE_OVERRIDES.rejected_bvids).toEqual(["BV_OV_REJ_1", "BV_OV_REJ_2"]);

    // 若站长暂存剔除了原本在 approved_bvids 中的 BV，导出时自动互斥移出并保持去重保序
    const mutexMerged = buildMergedKtvOverridesPayload(
      {
        ...BASE_OVERRIDES,
        approved_bvids: [" BV_APP_1 ", "BV_APP_2", "BV_APP_1"],
      },
      ["BV_APP_1", "BV_STAGED_C"]
    );
    expect(mutexMerged.approved_bvids).toEqual(["BV_APP_2"]);
    expect(mutexMerged.rejected_bvids).toEqual([
      "BV_OV_REJ_1",
      "BV_OV_REJ_2",
      "BV_APP_1",
      "BV_STAGED_C",
    ]);

    // 远端覆写未加载时：不硬编码任何 trusted_uploaders
    const fallbackMerged = buildMergedKtvOverridesPayload(null, ["BV_X"]);
    expect(fallbackMerged).toEqual({
      approved_bvids: [],
      rejected_bvids: ["BV_X"],
      trusted_uploaders: [],
      notes: {},
    });

    // 站长暂存通过与暂存剔除合并导出：保持去重保序且互斥（剔除优先）
    const bothMerged = buildMergedKtvOverridesPayload(
      BASE_OVERRIDES,
      ["BV_STAGED_REJ", "BV_CONFLICT"],
      ["BV_STAGED_APP", "BV_CONFLICT", "BV_APP_1"]
    );
    expect(bothMerged.approved_bvids).toEqual(["BV_APP_1", "BV_STAGED_APP"]);
    expect(bothMerged.rejected_bvids).toEqual([
      "BV_OV_REJ_1",
      "BV_OV_REJ_2",
      "BV_STAGED_REJ",
      "BV_CONFLICT",
    ]);

    // adminStagedApproved 在前端即时消除待核验标记
    const stagedApprovedVis = resolveKtvVisibility(
      { bvid: "BV_NEW_PEND", uid: "123", title: "【KTV】测试", reviewStatus: "pending" },
      {
        overrides: BASE_OVERRIDES,
        adminStagedRejected: [],
        adminStagedApproved: ["BV_NEW_PEND"],
        userHiddenBvids: [],
      }
    );
    expect(stagedApprovedVis).toMatchObject({
      visible: true,
      isPendingReview: false,
      isOverrideApproved: true,
    });

    const jsonText = serializeKtvOverridesJson(fallbackMerged);
    expect(jsonText.endsWith("\n")).toBe(true);
    expect(JSON.parse(jsonText)).toEqual(fallbackMerged);
  });
});
