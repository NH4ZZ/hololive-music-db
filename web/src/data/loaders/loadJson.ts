export interface LoadJsonOptions {
  cache?: RequestCache;
  /** 可选文件（如 ktv_overrides.json）加载失败时不抛错，由调用方按 loaded=false 降级 */
  optional?: boolean;
  fetcher?: typeof fetch;
}

export interface LoadJsonResult<T> {
  data: T | null;
  loaded: boolean;
  error: Error | null;
}

/**
 * 解析相对静态资源路径（兼容根路径 `/`、子路径 `/hololive-music-db/`、以及双轨 `/next/` 与 `/legacy/`）。
 */
export function resolveRuntimeAssetUrl(relPath: string): string {
  const clean = relPath.replace(/^\/+/, "");
  return `./${clean}`;
}

/**
 * 计算从 `/next` 或 `/next/`（含 GitHub Pages 仓库前缀子路径）返回根路径的显式 URL。
 * 严格约束：仅匹配根级 `/next` 或单级仓库前缀 `/<repo>/next`（且父目录自身不能同名 `next`），
 * 避免无尾斜杠 `/repo/next` 时 `../` 跳偏，也避免未来深层或同名父目录误匹配。
 */
export function resolveLegacyHomeUrl(pathname: string): string {
  const normalized = pathname || "/";
  // 匹配 `/next`、`/next/`、`/next/index.html` 或 `/<single-segment>/next`（可选尾斜杠 / index.html）
  const match = normalized.match(/^(\/[^/]+)?\/next(?:\/(?:index\.html)?)?$/);
  if (match) {
    const prefix = match[1] || "";
    if (prefix === "/next") return "./";
    return `${prefix}/`;
  }
  return "./";
}

/**
 * 计算旧版应急回退入口 `/legacy/` 的显式 URL（P7 根路径切换为 Vue 3 后使用）：
 * - `/`、`/index.html` → `/legacy/`
 * - `/hololive-music-db`、`/hololive-music-db/`、`/hololive-music-db/index.html` → `/hololive-music-db/legacy/`
 * - `/next/` 或 `/hololive-music-db/next/` → `/legacy/` 或 `/hololive-music-db/legacy/`
 * - 已位于 `/legacy` 下 → `""`（不显示重复入口）
 */
export function resolveLegacyFallbackUrl(pathname: string): string {
  const normalized = pathname || "/";
  if (/^(\/[^/]+)?\/legacy(?:\/|$)/.test(normalized)) {
    return "";
  }
  const nextMatch = normalized.match(/^(\/[^/]+)?\/next(?:\/(?:index\.html)?)?$/);
  if (nextMatch) {
    const prefix = nextMatch[1] || "";
    if (prefix !== "/next") {
      return `${prefix}/legacy/`;
    }
  }
  const stripped = normalized.replace(/\/index\.html$/i, "").replace(/\/+$/, "");
  if (!stripped || stripped === "/") {
    return "/legacy/";
  }
  return `${stripped}/legacy/`;
}

export async function loadJson<T>(
  relPath: string,
  options: LoadJsonOptions = {}
): Promise<LoadJsonResult<T>> {
  const fetcher = options.fetcher ?? fetch;
  const url = resolveRuntimeAssetUrl(relPath);
  try {
    const res = await fetcher(url, { cache: options.cache ?? "no-cache" });
    if (!res.ok) {
      throw new Error(`加载 ${relPath} 失败：HTTP ${res.status}`);
    }
    const parsed = (await res.json()) as T;
    return { data: parsed, loaded: true, error: null };
  } catch (rawErr) {
    const error = rawErr instanceof Error ? rawErr : new Error(String(rawErr));
    if (options.optional) {
      return { data: null, loaded: false, error };
    }
    throw error;
  }
}
