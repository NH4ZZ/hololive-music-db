import { describe, expect, it } from "vitest";
import { STATIC_DATA_FILES, resolveWhitelistedRelPath } from "../../staticDataWhitelist";

describe("staticDataWhitelist", () => {
  it("放行全部显式声明的数据与字典文件（含前导斜杠、无前导斜杠与反斜杠）", () => {
    for (const rel of STATIC_DATA_FILES) {
      expect(resolveWhitelistedRelPath(`/${rel}`)).toBe(rel);
      expect(resolveWhitelistedRelPath(`/${rel}?v=20261221`)).toBe(rel);
      expect(resolveWhitelistedRelPath(rel)).toBe(rel);
      expect(resolveWhitelistedRelPath(rel.replace(/\//g, "\\"))).toBe(rel);
    }
  });

  it("放行白名单目录内合法扩展名的头像文件（含无前导斜杠与反斜杠）", () => {
    expect(resolveWhitelistedRelPath("/assets/avatars/member_sakura_miko.jpg")).toBe(
      "assets/avatars/member_sakura_miko.jpg"
    );
    expect(resolveWhitelistedRelPath("assets/avatars/brand_hololive.png")).toBe(
      "assets/avatars/brand_hololive.png"
    );
    expect(resolveWhitelistedRelPath("assets\\avatars\\member_sakura_miko.jpg")).toBe(
      "assets/avatars/member_sakura_miko.jpg"
    );
  });

  it("严格拒绝敏感凭证、缓存、备份、临时文件与路径穿越（含反斜杠穿越）", () => {
    const blocked = [
      "/cookies.txt",
      "cookies.txt",
      "/cookies.bak.txt",
      "/data/yt_cache.json",
      "data/yt_cache.json",
      "data\\yt_cache.json",
      "/data/view_snapshots.json",
      "data/view_snapshots.json",
      "data\\view_snapshots.json",
      "/data/songs.json.bak",
      "/assets/ktv_videos.fresh.js",
      "/assets/ktv_videos.patched.js",
      "/backups/ktv_videos.raw_backup.js",
      "/scripts/ktv_review_queue.json",
      "/assets/avatars/../../cookies.txt",
      "assets\\avatars\\..\\..\\cookies.txt",
      "/assets/avatars/sub/evil.jpg",
      "/assets/avatars/secret.txt",
      "/data/../cookies.txt",
      "data\\..\\cookies.txt",
      "..\\cookies.txt",
      "/%2e%2e/cookies.txt",
    ];
    for (const p of blocked) {
      expect(resolveWhitelistedRelPath(p)).toBeNull();
    }
  });
});
