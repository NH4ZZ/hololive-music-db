import type {
  AkatsukiSong,
  Member,
  MemberProfileMap,
  MusicCatalogData,
  Song,
  SongTranslationEntry,
  SongTranslations,
} from "@/types";

export type SortedBaseTitleEntries = ReadonlyArray<readonly [string, SongTranslationEntry]>;

export interface IndexedCatalogData {
  members: Member[];
  songs: Song[];
  akatsukiSongs: AkatsukiSong[];
  membersById: Map<string, Member>;
}

/**
 * 将 byBaseTitle 按关键词长度降序排列（优先匹配更长的曲名，对齐 app.js L503–507）。
 */
export function prepareBaseTitleEntries(
  translations: SongTranslations | null | undefined
): SortedBaseTitleEntries {
  const dict = translations?.byBaseTitle ?? {};
  return Object.entries(dict).sort((a, b) => b[0].length - a[0].length);
}

/**
 * 中文译名匹配引擎（逐字对齐 app.js L509–522）。
 */
export function resolveSongZh(
  song: Pick<Song, "id" | "title" | "title_ja" | "title_en" | "ytTitle" | "aliases">,
  translations: SongTranslations | null | undefined,
  sortedBaseEntries?: SortedBaseTitleEntries
): SongTranslationEntry | null {
  if (!translations) return null;
  if (translations.byId && translations.byId[song.id]) {
    return translations.byId[song.id] ?? null;
  }
  const entries = sortedBaseEntries ?? prepareBaseTitleEntries(translations);
  const hay = `${song.title || ""} ${song.title_ja || ""} ${song.title_en || ""} ${song.ytTitle || ""} ${(song.aliases || []).join(" ")}`;
  for (const [key, val] of entries) {
    if (hay.includes(key)) {
      return val;
    }
  }
  return null;
}

/**
 * 判断是否展示中文译名副标题（逐字对齐 app.js L524–531）。
 */
export function shouldDisplayZh(
  song: Pick<Song, "title">,
  zh: string | null | undefined
): boolean {
  if (!zh) return false;
  const pureTitle = (song.title || "").replace(/\s+/g, "");
  const pureZh = zh.replace(/\s+/g, "");
  // 如果原标题里已经完整包含该中文译名，就不重复展示
  if (pureTitle.includes(pureZh)) return false;
  return true;
}

/**
 * 预构建搜索索引（纯函数，返回带 `_searchKey`/`_zhTitle`/`_zhAliases` 的新对象，不污染输入）。
 * 拼接顺序与字段与旧版 app.js `buildSearchIndexes`（L534–595）完全一致。
 */
export function buildSearchIndexes(
  data: MusicCatalogData,
  memberProfiles: MemberProfileMap = {},
  translations: SongTranslations | null | undefined = null
): IndexedCatalogData {
  const sortedBaseEntries = prepareBaseTitleEntries(translations);

  const members: Member[] = (data.members || []).map((m) => {
    const p = memberProfiles[m.id];
    const aliases = (p?.aliases || []).join(" ");
    return {
      ...m,
      _searchKey:
        `${m.id} ${m.name} ${m.zhName || ""} ${m.gen || ""} ${m.branch || ""} ${aliases}`.toLowerCase(),
    };
  });

  const membersById = new Map<string, Member>(members.map((m) => [m.id, m]));

  const songs: Song[] = (data.songs || []).map((s) => {
    const zhInfo = resolveSongZh(s, translations, sortedBaseEntries);
    const zhTitle = zhInfo ? zhInfo.zh : "";
    const zhAliases = zhInfo && zhInfo.aliases ? zhInfo.aliases : [];
    const memberTokens: string[] = [];
    for (const mid of s.members || []) {
      memberTokens.push(mid);
      const m = membersById.get(mid);
      if (m) {
        memberTokens.push(m.name || "", m.zhName || "");
      }
      const p = memberProfiles[mid];
      if (p?.aliases) {
        memberTokens.push(p.aliases.join(" "));
      }
    }
    const searchKey = [
      s.title || "",
      s.title_ja || "",
      s.title_en || "",
      s.ytTitle || "",
      (s.aliases || []).join(" "),
      s.channel || "",
      s.collabNote || "",
      zhTitle,
      zhAliases.join(" "),
      memberTokens.join(" "),
    ]
      .join(" ")
      .toLowerCase();

    return {
      ...s,
      _zhTitle: zhTitle,
      _zhAliases: zhAliases,
      _searchKey: searchKey,
    };
  });

  let akatsukiSongs: AkatsukiSong[] = [];
  if (data.akatsuki && Array.isArray(data.akatsuki.songs)) {
    const akMembersMap = new Map((data.akatsuki.members || []).map((m) => [m.id, m]));
    akatsukiSongs = data.akatsuki.songs.map((s) => {
      const zhInfo = resolveSongZh(s, translations, sortedBaseEntries);
      const zhTitle = zhInfo ? zhInfo.zh : "";
      const zhAliases = zhInfo && zhInfo.aliases ? zhInfo.aliases : [];
      const m = akMembersMap.get(s.memberId);
      const searchKey = [
        s.title || "",
        s.ytTitle || "",
        s.channel || "",
        s.memberName || "",
        m ? m.zhName || "" : "",
        zhTitle,
        zhAliases.join(" "),
      ]
        .join(" ")
        .toLowerCase();
      return {
        ...s,
        _zhTitle: zhTitle,
        _zhAliases: zhAliases,
        _searchKey: searchKey,
      };
    });
  }

  return { members, songs, akatsukiSongs, membersById };
}

/**
 * 支持空格分隔的多关键词 AND 搜索（逐字对齐 app.js L598–606）。
 */
export function matchesMultiKeywords(searchKey: string, query: string): boolean {
  const trimmed = (query || "").trim().toLowerCase();
  if (!trimmed) return true;
  const tokens = trimmed.split(/\s+/).filter(Boolean);
  for (const tk of tokens) {
    if (!searchKey.includes(tk)) return false;
  }
  return true;
}
