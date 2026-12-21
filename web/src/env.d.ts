/// <reference types="vite/client" />

import type {
  ArchivedSongMap,
  AvatarStore,
  KtvCoverageData,
  KtvData,
  KtvOverrides,
  MemberProfileMap,
  MusicCatalogData,
  SongTranslations,
} from "@/types";

interface ImportMetaEnv {
  readonly VITE_MODERATION_BACKEND?: string;
  readonly VITE_SUBTITLE_REQUEST_BACKEND?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}

declare global {
  interface Window {
    __HOLO_MUSIC_DATA__?: MusicCatalogData;
    __HOLO_KTV_DATA__?: KtvData;
    __HOLO_KTV_COVERAGE__?: KtvCoverageData;
    __HOLO_KTV_OVERRIDES__?: KtvOverrides;
    __HOLO_MEMBER_PROFILES__?: MemberProfileMap;
    __HOLO_SONG_ZH__?: SongTranslations;
    __HOLO_ARCHIVED_SONGS__?: ArchivedSongMap;
    __HOLO_AVATARS__?: AvatarStore;
  }
}

export {};
