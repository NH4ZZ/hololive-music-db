import { FEATURE_TRENDING_ENABLED } from "@/config/features";
import type { RankingKtvFilter } from "@/domain/ranking/filter";

export type AppTab =
  | "all"
  | "original"
  | "cover"
  | "collab"
  | "trending"
  | "members"
  | "ktv"
  | "akatsuki";
export type MemberViewMode = "solo" | "collab";

const VALID_TABS: ReadonlySet<string> = new Set<AppTab>([
  "all",
  "original",
  "cover",
  "collab",
  "trending",
  "members",
  "ktv",
  "akatsuki",
]);

const RANKING_TABS: ReadonlySet<AppTab> = new Set<AppTab>(["all", "original", "cover", "collab"]);

export interface HashRouteState {
  tab: AppTab;
  selectedMemberId: string | null;
  memberViewMode: MemberViewMode;
  ktvStatus: RankingKtvFilter;
  gapPerformer?: string | null;
  gapSearch?: string;
  minViews: number;
  ktvPerformer: string;
  akatsukiMember: string;
}

/**
 * 兼容旧版 hash，点歌台的缺口范围和关键词仅在主榜恢复。
 */
export function parseHashRoute(
  rawHash: string,
  validMemberIds: ReadonlySet<string> | ReadonlyMap<string, unknown>,
  options: { trendingEnabled?: boolean } = {}
): HashRouteState {
  const trendingEnabled = options.trendingEnabled ?? FEATURE_TRENDING_ENABLED;
  const clean = (rawHash || "").replace(/^#/, "");
  const defaults: HashRouteState = {
    tab: "all",
    selectedMemberId: null,
    memberViewMode: "solo",
    ktvStatus: "ALL",
    minViews: 0,
    ktvPerformer: "ALL",
    akatsukiMember: "ALL",
  };
  if (!clean) return defaults;

  const params = new URLSearchParams(clean);
  const tabRaw = params.get("tab");
  let tab: AppTab = tabRaw && VALID_TABS.has(tabRaw) ? (tabRaw as AppTab) : "all";
  if (tab === "trending" && !trendingEnabled) {
    tab = "all";
  }

  const mid = params.get("member");
  const hasMember = Boolean(mid && validMemberIds.has(mid));
  let selectedMemberId: string | null = null;
  let memberViewMode: MemberViewMode = "solo";

  if (hasMember && mid) {
    tab = "members";
    selectedMemberId = mid;
    memberViewMode = params.get("memberView") === "collab" ? "collab" : "solo";
  }

  const ktvPerformer = params.get("ktvPerformer") || "ALL";
  const ktvSt = params.get("ktv");
  const ktvStatus: RankingKtvFilter =
    ktvSt === "exact" || ktvSt === "other" || ktvSt === "missing" || ktvSt === "noExact" ? ktvSt : "ALL";
  const gapPerformer = isRankingTab(tab) ? params.get("gap") || null : null;
  const mv = Number(params.get("minViews") || 0);
  const minViews = Number.isFinite(mv) && mv > 0 ? mv : 0;
  const akatsukiMember = params.get("akatsukiMember") || "ALL";

  return {
    tab,
    selectedMemberId,
    memberViewMode,
    ktvStatus,
    gapPerformer,
    gapSearch: gapPerformer ? params.get("q") || "" : "",
    minViews,
    ktvPerformer,
    akatsukiMember,
  };
}

/**
 * 序列化当前路由状态为 URL hash。
 */
export function serializeHashRoute(state: HashRouteState): string {
  const params = new URLSearchParams();
  params.set("tab", state.tab);

  if (state.tab === "members" && state.selectedMemberId) {
    params.set("member", state.selectedMemberId);
    if (state.memberViewMode === "collab") {
      params.set("memberView", "collab");
    }
  }
  if (RANKING_TABS.has(state.tab)) {
    if (state.ktvStatus !== "ALL") params.set("ktv", state.ktvStatus);
    if (state.minViews > 0) params.set("minViews", String(state.minViews));
    if (state.gapPerformer) {
      params.set("gap", state.gapPerformer);
      if (state.gapSearch) params.set("q", state.gapSearch);
    }
  }
  if (state.tab === "ktv" && state.ktvPerformer !== "ALL") {
    params.set("ktvPerformer", state.ktvPerformer);
  }
  if (state.tab === "akatsuki" && state.akatsukiMember !== "ALL") {
    params.set("akatsukiMember", state.akatsukiMember);
  }

  return `#${params.toString()}`;
}

export function applyHashToHistory(nextHash: string, usePush = false): void {
  if (typeof window === "undefined") return;
  if (window.location.hash !== nextHash) {
    if (usePush) {
      window.history.pushState(null, "", nextHash);
    } else {
      window.history.replaceState(null, "", nextHash);
    }
  }
}

export function isRankingTab(tab: AppTab): tab is "all" | "original" | "cover" | "collab" {
  return RANKING_TABS.has(tab);
}
