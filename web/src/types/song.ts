import type { Member } from "./member";

export type SongType = "original" | "cover";
export type VersionKind = "mv" | "live" | "short" | "topic" | string;

export interface Song {
  id: string;
  title: string;
  ytTitle?: string;
  type: SongType;
  isCollab: boolean;
  soloMember?: string | null;
  members: string[];
  collabNote?: string;
  views: number;
  publishDate?: string;
  channel?: string;
  duration?: number;
  versionKind?: VersionKind;
  versionGroup?: string;
  isPrimaryVersion?: boolean;
  title_ja?: string;
  title_en?: string;
  aliases?: string[];
  /** 运行时由搜索索引构建器附加，非原始 JSON 字段 */
  _zhTitle?: string;
  _zhAliases?: string[];
  _searchKey?: string;
}

export interface SongsStats {
  totalSongs: number;
  originalSongs: number;
  coverSongs: number;
  collabSongs: number;
  soloSongs: number;
  totalViews: number;
  memberCount: number;
  skippedUnavailable?: number;
}

export interface AkatsukiSong {
  id: string;
  title: string;
  ytTitle?: string;
  type: SongType;
  memberId: string;
  memberName: string;
  views: number;
  publishDate?: string;
  channel?: string;
  duration?: number;
  _zhTitle?: string;
  _zhAliases?: string[];
  _searchKey?: string;
}

export interface AkatsukiMember {
  id: string;
  name: string;
  zhName?: string;
  emoji?: string;
  handle?: string;
  channelUrl?: string;
  songCount: number;
  originalCount: number;
  coverCount: number;
  totalViews: number;
}

export interface AkatsukiStats {
  totalSongs: number;
  originalSongs: number;
  coverSongs: number;
  totalViews: number;
  memberCount: number;
}

export interface AkatsukiData {
  stats: AkatsukiStats;
  members: AkatsukiMember[];
  songs: AkatsukiSong[];
}

export interface MusicCatalogData {
  updatedAt: string;
  stats: SongsStats;
  members: Member[];
  songs: Song[];
  akatsuki?: AkatsukiData;
}
