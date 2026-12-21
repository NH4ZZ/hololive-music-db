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
 * 解析相对静态资源路径（兼容根路径 `/`、子路径 `/hololive-music-db/`、以及双轨预览 `/next/`）。
 */
export function resolveRuntimeAssetUrl(relPath: string): string {
  const clean = relPath.replace(/^\/+/, "");
  if (typeof window !== "undefined" && window.location) {
    // 使用相对路径（由浏览器相对当前页面目录解析，不硬编码仓库名或 /next/）
    return `./${clean}`;
  }
  return `./${clean}`;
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
