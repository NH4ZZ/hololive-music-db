import { normalizeBvidList } from "@/domain/ktv/visibility";

/**
 * 既有 localStorage 键名常量（严格对齐 docs/refactor-baseline.md §3.2，严禁改名）。
 */
export const STORAGE_KEYS = {
  THEME: "holo_music_theme",
  VIEW_MODE: "holo_music_view",
  KTV_PICKER_SECTION: "holo_ktv_picker_section",
  KTV_PICKER_ONLY_KTV: "holo_ktv_picker_only_ktv",
  KTV_USER_HIDDEN: "ktv_user_hidden_bvids",
  KTV_ADMIN_STAGED: "ktv_admin_staged_rejected_bvids",
  KTV_ADMIN_STAGED_APPROVED: "ktv_admin_staged_approved_bvids",
} as const;

export function readStorage(key: string, fallback = ""): string {
  try {
    if (typeof localStorage === "undefined") return fallback;
    const val = localStorage.getItem(key);
    return val === null ? fallback : val;
  } catch {
    return fallback;
  }
}

export function writeStorage(key: string, value: string): void {
  try {
    if (typeof localStorage === "undefined") return;
    localStorage.setItem(key, String(value));
  } catch {
    // 隐私模式或配额不足时静默降级
  }
}

export function readBvidArrayStorage(key: string): string[] {
  try {
    if (typeof localStorage === "undefined") return [];
    const raw = localStorage.getItem(key);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return normalizeBvidList(parsed);
  } catch {
    return [];
  }
}

export function writeBvidArrayStorage(key: string, arr: readonly string[]): void {
  try {
    if (typeof localStorage === "undefined") return;
    localStorage.setItem(key, JSON.stringify(normalizeBvidList(arr)));
  } catch {
    // 隐私模式或配额不足时静默降级
  }
}

/**
 * 仅从当前 URL 查询串识别 `?admin=1`（对齐基线 §3.1：纯内存态，绝不写入 storage）。
 */
export function detectInitialAdminMode(search?: string): boolean {
  try {
    const raw = search ?? (typeof window !== "undefined" ? window.location.search : "");
    return new URLSearchParams(raw).get("admin") === "1";
  } catch {
    return false;
  }
}
