import { describe, expect, it } from "vitest";
import { computeKtvAuditCounts } from "./catalog";
import type { KtvVideo } from "@/types";

describe("computeKtvAuditCounts", () => {
  it("与旧版基线口径一致：未标注 reviewStatus 默认计入 published，空标题剔除到 invalidTitle", () => {
    const sample: KtvVideo[] = [
      { bvid: "BV1", uid: "1", title: "正常已发布", reviewStatus: "published" },
      { bvid: "BV2", uid: "2", title: "历史未标状态条目" }, // 未标注 reviewStatus -> published
      { bvid: "BV3", uid: "3", title: "外部待审", reviewStatus: "pending" },
      { bvid: "BV4", uid: "4", title: "已拒绝", reviewStatus: "rejected" },
      { bvid: "BV5", uid: "5", title: "   ", reviewStatus: "published" }, // 空标题不计入 published
    ];

    expect(computeKtvAuditCounts(sample)).toEqual({
      total: 5,
      published: 2,
      pending: 1,
      rejected: 1,
      invalidTitle: 1,
    });
  });
});
