/**
 * 通用展示格式化纯函数（逐字移植自旧版 assets/app.js，零 DOM/Vue 依赖）。
 */

export function padRank(rank: number): string {
  return String(rank).padStart(2, "0");
}

export function cleanDebut(raw: string | null | undefined): string {
  if (!raw) return "--";
  const m = String(raw).match(/\d{4}-\d{2}-\d{2}/);
  return m ? m[0] : String(raw);
}

export function formatCompactViews(num: number | string | null | undefined): string {
  const n = Number(num) || 0;
  if (n >= 1e8) return `${(n / 1e8).toFixed(2)} 亿`;
  if (n >= 1e4) return `${(n / 1e4).toFixed(1)} 万`;
  return n.toLocaleString("en-US");
}

export function formatDuration(sec: number | string | null | undefined): string {
  const s = Number(sec) || 0;
  if (s <= 0) return "";
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const r = s % 60;
  if (h > 0) return `${h}:${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
  return `${m}:${String(r).padStart(2, "0")}`;
}

export function normalizeKtvDate(val: string | number | null | undefined): string {
  if (val == null || val === "") return "";
  if (typeof val === "number" && Number.isFinite(val)) {
    if (val > 1e8) {
      const d = new Date(val * 1000);
      if (!Number.isNaN(d.getTime())) return d.toISOString().slice(0, 10);
    }
    return String(val);
  }
  const s = String(val).trim();
  if (/^\d{9,11}$/.test(s)) {
    const d = new Date(Number(s) * 1000);
    if (!Number.isNaN(d.getTime())) return d.toISOString().slice(0, 10);
  }
  return s;
}
