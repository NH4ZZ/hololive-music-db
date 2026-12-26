import { describe, expect, it } from "vitest";
import { parseHashRoute, serializeHashRoute } from "./useHashRoute";
import { detectInitialAdminMode } from "./useLocalStorageRef";

const MEMBERS = new Set(["Sakura Miko", "Hoshimachi Suisei", "Usada Pekora"]);

describe("useHashRoute（严格对齐基线 §3.1）", () => {
  it("空 hash 或非法 tab 回退到 all", () => {
    expect(parseHashRoute("", MEMBERS).tab).toBe("all");
    expect(parseHashRoute("#tab=doesnotexist", MEMBERS).tab).toBe("all");
  });

  it("旧式 #member=Usada+Pekora（无 tab）自动进入 members 且选中成员", () => {
    const r = parseHashRoute("#member=Usada+Pekora", MEMBERS);
    expect(r.tab).toBe("members");
    expect(r.selectedMemberId).toBe("Usada Pekora");
    expect(r.memberViewMode).toBe("solo");
  });

  it("未知 member id 不覆盖 tab 且不选中成员", () => {
    const r = parseHashRoute("#tab=cover&member=Unknown+Person", MEMBERS);
    expect(r.tab).toBe("cover");
    expect(r.selectedMemberId).toBeNull();
  });

  it("正确解析并往返序列化全部参数组合", () => {
    const r1 = parseHashRoute("#tab=members&member=Sakura+Miko&memberView=collab", MEMBERS);
    expect(r1).toMatchObject({
      tab: "members",
      selectedMemberId: "Sakura Miko",
      memberViewMode: "collab",
    });
    expect(serializeHashRoute(r1)).toBe("#tab=members&member=Sakura+Miko&memberView=collab");

    const r2 = parseHashRoute("#tab=all&ktv=missing&minViews=10000000", MEMBERS);
    expect(r2).toMatchObject({ tab: "all", ktvStatus: "missing", minViews: 10000000 });
    expect(serializeHashRoute(r2)).toBe("#tab=all&ktv=missing&minViews=10000000");

    const r3 = parseHashRoute("#tab=ktv&ktvPerformer=member%3ASakura+Miko", MEMBERS);
    expect(r3).toMatchObject({ tab: "ktv", ktvPerformer: "member:Sakura Miko" });
    expect(serializeHashRoute(r3)).toBe("#tab=ktv&ktvPerformer=member%3ASakura+Miko");

    const r4 = parseHashRoute("#tab=akatsuki&akatsukiMember=sakuna", MEMBERS);
    expect(r4).toMatchObject({ tab: "akatsuki", akatsukiMember: "sakuna" });
    expect(serializeHashRoute(r4)).toBe("#tab=akatsuki&akatsukiMember=sakuna");

    const r5 = parseHashRoute("#tab=trending", MEMBERS, { trendingEnabled: true });
    expect(r5.tab).toBe("trending");
    expect(serializeHashRoute(r5)).toBe("#tab=trending");
  });

  it("当近期热度功能开关关闭时，#tab=trending 自动回退到默认总榜 all", () => {
    const r = parseHashRoute("#tab=trending", MEMBERS, { trendingEnabled: false });
    expect(r.tab).toBe("all");
  });

  it("保留点歌台缺口来源、仅有他版、搜索词和成员，普通总榜链接保持原样", () => {
    const hash = "#tab=all&ktv=noExact&minViews=10000000&gap=member%3ASakura+Miko&q=Ghost";
    const state = parseHashRoute(hash, MEMBERS);
    expect(serializeHashRoute(state)).toBe(hash);
    expect(serializeHashRoute({ ...state, tab: "ktv" })).toBe("#tab=ktv");
    expect(serializeHashRoute(parseHashRoute("#tab=all&q=Ghost", MEMBERS))).toBe("#tab=all");
  });

  it("detectInitialAdminMode 仅在 ?admin=1 时返回 true", () => {
    expect(detectInitialAdminMode("?admin=1")).toBe(true);
    expect(detectInitialAdminMode("?foo=1&admin=1")).toBe(true);
    expect(detectInitialAdminMode("?admin=0")).toBe(false);
    expect(detectInitialAdminMode("")).toBe(false);
  });
});
