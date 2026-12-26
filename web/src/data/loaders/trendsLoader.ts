import type {
  SongTrendStat,
  ViewTrendWindow,
  ViewTrendWindowKey,
  ViewTrendsData,
} from "@/types";
import { loadJson } from "./loadJson";

export interface LoadTrendsResult {
  ok: boolean;
  data: ViewTrendsData | null;
  error: string | null;
}

const WINDOW_KEYS: readonly ViewTrendWindowKey[] = ["1d", "7d", "30d"];

function isFiniteNonNeg(val: unknown): val is number {
  return typeof val === "number" && Number.isFinite(val) && val >= 0;
}

function sanitizeStat(raw: unknown): SongTrendStat | null {
  if (!raw || typeof raw !== "object") return null;
  const obj = raw as Record<string, unknown>;
  const delta = obj.delta;
  const prevViews = obj.prevViews;
  const dailyAvg = obj.dailyAvg;
  const pct = obj.pct;
  if (!isFiniteNonNeg(delta) || !isFiniteNonNeg(prevViews) || !isFiniteNonNeg(dailyAvg)) {
    return null;
  }
  if (pct !== null && (typeof pct !== "number" || !Number.isFinite(pct) || pct < 0)) {
    return null;
  }
  return {
    delta,
    pct,
    prevViews,
    dailyAvg,
  };
}

function sanitizeWindow(raw: unknown, fallbackTargetDays: number): ViewTrendWindow | null {
  if (!raw || typeof raw !== "object") return null;
  const obj = raw as Record<string, unknown>;
  if (typeof obj.available !== "boolean") return null;

  const bySongRaw = obj.bySong;
  if (!bySongRaw || typeof bySongRaw !== "object" || Array.isArray(bySongRaw)) {
    return null;
  }
  const bySong: Record<string, SongTrendStat> = {};
  for (const [sid, statRaw] of Object.entries(bySongRaw as Record<string, unknown>)) {
    const clean = sanitizeStat(statRaw);
    if (clean) {
      bySong[sid] = clean;
    }
  }

  const newSongIds = Array.isArray(obj.newSongIds)
    ? obj.newSongIds.filter((x): x is string => typeof x === "string" && x.trim().length > 0)
    : [];

  return {
    available: obj.available,
    targetDays: isFiniteNonNeg(obj.targetDays) ? obj.targetDays : fallbackTargetDays,
    actualDays: isFiniteNonNeg(obj.actualDays) ? obj.actualDays : 0,
    fromDate: typeof obj.fromDate === "string" ? obj.fromDate : null,
    toDate: typeof obj.toDate === "string" ? obj.toDate : null,
    reason: typeof obj.reason === "string" ? obj.reason : "",
    eligibleCount: Object.keys(bySong).length,
    newSongCount: newSongIds.length,
    newSongIds,
    bySong,
  };
}

/**
 * 轻量运行时校验 view_trends.json 结构与有限数值，过滤异常条目防止前端崩溃。
 */
export function parseViewTrendsPayload(raw: unknown): ViewTrendsData | null {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
  const obj = raw as Record<string, unknown>;
  const rawWindows = obj.windows;
  if (!rawWindows || typeof rawWindows !== "object" || Array.isArray(rawWindows)) {
    return null;
  }

  const targetDaysByKey: Record<ViewTrendWindowKey, number> = {
    "1d": 1,
    "7d": 7,
    "30d": 30,
  };
  const windows = {} as Record<ViewTrendWindowKey, ViewTrendWindow>;
  for (const key of WINDOW_KEYS) {
    const parsed = sanitizeWindow(
      (rawWindows as Record<string, unknown>)[key],
      targetDaysByKey[key]
    );
    if (!parsed) return null;
    windows[key] = parsed;
  }

  const defaultWinRaw = obj.defaultWindow;
  const defaultWindow: ViewTrendWindowKey =
    defaultWinRaw === "1d" || defaultWinRaw === "7d" || defaultWinRaw === "30d"
      ? defaultWinRaw
      : "7d";

  return {
    schemaVersion: isFiniteNonNeg(obj.schemaVersion) ? obj.schemaVersion : 1,
    generatedAt: typeof obj.generatedAt === "string" ? obj.generatedAt : "",
    snapshotDates: Array.isArray(obj.snapshotDates)
      ? obj.snapshotDates.filter((d): d is string => typeof d === "string")
      : [],
    defaultWindow,
    minPctPrevViews: isFiniteNonNeg(obj.minPctPrevViews) ? obj.minPctPrevViews : 10000,
    minPctDelta: isFiniteNonNeg(obj.minPctDelta) ? obj.minPctDelta : 5000,
    windows,
  };
}

/**
 * 独立懒加载 data/view_trends.json，永不抛出未捕获异常。
 */
export async function loadViewTrendsData(): Promise<LoadTrendsResult> {
  try {
    const res = await loadJson<unknown>("data/view_trends.json", { cache: "no-cache" });
    if (!res.data) {
      return {
        ok: false,
        data: null,
        error: "暂未找到近期热度数据文件，请稍后重试。",
      };
    }
    const parsed = parseViewTrendsPayload(res.data);
    if (!parsed) {
      return {
        ok: false,
        data: null,
        error: "近期热度数据格式异常，已安全降级。",
      };
    }
    return {
      ok: true,
      data: parsed,
      error: null,
    };
  } catch (err) {
    return {
      ok: false,
      data: null,
      error:
        err instanceof Error && err.message
          ? `近期热度数据加载失败（${err.message}）`
          : "近期热度数据加载失败，请稍后重试。",
    };
  }
}
