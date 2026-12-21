import { describe, expect, it, vi } from "vitest";
import {
  loadJson,
  resolveLegacyFallbackUrl,
  resolveLegacyHomeUrl,
  resolveRuntimeAssetUrl,
} from "./loadJson";

describe("loadJson & URL helpers", () => {
  it("将静态资源路径规范为相对路径，适配根路径与 /next/ 子路径", () => {
    expect(resolveRuntimeAssetUrl("data/songs.json")).toBe("./data/songs.json");
    expect(resolveRuntimeAssetUrl("/data/ktv_overrides.json")).toBe("./data/ktv_overrides.json");
  });

  it("resolveLegacyHomeUrl 在无尾斜杠、带尾斜杠、带仓库前缀与同名父目录边界下均准确", () => {
    expect(resolveLegacyHomeUrl("/next")).toBe("/");
    expect(resolveLegacyHomeUrl("/next/")).toBe("/");
    expect(resolveLegacyHomeUrl("/next/index.html")).toBe("/");
    expect(resolveLegacyHomeUrl("/hololive-music-db/next")).toBe("/hololive-music-db/");
    expect(resolveLegacyHomeUrl("/hololive-music-db/next/")).toBe("/hololive-music-db/");
    expect(resolveLegacyHomeUrl("/hololive-music-db/next/index.html")).toBe("/hololive-music-db/");
    expect(resolveLegacyHomeUrl("/")).toBe("./");
    expect(resolveLegacyHomeUrl("/hololive-music-db/")).toBe("./");
    // 同名父目录或深层子路径不误匹配
    expect(resolveLegacyHomeUrl("/next/next")).toBe("./");
    expect(resolveLegacyHomeUrl("/next/next/")).toBe("./");
    expect(resolveLegacyHomeUrl("/a/b/next/")).toBe("./");
    expect(resolveLegacyHomeUrl("/next-gen/")).toBe("./");
  });

  it("resolveLegacyFallbackUrl 在根路径、无尾斜杠仓库子路径、/next/ 与 /legacy/ 下均准确", () => {
    expect(resolveLegacyFallbackUrl("/")).toBe("/legacy/");
    expect(resolveLegacyFallbackUrl("/index.html")).toBe("/legacy/");
    expect(resolveLegacyFallbackUrl("/hololive-music-db")).toBe("/hololive-music-db/legacy/");
    expect(resolveLegacyFallbackUrl("/hololive-music-db/")).toBe("/hololive-music-db/legacy/");
    expect(resolveLegacyFallbackUrl("/hololive-music-db/index.html")).toBe(
      "/hololive-music-db/legacy/"
    );
    expect(resolveLegacyFallbackUrl("/next/")).toBe("/legacy/");
    expect(resolveLegacyFallbackUrl("/hololive-music-db/next")).toBe("/hololive-music-db/legacy/");
    expect(resolveLegacyFallbackUrl("/hololive-music-db/next/")).toBe("/hololive-music-db/legacy/");
    expect(resolveLegacyFallbackUrl("/legacy/")).toBe("");
    expect(resolveLegacyFallbackUrl("/hololive-music-db/legacy/")).toBe("");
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

  it("optional=true 时在 404 下优雅降级而不抛错", async () => {
    const mock404 = vi.fn(async () => new Response("Not Found", { status: 404 }));
    const res = await loadJson("data/ktv_overrides.json", {
      optional: true,
      fetcher: mock404 as unknown as typeof fetch,
    });
    expect(res.data).toBeNull();
    expect(res.loaded).toBe(false);
    expect(res.error?.message).toContain("HTTP 404");
  });

  it("optional=true 时在非法 JSON、空响应体或网络异常下优雅降级", async () => {
    const mockMalformed = vi.fn(async () => new Response("{broken json", { status: 200 }));
    const r1 = await loadJson("data/ktv_overrides.json", {
      optional: true,
      fetcher: mockMalformed as unknown as typeof fetch,
    });
    expect(r1.data).toBeNull();
    expect(r1.loaded).toBe(false);
    expect(r1.error).toBeInstanceOf(Error);

    const mockEmpty = vi.fn(async () => new Response("", { status: 200 }));
    const r2 = await loadJson("data/ktv_overrides.json", {
      optional: true,
      fetcher: mockEmpty as unknown as typeof fetch,
    });
    expect(r2.data).toBeNull();
    expect(r2.loaded).toBe(false);
    expect(r2.error).toBeInstanceOf(Error);

    const mockNetworkFail = vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    });
    const r3 = await loadJson("data/ktv_overrides.json", {
      optional: true,
      fetcher: mockNetworkFail as unknown as typeof fetch,
    });
    expect(r3.data).toBeNull();
    expect(r3.loaded).toBe(false);
    expect(r3.error?.message).toContain("Failed to fetch");
  });

  it("非可选文件加载失败或响应体损坏时抛出明确错误", async () => {
    const mock500 = vi.fn(async () => new Response("Err", { status: 500 }));
    await expect(
      loadJson("data/songs.json", { fetcher: mock500 as unknown as typeof fetch })
    ).rejects.toThrow("HTTP 500");

    const mockMalformed = vi.fn(async () => new Response("not-json", { status: 200 }));
    await expect(
      loadJson("data/songs.json", { fetcher: mockMalformed as unknown as typeof fetch })
    ).rejects.toThrow();
  });
});
