import { describe, expect, it, vi } from "vitest";
import { loadJson, resolveRuntimeAssetUrl } from "./loadJson";

describe("loadJson", () => {
  it("将静态资源路径规范为相对路径，适配根路径与 /next/ 子路径", () => {
    expect(resolveRuntimeAssetUrl("data/songs.json")).toBe("./data/songs.json");
    expect(resolveRuntimeAssetUrl("/data/ktv_overrides.json")).toBe("./data/ktv_overrides.json");
  });

  it("正常返回解析后的 JSON 并标记 loaded=true", async () => {
    const mockFetch = vi.fn(async () => new Response(JSON.stringify({ ok: 1 }), { status: 200 }));
    const res = await loadJson<{ ok: number }>("data/ktv_overrides.json", {
      cache: "no-store",
      fetcher: mockFetch as unknown as typeof fetch,
    });
    expect(res).toEqual({ data: { ok: 1 }, loaded: true, error: null });
    expect(mockFetch).toHaveBeenCalledWith("./data/ktv_overrides.json", { cache: "no-store" });
  });

  it("optional=true 时在 404 或网络异常下优雅降级而不抛错", async () => {
    const mock404 = vi.fn(async () => new Response("Not Found", { status: 404 }));
    const res = await loadJson("data/ktv_overrides.json", {
      optional: true,
      fetcher: mock404 as unknown as typeof fetch,
    });
    expect(res.data).toBeNull();
    expect(res.loaded).toBe(false);
    expect(res.error?.message).toContain("HTTP 404");
  });

  it("非可选文件加载失败时抛出明确错误", async () => {
    const mock500 = vi.fn(async () => new Response("Err", { status: 500 }));
    await expect(
      loadJson("data/songs.json", { fetcher: mock500 as unknown as typeof fetch })
    ).rejects.toThrow("HTTP 500");
  });
});
