export type ViewTrendWindowKey = "1d" | "7d" | "30d";

export type ViewTrendSortKey = "delta" | "pct" | "dailyAvg";

export interface SongTrendStat {
  delta: number;
  pct: number | null;
  prevViews: number;
  dailyAvg: number;
}

export interface ViewTrendWindow {
  available: boolean;
  targetDays: number;
  actualDays: number;
  fromDate: string | null;
  toDate: string | null;
  reason: string;
  eligibleCount: number;
  newSongCount: number;
  newSongIds: string[];
  bySong: Record<string, SongTrendStat>;
}

export interface ViewTrendsData {
  schemaVersion: number;
  generatedAt: string;
  snapshotDates: string[];
  defaultWindow: ViewTrendWindowKey;
  minPctPrevViews: number;
  minPctDelta: number;
  windows: Record<ViewTrendWindowKey, ViewTrendWindow>;
}
