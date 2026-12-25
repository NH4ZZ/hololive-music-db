import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { STORAGE_KEYS } from "@/composables/useLocalStorageRef";
import { buildKtvReportUrl, KTV_OVERRIDES_EDIT_URL } from "@/domain/ktv/helpers";
import type { KtvOverrides } from "@/types";
import {
  createModerationRepository,
  createSubtitleRequestRepository,
  GithubIssueSubtitleRequestRepository,
  parseModerationBackend,
  parseSubtitleRequestBackend,
  resolveModerationRepository,
  resolveSubtitleRequestRepository,
  StaticFileModerationRepository,
} from "./index";

function createMemoryStorage() {
  const map = new Map<string, string>();
  return {
    getItem: (k: string) => (map.has(k) ? map.get(k)! : null),
    setItem: (k: string, v: string) => {
      map.set(k, String(v));
    },
    removeItem: (k: string) => {
      map.delete(k);
    },
    clear: () => map.clear(),
  };
}

describe("data/repositories", () => {
  beforeEach(() => {
    Object.defineProperty(globalThis, "localStorage", {
      value: createMemoryStorage(),
      configurable: true,
    });
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("StaticFileModerationRepository 支持加载覆写、暂存剔除、按项/末尾撤销与去重保序导出", async () => {
    const remoteOverrides: KtvOverrides = {
      approved_bvids: ["BV_APP"],
      rejected_bvids: ["BV_OLD_1", "BV_OLD_2"],
      trusted_uploaders: [{ uid: "510429025", name: "HanayumeCh" }],
      notes: { BV_OLD_1: "历史剔除" },
    };

    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        ok: true,
        status: 200,
        json: async () => remoteOverrides,
      }))
    );

    const repo = new StaticFileModerationRepository();
    expect(repo.backend).toBe("static");
    expect(repo.capabilities).toMatchObject({
      realtime: false,
      requiresAuth: false,
      canExportFile: true,
    });
    expect(repo.getEditOverridesUrl()).toBe(KTV_OVERRIDES_EDIT_URL);

    const loaded = await repo.loadOverrides();
    expect(loaded).toEqual({
      overrides: remoteOverrides,
      loaded: true,
      error: null,
    });

    await repo.reject(" BV_NEW_1 ");
    await repo.reject("BV_OLD_2");
    await repo.reject("BV_NEW_1");
    await repo.reject("BV_NEW_2");
    expect(await repo.listPendingRejects()).toEqual(["BV_NEW_1", "BV_OLD_2", "BV_NEW_2"]);
    expect(JSON.parse(localStorage.getItem(STORAGE_KEYS.KTV_ADMIN_STAGED) || "[]")).toEqual([
      "BV_NEW_1",
      "BV_OLD_2",
      "BV_NEW_2",
    ]);

    const merged = await repo.buildExportPayload();
    expect(merged.rejected_bvids).toEqual(["BV_OLD_1", "BV_OLD_2", "BV_NEW_1", "BV_NEW_2"]);
    expect(merged.approved_bvids).toEqual(["BV_APP"]);
    expect(merged.trusted_uploaders).toEqual(remoteOverrides.trusted_uploaders);

    // 撤销指定 bvid
    const undoSpecific = await repo.undoReject("BV_OLD_2");
    expect(undoSpecific).toEqual({
      removed: "BV_OLD_2",
      remaining: ["BV_NEW_1", "BV_NEW_2"],
    });

    // 撤销末尾
    const undoLast = await repo.undoReject();
    expect(undoLast).toEqual({
      removed: "BV_NEW_2",
      remaining: ["BV_NEW_1"],
    });

    // 暂存通过、与剔除互斥、导出合并与撤销
    await repo.approve("BV_APP_NEW");
    await repo.approve("BV_NEW_1");
    expect(await repo.listPendingApproves()).toEqual(["BV_APP_NEW", "BV_NEW_1"]);
    expect(await repo.listPendingRejects()).toEqual([]);
    const mergedWithApprove = await repo.buildExportPayload();
    expect(mergedWithApprove.approved_bvids).toEqual(["BV_APP", "BV_APP_NEW", "BV_NEW_1"]);
    const undoApp = await repo.undoApprove();
    expect(undoApp).toEqual({ removed: "BV_NEW_1", remaining: ["BV_APP_NEW"] });
  });

  it("StaticFileModerationRepository 在覆写加载失败时返回告警且导出不硬编码 trusted_uploaders", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        ok: false,
        status: 404,
        json: async () => ({}),
      }))
    );

    const repo = new StaticFileModerationRepository();
    const res = await repo.loadOverrides();
    expect(res.loaded).toBe(false);
    expect(res.overrides).toBeNull();
    expect(res.error).toBeTruthy();

    await repo.reject("BV_ONLY_STAGED");
    const payload = repo.buildExportPayloadSync();
    expect(payload).toEqual({
      approved_bvids: [],
      rejected_bvids: ["BV_ONLY_STAGED"],
      trusted_uploaders: [],
      notes: {},
    });
  });

  it("ModerationRepository 工厂与安全解析正确区分 static 与未接入远端后端", () => {
    expect(parseModerationBackend(undefined)).toBe("static");
    expect(parseModerationBackend("CLOUDFLARE")).toBe("cloudflare");
    expect(parseModerationBackend("supabase")).toBe("supabase");

    expect(createModerationRepository("static").backend).toBe("static");
    expect(() => createModerationRepository("cloudflare")).toThrow(/cloudflare/);
    expect(() => createModerationRepository("supabase")).toThrow(/supabase/);

    const fallback = resolveModerationRepository("cloudflare");
    expect(fallback.repository.backend).toBe("static");
    expect(fallback.warning).toContain("cloudflare");
  });

  it("GithubIssueSubtitleRequestRepository 对齐既有纠错链接并支持求字幕预留", async () => {
    const repo = new GithubIssueSubtitleRequestRepository();
    expect(repo.backend).toBe("github-issue");
    expect(repo.capabilities).toMatchObject({
      realtime: false,
      requiresAuth: false,
      supportsListing: false,
      supportsVoting: false,
    });
    expect(await repo.list()).toEqual([]);

    const sampleVideo = {
      bvid: "BV1TEST12345",
      title: "【KTV】测试字幕",
      uploader: "测试UP",
    };
    const reportUrl = repo.buildExternalUrl({ kind: "ktv-report", video: sampleVideo });
    expect(reportUrl).toBe(buildKtvReportUrl(sampleVideo));

    const submitReport = await repo.submit({ kind: "ktv-report", video: sampleVideo });
    expect(submitReport).toEqual({ mode: "external-url", url: reportUrl });

    const reqRes = await repo.submit({
      kind: "subtitle-request",
      songId: "8ZP5eqm4JqM",
      songTitle: "BIBBIDIBA",
      note: "希望补中日双语",
    });
    expect(reqRes.mode).toBe("external-url");
    expect(reqRes.url).toContain("https://github.com/NH4ZZ/hololive-music-db/issues/new?");
    expect(reqRes.url).toContain("labels=ktv-request");
    expect(reqRes.url).toContain("8ZP5eqm4JqM");

    expect(parseSubtitleRequestBackend("SUPABASE")).toBe("supabase");
    expect(() => createSubtitleRequestRepository("supabase")).toThrow(/supabase/);
    const fallback = resolveSubtitleRequestRepository("cloudflare");
    expect(fallback.repository.backend).toBe("github-issue");
    expect(fallback.warning).toContain("cloudflare");
  });
});
