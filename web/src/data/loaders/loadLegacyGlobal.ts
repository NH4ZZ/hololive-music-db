import { resolveRuntimeAssetUrl } from "./loadJson";

type HoloGlobalKey =
  | "__HOLO_MUSIC_DATA__"
  | "__HOLO_KTV_DATA__"
  | "__HOLO_KTV_COVERAGE__"
  | "__HOLO_KTV_OVERRIDES__"
  | "__HOLO_MEMBER_PROFILES__"
  | "__HOLO_SONG_ZH__"
  | "__HOLO_ARCHIVED_SONGS__"
  | "__HOLO_AVATARS__";

const inflightMap = new Map<string, Promise<unknown>>();

/**
 * 运行时动态加载传统 `<script>` 挂载的 `window.__HOLO_*__` 数据文件。
 *
 * 设计目的：
 * - 不将 Python 管线产物打进 Vite bundle，保持管线零感知；
 * - 支持并发去重，若 window 上已存在目标全局变量则直接返回；
 * - 相对路径解析天然兼容 `/`、`/hololive-music-db/`、`/next/`。
 */
export function loadLegacyGlobal<K extends HoloGlobalKey>(
  relPath: string,
  globalKey: K,
  options: { optional?: boolean } = {}
): Promise<NonNullable<Window[K]> | null> {
  if (typeof window === "undefined" || typeof document === "undefined") {
    return Promise.reject(new Error(`无法在非浏览器环境通过 <script> 加载 ${relPath}`));
  }

  const existing = window[globalKey];
  if (existing !== undefined && existing !== null) {
    return Promise.resolve(existing as NonNullable<Window[K]>);
  }

  const cacheKey = `${relPath}::${globalKey}`;
  const inflight = inflightMap.get(cacheKey);
  if (inflight) {
    return inflight as Promise<NonNullable<Window[K]> | null>;
  }

  const url = resolveRuntimeAssetUrl(relPath);
  const promise = new Promise<NonNullable<Window[K]> | null>((resolve, reject) => {
    const script = document.createElement("script");
    script.src = url;
    script.async = true;
    script.dataset.holoLegacyData = globalKey;

    script.onload = () => {
      const value = window[globalKey];
      if (value !== undefined && value !== null) {
        resolve(value as NonNullable<Window[K]>);
      } else if (options.optional) {
        resolve(null);
      } else {
        reject(new Error(`脚本 ${relPath} 已加载，但未定义 window.${globalKey}`));
      }
    };

    script.onerror = () => {
      script.remove();
      inflightMap.delete(cacheKey);
      if (options.optional) {
        resolve(null);
      } else {
        reject(new Error(`无法加载静态数据脚本：${relPath}`));
      }
    };

    document.head.appendChild(script);
  });

  inflightMap.set(cacheKey, promise);
  return promise;
}
