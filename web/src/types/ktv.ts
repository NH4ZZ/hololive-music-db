export type KtvReviewStatus = "published" | "pending" | "rejected";

export type KtvReviewTier =
  | "manual_approved"
  | "manual_rejected"
  | "core_whitelist"
  | "trusted_uploader"
  | "tier3_non_ktv"
  | "pending_review"
  | string;

export interface KtvUploader {
  uid: string;
  name: string;
  isOwner?: boolean;
  spaceUrl?: string;
  videoCount?: number;
}

export interface KtvVideo {
  bvid: string;
  uid: string;
  uploader?: string;
  title: string;
  desc?: string;
  cover?: string;
  url?: string;
  views?: number;
  duration?: number | string;
  publishDate?: string | number;
  singerIds?: string[];
  groupIds?: string[];
  reviewStatus?: KtvReviewStatus;
  reviewTier?: KtvReviewTier;
  reviewReason?: string;
}

export interface KtvAuditSummary {
  totalRaw: number;
  published: number;
  pending: number;
  rejected: number;
  tier3NonKtv?: number;
}

export interface KtvData {
  updatedAt?: string;
  uploaders: KtvUploader[];
  videos: KtvVideo[];
  auditSummary?: KtvAuditSummary;
}

export interface KtvCoverageEntry {
  exact: string[];
  other: string[];
}

export interface KtvCoverageTierStats {
  total: number;
  exact: number;
  other: number;
  missing: number;
}

export interface KtvCoverageSummary {
  totalKtv: number;
  matchedExactKtv: number;
  matchedOtherKtv: number;
  unmatchedKtv: number;
  ignoredKtv: number;
  tiers: {
    all: KtvCoverageTierStats;
    "30m"?: KtvCoverageTierStats;
    "10m"?: KtvCoverageTierStats;
    "5m"?: KtvCoverageTierStats;
    "1m"?: KtvCoverageTierStats;
    [tier: string]: KtvCoverageTierStats | undefined;
  };
}

export interface KtvCoverageData {
  updatedAt?: string;
  songUpdatedAt?: string;
  ktvUpdatedAt?: string;
  summary: KtvCoverageSummary;
  bySong: Record<string, KtvCoverageEntry>;
}
