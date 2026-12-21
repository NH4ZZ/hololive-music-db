export type BranchCode = "JP" | "DEV_IS" | "ID" | "EN" | string;
export type MemberStatus = "active" | "graduated" | string;

export interface Member {
  id: string;
  name: string;
  zhName?: string;
  emoji?: string;
  branch: BranchCode;
  gen?: string;
  status: MemberStatus;
  debut?: string;
  wikiTitle?: string;
  soloCount: number;
  soloOriginalCount: number;
  soloCoverCount: number;
  soloViews: number;
  collabCount: number;
  _searchKey?: string;
}

export interface MemberProfile {
  color?: string;
  aliases?: string[];
  greeting?: string;
  musicStyle?: string;
}

export type MemberProfileMap = Record<string, MemberProfile>;

export interface ArchivedSong {
  title: string;
  zhTitle?: string;
  type?: string;
  platform?: string;
  url: string;
  note?: string;
}

export type ArchivedSongMap = Record<string, ArchivedSong[]>;

export interface SongTranslationEntry {
  zh: string;
  aliases?: string[];
}

export interface SongTranslations {
  byId: Record<string, SongTranslationEntry>;
  byBaseTitle: Record<string, SongTranslationEntry>;
}

export interface AvatarStore {
  sourceNote?: string;
  brand?: Record<string, string>;
  members?: Record<string, string>;
  akatsuki?: Record<string, string>;
  units?: Record<string, string>;
  unitMembers?: Record<string, string[]>;
}
