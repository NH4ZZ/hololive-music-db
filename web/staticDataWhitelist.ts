/**
 * 静态数据显式白名单。
 *
 * 设计红线：
 * - 只有此处显式列出的管线产物与只读字典文件，才允许被 dev server 映射或被 build 复制进 web/dist/。
 * - 严禁使用宽泛通配符复制仓库根目录或整个 data/、assets/，避免误把本地 cookies.txt、
 *   data/yt_cache.json、data/*.bak、assets/ktv_videos.*.js、backups/ 等敏感或临时文件打进产物。
 */

export const STATIC_DATA_FILES = [
  "data/songs.json",
  "data/songs.js",
  "data/ktv_overrides.json",
  "data/view_trends.json",
  "assets/ktv_videos.js",
  "assets/ktv_coverage.js",
  "assets/member_profiles.js",
  "assets/song_translations.js",
  "assets/archived_songs.js",
  "assets/member_avatars.js",
  "assets/favicon.svg",
] as const;

export const STATIC_DATA_DIRS = [
  {
    relDir: "assets/avatars",
    allowedExtensions: [".jpg", ".jpeg", ".png", ".webp", ".svg"] as const,
  },
] as const;

const STATIC_FILE_SET: ReadonlySet<string> = new Set(STATIC_DATA_FILES);

/**
 * 规范化 URL 或相对路径，判断其是否落在显式白名单内。
 * 返回安全的相对路径（不含前导斜杠、无 `..` 穿越），未命中返回 null。
 */
export function resolveWhitelistedRelPath(rawUrlPath: string): string | null {
  const withoutQuery = rawUrlPath.split(/[?#]/, 1)[0] ?? "";
  let decoded: string;
  try {
    decoded = decodeURIComponent(withoutQuery);
  } catch {
    return null;
  }

  // 统一分隔符并剥离前导斜杠
  const normalized = decoded.replace(/\\/g, "/").replace(/^\/+/, "");
  if (!normalized || normalized.includes("\0")) return null;

  // 拒绝任何路径穿越片段
  const segments = normalized.split("/");
  if (segments.some((seg) => seg === "" || seg === "." || seg === "..")) {
    return null;
  }

  if (STATIC_FILE_SET.has(normalized)) {
    return normalized;
  }

  for (const dirRule of STATIC_DATA_DIRS) {
    const prefix = `${dirRule.relDir}/`;
    if (normalized.startsWith(prefix)) {
      const rest = normalized.slice(prefix.length);
      // 仅允许单层头像文件名，禁止子目录穿越
      if (!rest || rest.includes("/")) return null;
      const lower = rest.toLowerCase();
      if (dirRule.allowedExtensions.some((ext) => lower.endsWith(ext))) {
        return normalized;
      }
      return null;
    }
  }

  return null;
}
