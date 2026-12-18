(() => {
  "use strict";

  const PAGE_SIZE = 100;
  const MAX_SHOW_ALL = 500;

  const state = {
    data: null,
    membersById: new Map(),
    tab: "all", // all | original | cover | collab | members | akatsuki
    viewMode: localStorage.getItem("holo_music_view") === "grid" ? "grid" : "list",
    search: "",
    branch: "ALL",
    collab: "ALL",
    collabType: "ALL",
    sort: "views_desc",
    visibleCount: PAGE_SIZE,

    // 成员页状态
    memberSearch: "",
    memberBranch: "ALL",
    memberStatus: "ALL",
    memberSort: "views_desc",
    selectedMemberId: null,
    memberViewMode: "solo", // solo | collab
    memberSubtype: "all",
    memberSongSearch: "",
    memberSoloSort: "views_desc",
    memberCollabSubtype: "all",
    memberCollabSearch: "",
    memberCollabSort: "views_desc",

    // KTV 字幕专区状态
    ktvPerformer: "ALL",
    ktvSort: "date_desc",
    ktvSearch: "",

    // 晓组织独立模块状态
    akatsukiMember: "ALL",
    akatsukiType: "ALL",
    akatsukiSort: "views_desc",
    akatsukiSearch: "",

    // 随机抽歌弹窗状态
    lastRandomSongId: null,
    randomScope: "all", // all | current
  };

  const els = {
    updatedBadge: document.getElementById("updatedBadge"),
    randomDiceBtn: document.getElementById("randomDiceBtn"),
    themeToggle: document.getElementById("themeToggle"),
    backToTopBtn: document.getElementById("backToTopBtn"),
    randomSongModal: document.getElementById("randomSongModal"),
    randomModalCard: document.getElementById("randomModalCard"),
    randomBackdropGlow: document.getElementById("randomBackdropGlow"),
    randomScopeBtn: document.getElementById("randomScopeBtn"),
    rerollSongBtn: document.getElementById("rerollSongBtn"),
    closeRandomModalBtn: document.getElementById("closeRandomModalBtn"),
    randomCoverLink: document.getElementById("randomCoverLink"),
    randomCoverImg: document.getElementById("randomCoverImg"),
    randomDurationTag: document.getElementById("randomDurationTag"),
    randomBadges: document.getElementById("randomBadges"),
    randomSongTitle: document.getElementById("randomSongTitle"),
    randomSongZh: document.getElementById("randomSongZh"),
    randomSongMeta: document.getElementById("randomSongMeta"),
    statTotal: document.getElementById("statTotal"),
    statSoloCollab: document.getElementById("statSoloCollab"),
    statOriginal: document.getElementById("statOriginal"),
    statCover: document.getElementById("statCover"),
    statViews: document.getElementById("statViews"),
    statMembers: document.getElementById("statMembers"),
    tabCountAll: document.getElementById("tabCountAll"),
    tabCountOrig: document.getElementById("tabCountOrig"),
    tabCountCover: document.getElementById("tabCountCover"),
    tabCountCollab: document.getElementById("tabCountCollab"),
    tabCountMembers: document.getElementById("tabCountMembers"),
    tabCountKtv: document.getElementById("tabCountKtv"),
    tabCountAkatsuki: document.getElementById("tabCountAkatsuki"),
    tabBtns: Array.from(document.querySelectorAll(".tab-btn")),
    ruleBanner: document.getElementById("ruleBanner"),
    rankingView: document.getElementById("rankingView"),
    membersView: document.getElementById("membersView"),
    ktvView: document.getElementById("ktvView"),
    ktvStatsMeta: document.getElementById("ktvStatsMeta"),
    ktvPerformerFilter: document.getElementById("ktvPerformerFilter"),
    ktvPerformerChips: document.getElementById("ktvPerformerChips"),
    ktvUnitChips: document.getElementById("ktvUnitChips"),
    ktvSearch: document.getElementById("ktvSearch"),
    ktvSortFilter: document.getElementById("ktvSortFilter"),
    ktvSummary: document.getElementById("ktvSummary"),
    ktvVideoGrid: document.getElementById("ktvVideoGrid"),
    akatsukiView: document.getElementById("akatsukiView"),
    akatsukiStatsMeta: document.getElementById("akatsukiStatsMeta"),
    akatsukiMemberChips: document.getElementById("akatsukiMemberChips"),
    akatsukiSearch: document.getElementById("akatsukiSearch"),
    akatsukiTypeFilter: document.getElementById("akatsukiTypeFilter"),
    akatsukiSortFilter: document.getElementById("akatsukiSortFilter"),
    akatsukiSummary: document.getElementById("akatsukiSummary"),
    akatsukiSongList: document.getElementById("akatsukiSongList"),
    songSearch: document.getElementById("songSearch"),
    songSearchDropdown: document.getElementById("songSearchDropdown"),
    branchFilter: document.getElementById("branchFilter"),
    collabFilter: document.getElementById("collabFilter"),
    collabTypeFilter: document.getElementById("collabTypeFilter"),
    sortFilter: document.getElementById("sortFilter"),
    viewToggleList: document.getElementById("viewToggleList"),
    viewToggleGrid: document.getElementById("viewToggleGrid"),
    rankingSummary: document.getElementById("rankingSummary"),
    resetFiltersBtn: document.getElementById("resetFiltersBtn"),
    songList: document.getElementById("songList"),
    paginationBar: document.getElementById("paginationBar"),
    loadMoreBtn: document.getElementById("loadMoreBtn"),
    showAllBtn: document.getElementById("showAllBtn"),

    memberDirectory: document.getElementById("memberDirectory"),
    memberSearch: document.getElementById("memberSearch"),
    memberBranchFilter: document.getElementById("memberBranchFilter"),
    memberStatusFilter: document.getElementById("memberStatusFilter"),
    memberSortFilter: document.getElementById("memberSortFilter"),
    memberGrid: document.getElementById("memberGrid"),

    memberDetail: document.getElementById("memberDetail"),
    backToMembersBtn: document.getElementById("backToMembersBtn"),
    backToMemberSoloBtn: document.getElementById("backToMemberSoloBtn"),
    quickMemberSelect: document.getElementById("quickMemberSelect"),
    memberProfileCard: document.getElementById("memberProfileCard"),
    memberSoloPage: document.getElementById("memberSoloPage"),
    memberSoloModeCount: document.getElementById("memberSoloModeCount"),
    openMemberCollabPageBtn: document.getElementById("openMemberCollabPageBtn"),
    memberCollabEntryMeta: document.getElementById("memberCollabEntryMeta"),
    subTabs: Array.from(document.querySelectorAll("[data-subtype]")),
    memberSongSearch: document.getElementById("memberSongSearch"),
    memberSoloSort: document.getElementById("memberSoloSort"),
    memberSoloCountHint: document.getElementById("memberSoloCountHint"),
    memberSoloList: document.getElementById("memberSoloList"),
    memberArchiveSection: document.getElementById("memberArchiveSection"),
    memberArchiveCount: document.getElementById("memberArchiveCount"),
    memberArchiveList: document.getElementById("memberArchiveList"),

    memberCollabPage: document.getElementById("memberCollabPage"),
    memberCollabPageTitle: document.getElementById("memberCollabPageTitle"),
    memberCollabPageStats: document.getElementById("memberCollabPageStats"),
    collabSubTabs: Array.from(document.querySelectorAll("[data-collab-subtype]")),
    memberCollabSearch: document.getElementById("memberCollabSearch"),
    memberCollabSort: document.getElementById("memberCollabSort"),
    memberCollabCountHint: document.getElementById("memberCollabCountHint"),
    memberCollabList: document.getElementById("memberCollabList"),
    footerMeta: document.getElementById("footerMeta"),
  };

  // 工具函数
  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function cleanDebut(raw) {
    if (!raw) return "--";
    const m = String(raw).match(/\d{4}-\d{2}-\d{2}/);
    return m ? m[0] : String(raw);
  }

  function formatCompactViews(num) {
    const n = Number(num) || 0;
    if (n >= 1e8) return (n / 1e8).toFixed(2) + " 亿";
    if (n >= 1e4) return (n / 1e4).toFixed(1) + " 万";
    return n.toLocaleString("en-US");
  }

  function formatDuration(sec) {
    const s = Number(sec) || 0;
    if (s <= 0) return "";
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const r = s % 60;
    if (h > 0) return `${h}:${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
    return `${m}:${String(r).padStart(2, "0")}`;
  }

  function getMemberArchivedSongs(mid) {
    const map = window.__HOLO_ARCHIVED_SONGS__ || {};
    return Array.isArray(map[mid]) ? map[mid] : [];
  }

  function getMemberProfile(mid) {
    const map = window.__HOLO_MEMBER_PROFILES__ || {};
    return map[mid] || null;
  }

  function getMemberColor(mid) {
    const p = getMemberProfile(mid);
    return (p && p.color) || "";
  }

  function getEmojiSizeClass(emoji) {
    const str = String(emoji || "").trim();
    const count =
      typeof Intl !== "undefined" && Intl.Segmenter
        ? Array.from(new Intl.Segmenter("en", { granularity: "grapheme" }).segment(str)).length
        : Array.from(str).length;
    if (count >= 3) return "emoji-3";
    if (count === 2) return "emoji-2";
    return "";
  }

  function formatMemberLabel(mid) {
    const m = state.membersById.get(mid);
    if (!m) return mid;
    return m.zhName && m.zhName !== m.name ? `${m.emoji} ${m.zhName}` : `${m.emoji} ${m.name}`;
  }

  // 中文译名匹配引擎
  const baseTitleEntries = (() => {
    const dict = (window.__HOLO_SONG_ZH__ && window.__HOLO_SONG_ZH__.byBaseTitle) || {};
    // 按关键词长度降序，优先匹配更长的曲名
    return Object.entries(dict).sort((a, b) => b[0].length - a[0].length);
  })();

  function resolveSongZh(song) {
    const dict = window.__HOLO_SONG_ZH__;
    if (!dict) return null;
    if (dict.byId && dict.byId[song.id]) {
      return dict.byId[song.id];
    }
    const hay = `${song.title || ""} ${song.ytTitle || ""}`;
    for (const [key, val] of baseTitleEntries) {
      if (hay.includes(key)) {
        return val;
      }
    }
    return null;
  }

  function shouldDisplayZh(song, zh) {
    if (!zh) return false;
    const pureTitle = (song.title || "").replace(/\s+/g, "");
    const pureZh = zh.replace(/\s+/g, "");
    // 如果原标题里已经完整包含该中文译名，就不重复展示
    if (pureTitle.includes(pureZh)) return false;
    return true;
  }

  // 预构建搜索索引（极大提升 3,159 首曲目下的实时搜索速度）
  function buildSearchIndexes(data) {
    const profileMap = window.__HOLO_MEMBER_PROFILES__ || {};

    for (const m of data.members || []) {
      const p = profileMap[m.id] || {};
      const aliases = (p.aliases || []).join(" ");
      m._searchKey = `${m.id} ${m.name} ${m.zhName || ""} ${m.gen || ""} ${m.branch || ""} ${aliases}`.toLowerCase();
    }

    for (const s of data.songs || []) {
      const zhInfo = resolveSongZh(s);
      s._zhTitle = zhInfo ? zhInfo.zh : "";
      s._zhAliases = zhInfo && zhInfo.aliases ? zhInfo.aliases : [];
      const memberTokens = [];
      for (const mid of s.members || []) {
        memberTokens.push(mid);
        const m = state.membersById.get(mid);
        if (m) {
          memberTokens.push(m.name || "", m.zhName || "");
        }
        const p = profileMap[mid];
        if (p && p.aliases) {
          memberTokens.push(p.aliases.join(" "));
        }
      }
      s._searchKey = [
        s.title || "",
        s.ytTitle || "",
        s.channel || "",
        s.collabNote || "",
        s._zhTitle,
        s._zhAliases.join(" "),
        memberTokens.join(" "),
      ]
        .join(" ")
        .toLowerCase();
    }

    if (data.akatsuki && Array.isArray(data.akatsuki.songs)) {
      const akMembersMap = new Map((data.akatsuki.members || []).map((m) => [m.id, m]));
      for (const s of data.akatsuki.songs) {
        const zhInfo = resolveSongZh(s);
        s._zhTitle = zhInfo ? zhInfo.zh : "";
        s._zhAliases = zhInfo && zhInfo.aliases ? zhInfo.aliases : [];
        const m = akMembersMap.get(s.memberId);
        s._searchKey = [
          s.title || "",
          s.ytTitle || "",
          s.channel || "",
          s.memberName || "",
          m ? m.zhName || "" : "",
          s._zhTitle,
          s._zhAliases.join(" "),
        ]
          .join(" ")
          .toLowerCase();
      }
    }
  }

  // 支持空格分隔的多关键词 AND 搜索（如："星街 彗星" / "船长 海盗"）
  function matchesMultiKeywords(searchKey, query) {
    const trimmed = (query || "").trim().toLowerCase();
    if (!trimmed) return true;
    const tokens = trimmed.split(/\s+/).filter(Boolean);
    for (const tk of tokens) {
      if (!searchKey.includes(tk)) return false;
    }
    return true;
  }

  // 防抖 + 中文输入法兼容绑定
  function bindDebouncedSearch(inputEl, onSearch, delay = 150) {
    if (!inputEl) return;
    let timer = null;
    let isComposing = false;
    const trigger = (val) => {
      clearTimeout(timer);
      timer = setTimeout(() => onSearch(val), delay);
    };
    inputEl.addEventListener("compositionstart", () => {
      isComposing = true;
    });
    inputEl.addEventListener("compositionend", (e) => {
      isComposing = false;
      trigger(e.target.value);
    });
    inputEl.addEventListener("input", (e) => {
      if (isComposing) return;
      trigger(e.target.value);
    });
  }

  // ===== 搜索关联词推荐引擎 =====
  let activeSuggestIndex = -1;

  function extractShortSongTitle(song) {
    let t = String(song.title || "").trim();
    t = t.replace(/【[^】]*】/g, " ").replace(/\[[^\]]*\]/g, " ");
    t = t.replace(/\((official|cover|original|mv|short ver\.?|full ver\.?|acoustic[^)]*)\)/gi, " ");
    t = t.replace(/\s+/g, " ").trim();
    if (t.includes(" / ")) {
      const parts = t.split(" / ").map((x) => x.trim()).filter(Boolean);
      if (parts.length >= 2) t = parts[0];
    } else if (t.includes("／")) {
      const parts = t.split("／").map((x) => x.trim()).filter(Boolean);
      if (parts.length >= 2) t = parts[0];
    }
    return t || song.title || "";
  }

  function highlightMatch(text, query) {
    const safeText = escapeHtml(text);
    const tokens = String(query || "")
      .trim()
      .split(/\s+/)
      .filter((t) => t.length > 0)
      .sort((a, b) => b.length - a.length);
    if (tokens.length === 0) return safeText;
    const escapedTokens = tokens.map((t) => escapeHtml(t).replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
    const re = new RegExp(`(${escapedTokens.join("|")})`, "gi");
    return safeText.replace(re, '<mark class="suggest-hl">$1</mark>');
  }

  function closeSearchDropdown() {
    if (!els.songSearchDropdown) return;
    els.songSearchDropdown.classList.add("hidden");
    els.songSearchDropdown.innerHTML = "";
    activeSuggestIndex = -1;
  }

  function applySuggestionQuery(q) {
    els.songSearch.value = q;
    state.search = q;
    state.visibleCount = PAGE_SIZE;
    closeSearchDropdown();
    renderRankingView();
  }

  function renderSearchDropdown(rawQuery) {
    if (!els.songSearchDropdown || !state.data) return;
    const q = String(rawQuery || "").trim();
    if (!q) {
      closeSearchDropdown();
      return;
    }

    const matchedMembers = state.data.members
      .filter((m) => matchesMultiKeywords(m._searchKey || "", q))
      .sort((a, b) => b.soloViews - a.soloViews);

    const matchedSongs = state.data.songs
      .filter((s) => matchesMultiKeywords(s._searchKey || "", q))
      .sort((a, b) => b.views - a.views);

    const itemsHtml = [];

    // 1. 顶部直接搜索项
    itemsHtml.push(`
      <button type="button" class="suggest-item" role="option" data-suggest-query="${escapeHtml(q)}">
        <span class="suggest-icon" aria-hidden="true">🔍</span>
        <span class="suggest-text">
          <span class="suggest-main">搜索“${escapeHtml(q)}”</span>
        </span>
      </button>
    `);

    // 2. 热门直达歌曲（最多 2 首，仿网易云封面+副标题）
    const topSongs = matchedSongs.slice(0, 2);
    for (const s of topSongs) {
      const shortTitle = extractShortSongTitle(s);
      const ytUrl = `https://www.youtube.com/watch?v=${encodeURIComponent(s.id)}`;
      const thumbUrl = `https://i.ytimg.com/vi/${encodeURIComponent(s.id)}/default.jpg`;
      const singers = (s.members || [])
        .slice(0, 3)
        .map((mid) => {
          const m = state.membersById.get(mid);
          return m ? (m.zhName || m.name) : mid;
        })
        .join(" / ");
      const subText = singers ? `歌曲 · ${singers}` : `歌曲 · ${s.channel || "Hololive"}`;
      const zhTag = shouldDisplayZh(s, s._zhTitle) ? `<span class="suggest-tag">${escapeHtml(s._zhTitle)}</span>` : "";

      itemsHtml.push(`
        <a class="suggest-item" role="option" href="${ytUrl}" target="_blank" rel="noopener noreferrer">
          <img class="suggest-thumb" src="${thumbUrl}" alt="" loading="lazy" />
          <span class="suggest-text">
            <span class="suggest-main">${highlightMatch(shortTitle, q)}</span>
            <span class="suggest-sub">${escapeHtml(subText)}</span>
          </span>
          ${zhTag}
        </a>
      `);
    }

    // 3. 匹配成员直达（最多 1 位）
    if (matchedMembers.length > 0) {
      const m = matchedMembers[0];
      const color = getMemberColor(m.id);
      const styleAttr = color ? ` style="--member-color:${escapeHtml(color)}"` : "";
      const displayName = m.zhName && m.zhName !== m.name ? `${m.zhName} (${m.name})` : m.name;
      itemsHtml.push(`
        <button type="button" class="suggest-item" role="option" data-suggest-member="${escapeHtml(m.id)}">
          <span class="suggest-avatar ${getEmojiSizeClass(m.emoji)}"${styleAttr}>${escapeHtml(m.emoji)}</span>
          <span class="suggest-text">
            <span class="suggest-main">${highlightMatch(displayName, q)}</span>
            <span class="suggest-sub">成员主页 · ${escapeHtml(m.gen)} · 单人 ${m.soloCount} 首</span>
          </span>
          <span class="suggest-tag">进入个人榜</span>
        </button>
      `);
    }

    // 4. 关联词推荐列表（最多 5 条）
    const suggestions = [];
    const seen = new Set([q.toLowerCase()]);
    const addSuggestion = (text, tag = "") => {
      const clean = String(text || "").replace(/\s+/g, " ").trim();
      if (!clean || seen.has(clean.toLowerCase())) return;
      seen.add(clean.toLowerCase());
      suggestions.push({ text: clean, tag });
    };

    if (matchedMembers.length > 0) {
      const primaryM = matchedMembers[0];
      const mName = primaryM.zhName || primaryM.name;
      addSuggestion(mName);
      if (primaryM.name && primaryM.name !== mName) {
        addSuggestion(primaryM.name);
      }
      // 推荐该成员的热门代表作组合词
      for (const s of matchedSongs) {
        if (suggestions.length >= 5) break;
        const shortTitle = extractShortSongTitle(s);
        if (shortTitle.length <= 24) {
          addSuggestion(`${mName} ${shortTitle}`, s._zhTitle && shouldDisplayZh(s, s._zhTitle) ? s._zhTitle : "");
        }
      }
    } else {
      for (const s of matchedSongs) {
        if (suggestions.length >= 5) break;
        const shortTitle = extractShortSongTitle(s);
        if (s._zhTitle) addSuggestion(s._zhTitle);
        if (shortTitle.length <= 28) addSuggestion(shortTitle);
      }
    }

    if (suggestions.length > 0) {
      itemsHtml.push('<div class="suggest-divider"></div>');
      for (const item of suggestions.slice(0, 5)) {
        itemsHtml.push(`
          <button type="button" class="suggest-item" role="option" data-suggest-query="${escapeHtml(item.text)}">
            <span class="suggest-icon" aria-hidden="true">🔍</span>
            <span class="suggest-text">
              <span class="suggest-main">${highlightMatch(item.text, q)}</span>
            </span>
            ${item.tag ? `<span class="suggest-tag">${escapeHtml(item.tag)}</span>` : ""}
          </button>
        `);
      }
    }

    els.songSearchDropdown.innerHTML = itemsHtml.join("");
    els.songSearchDropdown.classList.remove("hidden");
    activeSuggestIndex = -1;
  }

  function getSongBranches(song) {
    const set = new Set();
    for (const mid of song.members || []) {
      const m = state.membersById.get(mid);
      if (m) set.add(m.branch);
    }
    return set;
  }

  function renderSongRow(song, rank, opts = {}) {
    const rankClass =
      rank === 1 ? "rank-num rank-1" : rank === 2 ? "rank-num rank-2" : rank === 3 ? "rank-num rank-3" : "rank-num";
    const ytUrl = `https://www.youtube.com/watch?v=${encodeURIComponent(song.id)}`;
    const thumbUrl = `https://i.ytimg.com/vi/${encodeURIComponent(song.id)}/mqdefault.jpg`;
    const dur = formatDuration(song.duration);

    const typeBadge =
      song.type === "original"
        ? `<span class="badge badge-original">原创</span>`
        : `<span class="badge badge-cover">翻唱</span>`;

    const collabBadge = song.isCollab
      ? `<span class="badge badge-collab" title="合作作品计入总榜，不计入单人榜单">合作作品</span>`
      : "";

    let membersHtml = "";
    const memberIds = song.members || [];
    if (memberIds.length > 0) {
      const showIds = memberIds.slice(0, 6);
      membersHtml = showIds
        .map((mid) => {
          const label = escapeHtml(formatMemberLabel(mid));
          const c = getMemberColor(mid);
          const styleAttr = c ? ` style="--chip-color:${escapeHtml(c)}"` : "";
          return `<button type="button" class="member-chip" data-open-member="${escapeHtml(mid)}"${styleAttr}>${label}</button>`;
        })
        .join("");
      if (memberIds.length > 6) {
        membersHtml += `<span class="badge badge-grad">+${memberIds.length - 6} 人</span>`;
      }
    } else if (song.channel) {
      membersHtml = `<span class="badge badge-grad">${escapeHtml(song.channel)}</span>`;
    }

    const showYtSub = song.ytTitle && song.ytTitle.trim() !== song.title.trim();
    const zhHtml = shouldDisplayZh(song, song._zhTitle)
      ? `<span class="song-zh-title">${escapeHtml(song._zhTitle)}</span>`
      : "";

    return `
      <article class="song-row ${song.isCollab ? "is-collab" : ""}">
        <div class="rank-col">
          <span class="${rankClass}">${opts.hideRank ? "•" : rank}</span>
        </div>
        <a class="thumb-link" href="${ytUrl}" target="_blank" rel="noopener noreferrer" aria-label="在 YouTube 打开 ${escapeHtml(song.title)}">
          <img src="${thumbUrl}" alt="${escapeHtml(song.title)}" loading="lazy" />
          ${dur ? `<span class="duration-tag">${dur}</span>` : ""}
        </a>
        <div class="song-info">
          <div class="song-title-line">
            <a class="song-title" href="${ytUrl}" target="_blank" rel="noopener noreferrer">${escapeHtml(song.title)}</a>
            ${zhHtml}
          </div>
          ${showYtSub ? `<div class="yt-sub" title="${escapeHtml(song.ytTitle)}">${escapeHtml(song.ytTitle)}</div>` : ""}
          <div class="meta-tags">
            ${typeBadge}
            ${collabBadge}
            ${membersHtml}
          </div>
        </div>
        <div class="views-col">
          <div class="views-main">${formatCompactViews(song.views)}</div>
          <div class="views-exact">${Number(song.views).toLocaleString("en-US")} 次播放</div>
          <div class="publish-date">${escapeHtml(song.publishDate || "日期未知")}</div>
        </div>
      </article>
    `;
  }

  function getFilteredRankingSongs() {
    const songs = state.data.songs;
    const filtered = songs.filter((s) => {
      if (state.tab === "original" && s.type !== "original") return false;
      if (state.tab === "cover" && s.type !== "cover") return false;
      if (state.tab === "collab") {
        if (!s.isCollab) return false;
        if (state.collabType !== "ALL" && s.type !== state.collabType) return false;
      } else {
        if (state.collab === "SOLO" && s.isCollab) return false;
        if (state.collab === "COLLAB" && !s.isCollab) return false;
      }
      if (state.branch !== "ALL") {
        const branches = getSongBranches(s);
        if (!branches.has(state.branch)) return false;
      }
      if (!matchesMultiKeywords(s._searchKey || "", state.search)) return false;
      return true;
    });

    if (state.sort === "views_desc") {
      filtered.sort((a, b) => b.views - a.views);
    } else if (state.sort === "views_asc") {
      filtered.sort((a, b) => a.views - b.views);
    } else if (state.sort === "date_desc") {
      filtered.sort((a, b) => (b.publishDate || "").localeCompare(a.publishDate || "") || b.views - a.views);
    } else if (state.sort === "date_asc") {
      filtered.sort((a, b) => (a.publishDate || "9999").localeCompare(b.publishDate || "9999") || b.views - a.views);
    }
    return filtered;
  }

  function applyViewMode() {
    const isGrid = state.viewMode === "grid";
    els.songList.classList.toggle("view-grid", isGrid);
    if (els.viewToggleList) els.viewToggleList.classList.toggle("active", !isGrid);
    if (els.viewToggleGrid) els.viewToggleGrid.classList.toggle("active", isGrid);
  }

  function renderRankingView() {
    applyViewMode();
    const list = getFilteredRankingSongs();
    const total = list.length;
    const slice = list.slice(0, state.visibleCount);

    const isCollabTab = state.tab === "collab";
    els.collabFilter.classList.toggle("hidden", isCollabTab);
    els.collabTypeFilter.classList.toggle("hidden", !isCollabTab);

    const hasActiveFilter =
      state.search.trim() !== "" ||
      state.branch !== "ALL" ||
      (!isCollabTab && state.collab !== "ALL") ||
      (isCollabTab && state.collabType !== "ALL") ||
      state.sort !== "views_desc";

    els.resetFiltersBtn.classList.toggle("hidden", !hasActiveFilter);

    const tabNameMap = {
      all: "全部音乐总榜",
      original: "原创曲总榜",
      cover: "翻唱曲总榜",
      collab: "合作作品榜",
    };
    if (isCollabTab) {
      const origInList = list.filter((x) => x.type === "original").length;
      els.rankingSummary.textContent = `合作作品榜：共 ${total.toLocaleString()} 首（合作原创 ${origInList} 首，合作翻唱 ${
        total - origInList
      } 首） · 当前展示前 ${slice.length} 首`;
    } else {
      const collabInList = list.filter((x) => x.isCollab).length;
      els.rankingSummary.textContent = `${tabNameMap[state.tab]}：共 ${total.toLocaleString()} 首（其中单人 ${
        total - collabInList
      } 首，合作 ${collabInList} 首） · 当前展示前 ${slice.length} 首`;
    }

    if (slice.length === 0) {
      els.songList.innerHTML = `<div class="empty-state">没有找到符合条件的音乐作品，请尝试放宽筛选或更换关键词。</div>`;
      els.paginationBar.classList.add("hidden");
      return;
    }

    els.songList.innerHTML = slice.map((song, idx) => renderSongRow(song, idx + 1)).join("");

    const remaining = total - slice.length;
    if (remaining > 0) {
      els.paginationBar.classList.remove("hidden");
      els.loadMoreBtn.textContent = `加载更多（剩余 ${remaining.toLocaleString()} 首）`;
      // 剩余超过 500 首时隐藏“显示全部”按钮，避免一次性渲染过多 DOM 卡顿
      els.showAllBtn.classList.toggle("hidden", remaining > MAX_SHOW_ALL);
    } else {
      els.paginationBar.classList.add("hidden");
    }
  }

  function renderMemberDirectory() {
    let list = state.data.members.filter((m) => {
      if (state.memberBranch !== "ALL" && m.branch !== state.memberBranch) return false;
      if (state.memberStatus !== "ALL" && m.status !== state.memberStatus) return false;
      if (!matchesMultiKeywords(m._searchKey || "", state.memberSearch)) return false;
      return true;
    });

    list = [...list];
    if (state.memberSort === "views_desc") {
      list.sort((a, b) => b.soloViews - a.soloViews || b.soloCount - a.soloCount);
    } else if (state.memberSort === "count_desc") {
      list.sort((a, b) => b.soloCount - a.soloCount || b.soloViews - a.soloViews);
    }

    if (list.length === 0) {
      els.memberGrid.innerHTML = `<div class="empty-state">未找到匹配的 Hololive 成员。</div>`;
      return;
    }

    els.memberGrid.innerHTML = list
      .map((m) => {
        const primary = m.zhName || m.name;
        const secondary = m.zhName && m.zhName !== m.name ? m.name : m.gen;
        const statusBadge =
          m.status === "graduated" ? `<span class="badge badge-grad">已毕业</span>` : "";
        const color = getMemberColor(m.id);
        const styleAttr = color ? ` style="--member-color:${escapeHtml(color)}"` : "";
        return `
          <button type="button" class="member-card" data-open-member="${escapeHtml(m.id)}"${styleAttr}>
            <div class="member-card-top">
              <div class="member-emoji ${getEmojiSizeClass(m.emoji)}">${escapeHtml(m.emoji)}</div>
              <div class="member-names">
                <div class="member-primary-name">${escapeHtml(primary)}</div>
                <div class="member-secondary-name">${escapeHtml(secondary)}</div>
              </div>
            </div>
            <div class="member-card-meta">
              <span class="badge badge-branch">${escapeHtml(m.gen)}</span>
              ${statusBadge}
              ${getMemberArchivedSongs(m.id).length > 0 ? `<span class="badge badge-bili">📦 站外补档 ${getMemberArchivedSongs(m.id).length} 首</span>` : ""}
            </div>
            <div class="member-card-stats">
              <span>单人 ${m.soloCount} 首（原 ${m.soloOriginalCount} / 翻 ${m.soloCoverCount}）</span>
              <strong>${formatCompactViews(m.soloViews)}</strong>
            </div>
          </button>
        `;
      })
      .join("");
  }

  function sortSongList(list, sortKey) {
    const arr = [...list];
    if (sortKey === "views_desc") arr.sort((a, b) => b.views - a.views);
    else if (sortKey === "views_asc") arr.sort((a, b) => a.views - b.views);
    else if (sortKey === "date_desc") arr.sort((a, b) => (b.publishDate || "").localeCompare(a.publishDate || "") || b.views - a.views);
    else if (sortKey === "date_asc") arr.sort((a, b) => (a.publishDate || "9999").localeCompare(b.publishDate || "9999") || b.views - a.views);
    return arr;
  }

  function renderMemberDetail() {
    const m = state.membersById.get(state.selectedMemberId);
    if (!m) {
      state.selectedMemberId = null;
      renderMembersView();
      return;
    }

    els.quickMemberSelect.value = m.id;

    const primary = m.zhName ? `${m.zhName}（${m.name}）` : m.name;
    const statusBadge =
      m.status === "graduated" ? `<span class="badge badge-grad">已毕业</span>` : `<span class="badge badge-original">在籍</span>`;
    const profileInfo = getMemberProfile(m.id);
    const memberColor = (profileInfo && profileInfo.color) || "";
    if (memberColor) {
      els.memberProfileCard.style.setProperty("--member-color", memberColor);
    } else {
      els.memberProfileCard.style.removeProperty("--member-color");
    }

    const showcaseHtml = profileInfo
      ? `
        <div class="profile-showcase">
          <p class="profile-greeting">“${escapeHtml(profileInfo.greeting)}”</p>
          <div class="profile-style-row">
            <span class="profile-style-badge">🎵 音乐风格</span>
            <span>${escapeHtml(profileInfo.musicStyle)}</span>
          </div>
        </div>
      `
      : "";

    els.memberProfileCard.innerHTML = `
      <div class="profile-header-row">
        <div class="profile-left">
          <div class="profile-emoji ${getEmojiSizeClass(m.emoji)}">${escapeHtml(m.emoji)}</div>
          <div>
            <h2>${escapeHtml(primary)}</h2>
            <div class="profile-sub">${escapeHtml(m.gen)} · 出道日期：${escapeHtml(cleanDebut(m.debut))}</div>
            <div class="meta-tags">
              <span class="badge badge-branch">Hololive ${escapeHtml(m.branch)}</span>
              ${statusBadge}
            </div>
          </div>
        </div>
        <div class="profile-stats">
          <div class="profile-stat-item">
            <span>单人音乐总数</span>
            <strong>${m.soloCount} 首</strong>
          </div>
          <div class="profile-stat-item">
            <span>单人原创 / 翻唱</span>
            <strong>${m.soloOriginalCount} / ${m.soloCoverCount}</strong>
          </div>
          <div class="profile-stat-item">
            <span>单人累计播放量</span>
            <strong class="accent-holo">${formatCompactViews(m.soloViews)}</strong>
          </div>
          <div class="profile-stat-item">
            <span>参与合作曲（不入单人榜）</span>
            <strong>${m.collabCount} 首</strong>
          </div>
        </div>
      </div>
      ${showcaseHtml}
    `;

    const isCollabPage = state.memberViewMode === "collab";
    els.memberSoloPage.classList.toggle("hidden", isCollabPage);
    els.memberCollabPage.classList.toggle("hidden", !isCollabPage);
    els.backToMemberSoloBtn.classList.toggle("hidden", !isCollabPage);

    const allMemberCollabs = state.data.songs.filter((s) => s.isCollab && (s.members || []).includes(m.id));
    const collabOrigCount = allMemberCollabs.filter((s) => s.type === "original").length;
    const collabCoverCount = allMemberCollabs.length - collabOrigCount;
    const collabTotalViews = allMemberCollabs.reduce((acc, s) => acc + (s.views || 0), 0);

    if (!isCollabPage) {
      els.memberSoloModeCount.textContent = `${m.soloCount} 首`;
      els.memberCollabEntryMeta.textContent = `共 ${allMemberCollabs.length} 首（合作原创 ${collabOrigCount} / 合作翻唱 ${collabCoverCount}）· 点击进入独立专页`;

      const soloSongs = sortSongList(
        state.data.songs
          .filter((s) => !s.isCollab && s.soloMember === m.id)
          .filter((s) => (state.memberSubtype === "all" ? true : s.type === state.memberSubtype))
          .filter((s) => matchesMultiKeywords(s._searchKey || "", state.memberSongSearch)),
        state.memberSoloSort
      );

      els.memberSoloCountHint.textContent = `共 ${soloSongs.length} 首单人曲（合作作品严格不计入本榜单）`;
      const archivedAll = getMemberArchivedSongs(m.id);
      const archivedFiltered = archivedAll
        .filter((a) => (state.memberSubtype === "all" ? true : a.type === state.memberSubtype))
        .filter((a) => matchesMultiKeywords(`${a.title || ""} ${a.zhTitle || ""} ${a.note || ""} ${a.platform || ""}`.toLowerCase(), state.memberSongSearch));

      if (soloSongs.length === 0) {
        const emptyHint =
          archivedAll.length > 0
            ? "该成员原 YouTube 频道已注销或清档，暂无可计入排名的 YouTube 单人视频，请查看下方「站外补档 / 纪念档案」。"
            : "当前筛选条件下暂无单人音乐视频。";
        els.memberSoloList.innerHTML = `<div class="empty-state">${emptyHint}</div>`;
      } else {
        els.memberSoloList.innerHTML = soloSongs.map((song, idx) => renderSongRow(song, idx + 1)).join("");
      }

      if (els.memberArchiveSection) {
        if (archivedFiltered.length > 0) {
          els.memberArchiveSection.classList.remove("hidden");
          els.memberArchiveCount.textContent = `${archivedFiltered.length} 首补档（不计入排名）`;
          els.memberArchiveList.innerHTML = archivedFiltered
            .map((a) => {
              const typeBadge =
                a.type === "original"
                  ? `<span class="badge badge-original">原创</span>`
                  : `<span class="badge badge-cover">翻唱</span>`;
              const zhHtml = a.zhTitle ? `<span class="song-zh-title">${escapeHtml(a.zhTitle)}</span>` : "";
              return `
                <article class="archive-row">
                  <div class="archive-info">
                    <div class="archive-title-line">
                      <a class="archive-title" href="${escapeHtml(a.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(a.title)}</a>
                      ${zhHtml}
                    </div>
                    <div class="meta-tags">
                      <span class="badge badge-bili">${escapeHtml(a.platform || "Bilibili")} 补档</span>
                      ${typeBadge}
                      ${a.note ? `<span class="archive-note">${escapeHtml(a.note)}</span>` : ""}
                    </div>
                  </div>
                  <a class="archive-jump-btn" href="${escapeHtml(a.url)}" target="_blank" rel="noopener noreferrer">▶ 前往 ${escapeHtml(a.platform || "Bilibili")} 观看</a>
                </article>
              `;
            })
            .join("");
        } else {
          els.memberArchiveSection.classList.add("hidden");
          els.memberArchiveList.innerHTML = "";
        }
      }
    } else {
      const shortName = m.zhName || m.name;
      els.memberCollabPageTitle.textContent = `${m.emoji} ${shortName} · 合作作品独立专页`;
      els.memberCollabPageStats.innerHTML = `
        <span>合作总计 <strong>${allMemberCollabs.length}</strong> 首</span>
        <span>合作原创 <strong>${collabOrigCount}</strong></span>
        <span>合作翻唱 <strong>${collabCoverCount}</strong></span>
        <span>累计播放 <strong>${formatCompactViews(collabTotalViews)}</strong></span>
      `;

      const filteredCollabs = sortSongList(
        allMemberCollabs
          .filter((s) => (state.memberCollabSubtype === "all" ? true : s.type === state.memberCollabSubtype))
          .filter((s) => matchesMultiKeywords(s._searchKey || "", state.memberCollabSearch)),
        state.memberCollabSort
      );

      const subLabel =
        state.memberCollabSubtype === "original" ? "合作原创" : state.memberCollabSubtype === "cover" ? "合作翻唱" : "全部合作曲";
      els.memberCollabCountHint.textContent = `${subLabel}：共 ${filteredCollabs.length} 首（不计入单人榜单）`;

      if (filteredCollabs.length === 0) {
        els.memberCollabList.innerHTML = `<div class="empty-state">当前筛选条件下暂无合作作品。</div>`;
      } else {
        els.memberCollabList.innerHTML = filteredCollabs.map((song, idx) => renderSongRow(song, idx + 1)).join("");
      }
    }
  }

  function renderMembersView() {
    const showDetail = Boolean(state.selectedMemberId);
    els.memberDirectory.classList.toggle("hidden", showDetail);
    els.memberDetail.classList.toggle("hidden", !showDetail);
    if (showDetail) {
      renderMemberDetail();
    } else {
      renderMemberDirectory();
    }
  }

  function renderKtvView() {
    const ktv = window.__HOLO_KTV_DATA__ || { uploaders: [], videos: [] };
    const uploaders = ktv.uploaders || [];
    const videos = ktv.videos || [];

    const totalViews = videos.reduce((acc, v) => acc + (Number(v.views) || 0), 0);
    if (els.ktvStatsMeta) {
      els.ktvStatsMeta.innerHTML = `
        <span>收录 UP 主 <strong>${uploaders.length}</strong></span>
        <span>KTV 字幕作品 <strong>${videos.length.toLocaleString()}</strong></span>
        <span>累计播放 <strong>${formatCompactViews(totalViews)}</strong></span>
      `;
    }

    const singerCountMap = new Map();
    const unitCountMap = new Map();
    for (const v of videos) {
      for (const memberId of (v.singerIds || [])) {
        singerCountMap.set(memberId, (singerCountMap.get(memberId) || 0) + 1);
      }
      for (const unit of (v.groupIds || [])) {
        unitCountMap.set(unit, (unitCountMap.get(unit) || 0) + 1);
      }
    }

    const activePerformer = state.ktvPerformer || "ALL";
    if (els.ktvPerformerFilter) els.ktvPerformerFilter.hidden = videos.length === 0;
    if (els.ktvPerformerChips) {
      const members = (state.data && Array.isArray(state.data.members)) ? state.data.members : [];
      const pills = [
        `<button type="button" class="ktv-up-pill ${activePerformer === "ALL" ? "active" : ""}" data-ktv-performer="ALL">
          🎤 全部演唱者 <span class="ak-pill-meta">${videos.length}首</span>
        </button>`,
        ...members.filter((m) => singerCountMap.has(m.id)).map((m) => {
          const key = `member:${m.id}`;
          const emoji = m.emoji ? `<span class="ktv-chip-emoji" aria-hidden="true">${escapeHtml(m.emoji)}</span>` : "";
          return `
            <button type="button" class="ktv-up-pill ${activePerformer === key ? "active" : ""}" data-ktv-performer="${escapeHtml(key)}" title="${escapeHtml(m.name || m.id)}">
              ${emoji}${escapeHtml(m.zhName || m.name || m.id)} <span class="ak-pill-meta">${singerCountMap.get(m.id)}首</span>
            </button>
          `;
        }),
      ];
      els.ktvPerformerChips.innerHTML = pills.join("");
    }

    if (els.ktvUnitChips) {
      const units = Array.from(unitCountMap.keys()).sort((a, b) => unitCountMap.get(b) - unitCountMap.get(a) || a.localeCompare(b, "zh"));
      els.ktvUnitChips.innerHTML = units.map((unit) => {
        const key = `unit:${unit}`;
        return `
          <button type="button" class="ktv-up-pill ${activePerformer === key ? "active" : ""}" data-ktv-performer="${escapeHtml(key)}">
            ${escapeHtml(unit)} <span class="ak-pill-meta">${unitCountMap.get(unit)}首</span>
          </button>
        `;
      }).join("");
    }

    if (videos.length === 0) {
      els.ktvSummary.textContent = "尚未导入 B 站 KTV 字幕视频数据";
      els.ktvVideoGrid.innerHTML = `
        <div class="empty-state" style="grid-column: 1 / -1;">
          <p><strong>还没有导入 B 站 KTV 字幕视频数据</strong></p>
          <p>请在项目根目录运行 <code>python fetch_bili_ktv.py</code>，脚本会自动抓取指定 UP 主的 Hololive KTV 字幕视频并写入 <code>assets/ktv_videos.js</code>，完成后刷新本页即可展示！</p>
        </div>
      `;
      return;
    }

    let list = videos.filter((v) => {
      if (activePerformer !== "ALL") {
        const sep = activePerformer.indexOf(":");
        const scope = sep > 0 ? activePerformer.slice(0, sep) : "";
        const key = sep > 0 ? activePerformer.slice(sep + 1) : "";
        const matched = (scope === "member" && (v.singerIds || []).includes(key))
          || (scope === "unit" && (v.groupIds || []).includes(key));
        if (!matched) return false;
      }
      const singerNames = (v.singerIds || [])
        .map((id) => state.membersById.get(id))
        .filter(Boolean)
        .map((m) => `${m.zhName || ""} ${m.name || ""}`)
        .join(" ");
      const hay = `${v.title || ""} ${v.uploader || ""} ${v.bvid || ""} ${v.desc || ""} ${singerNames} ${(v.groupIds || []).join(" ")}`.toLowerCase();
      if (!matchesMultiKeywords(hay, state.ktvSearch)) return false;
      return true;
    });

    list = [...list];
    if (state.ktvSort === "views_desc") {
      list.sort((a, b) => (Number(b.views) || 0) - (Number(a.views) || 0));
    } else if (state.ktvSort === "date_asc") {
      list.sort((a, b) => (a.publishDate || "9999").localeCompare(b.publishDate || "9999"));
    } else {
      list.sort((a, b) => (b.publishDate || "").localeCompare(a.publishDate || "") || (Number(b.views) || 0) - (Number(a.views) || 0));
    }

    let scopeLabel = "全部演唱者与组合";
    if (activePerformer.startsWith("member:")) {
      const member = state.membersById.get(activePerformer.slice(7));
      scopeLabel = member ? `演唱者：${member.zhName || member.name}（${member.name}）` : `演唱者：${activePerformer.slice(7)}`;
    } else if (activePerformer.startsWith("unit:")) {
      scopeLabel = `组合 / 企划：${activePerformer.slice(5)}`;
    }
    els.ktvSummary.textContent = `${scopeLabel}：共 ${list.length.toLocaleString()} 个 Hololive KTV 字幕视频`;

    if (list.length === 0) {
      els.ktvVideoGrid.innerHTML = `<div class="empty-state" style="grid-column: 1 / -1;">当前筛选条件下暂无匹配的 KTV 字幕视频。</div>`;
      return;
    }

    els.ktvVideoGrid.innerHTML = list
      .map((v) => {
        const url = v.url || `https://www.bilibili.com/video/${encodeURIComponent(v.bvid)}/`;
        const cover = v.cover || "";
        const dur = typeof v.duration === "number" ? formatDuration(v.duration) : (v.duration || "");
        const spaceUrl = `https://space.bilibili.com/${encodeURIComponent(v.uid)}`;
        const upObj = uploaders.find((u) => String(u.uid) === String(v.uid));
        const isOwner = upObj && upObj.isOwner;
        return `
          <article class="ktv-card">
            <a class="ktv-thumb-wrap" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">
              ${cover ? `<img src="${escapeHtml(cover)}" alt="${escapeHtml(v.title)}" loading="lazy" referrerpolicy="no-referrer" />` : ""}
              <span class="ktv-badge-corner">🎤 KTV字幕</span>
              ${dur ? `<span class="duration-tag">${escapeHtml(dur)}</span>` : ""}
            </a>
            <div class="ktv-card-body">
              <a class="ktv-title" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(v.title)}">${escapeHtml(v.title)}</a>
              <div class="ktv-meta-row">
                <a class="ktv-up-link" href="${escapeHtml(spaceUrl)}" target="_blank" rel="noopener noreferrer">
                  UP：${escapeHtml(v.uploader || `UID ${v.uid}`)} ${isOwner ? '<span class="ktv-owner-tag">站长</span>' : ""}
                </a>
                <span>${v.views ? formatCompactViews(v.views) + " 播放 · " : ""}${escapeHtml(v.publishDate || "")}</span>
              </div>
            </div>
          </article>
        `;
      })
      .join("");
  }

  function renderAkatsukiView() {
    const ak = state.data.akatsuki;
    if (!ak || !ak.songs) {
      els.akatsukiSummary.textContent = "暂无晓组织数据";
      els.akatsukiSongList.innerHTML = `<div class="empty-state">暂未收录晓组织数据。</div>`;
      return;
    }

    const st = ak.stats;
    els.akatsukiStatsMeta.innerHTML = `
      <span>收录账号 <strong>${st.memberCount}</strong></span>
      <span>音乐作品 <strong>${st.totalSongs}</strong>（原 ${st.originalSongs} / 翻 ${st.coverSongs}）</span>
      <span>总播放量 <strong>${formatCompactViews(st.totalViews)}</strong></span>
    `;

    const members = ak.members || [];
    const pills = [
      `<button type="button" class="ak-member-pill ${state.akatsukiMember === "ALL" ? "active" : ""}" data-ak-member="ALL">
        ☁️ 全部晓组织 <span class="ak-pill-meta">${st.totalSongs}首</span>
      </button>`,
      ...members.map(
        (m) => `
          <button type="button" class="ak-member-pill ${state.akatsukiMember === m.id ? "active" : ""}" data-ak-member="${escapeHtml(m.id)}">
            ${escapeHtml(m.emoji)} ${escapeHtml(m.name)} <span class="ak-pill-meta">${m.songCount}首 · ${formatCompactViews(m.totalViews)}</span>
          </button>
        `
      ),
    ];
    els.akatsukiMemberChips.innerHTML = pills.join("");

    const membersMap = new Map(members.map((m) => [m.id, m]));
    let list = ak.songs.filter((s) => {
      if (state.akatsukiMember !== "ALL" && s.memberId !== state.akatsukiMember) return false;
      if (state.akatsukiType !== "ALL" && s.type !== state.akatsukiType) return false;
      if (!matchesMultiKeywords(s._searchKey || "", state.akatsukiSearch)) return false;
      return true;
    });

    list = sortSongList(list, state.akatsukiSort);

    const curMember = membersMap.get(state.akatsukiMember);
    const scopeLabel = curMember ? `${curMember.emoji} ${curMember.name}` : "晓组织全员";
    els.akatsukiSummary.textContent = `${scopeLabel}：共 ${list.length} 首音乐作品（独立排序，不计入 Hololive 总榜）`;

    if (list.length === 0) {
      els.akatsukiSongList.innerHTML = `<div class="empty-state">当前账号或筛选条件下暂无符合条件的公开音乐视频。</div>`;
      return;
    }

    els.akatsukiSongList.innerHTML = list
      .map((song, idx) => {
        const rank = idx + 1;
        const rankClass =
          rank === 1 ? "rank-num rank-1" : rank === 2 ? "rank-num rank-2" : rank === 3 ? "rank-num rank-3" : "rank-num";
        const ytUrl = `https://www.youtube.com/watch?v=${encodeURIComponent(song.id)}`;
        const thumbUrl = `https://i.ytimg.com/vi/${encodeURIComponent(song.id)}/mqdefault.jpg`;
        const dur = formatDuration(song.duration);
        const m = membersMap.get(song.memberId);
        const typeBadge =
          song.type === "original"
            ? `<span class="badge badge-original">原创</span>`
            : `<span class="badge badge-cover">翻唱</span>`;
        const mLabel = m ? `${m.emoji} ${m.name}` : song.memberName;
        const zhHtml = shouldDisplayZh(song, song._zhTitle)
          ? `<span class="song-zh-title">${escapeHtml(song._zhTitle)}</span>`
          : "";

        return `
          <article class="song-row">
            <div class="rank-col">
              <span class="${rankClass}">${rank}</span>
            </div>
            <a class="thumb-link" href="${ytUrl}" target="_blank" rel="noopener noreferrer">
              <img src="${thumbUrl}" alt="${escapeHtml(song.title)}" loading="lazy" />
              ${dur ? `<span class="duration-tag">${dur}</span>` : ""}
            </a>
            <div class="song-info">
              <div class="song-title-line">
                <a class="song-title" href="${ytUrl}" target="_blank" rel="noopener noreferrer">${escapeHtml(song.title)}</a>
                ${zhHtml}
              </div>
              <div class="meta-tags">
                <span class="badge badge-akatsuki">晓组织</span>
                ${typeBadge}
                <button type="button" class="member-chip" data-ak-member="${escapeHtml(song.memberId)}">${escapeHtml(mLabel)}</button>
                ${song.channel ? `<span class="badge badge-grad">${escapeHtml(song.channel)}</span>` : ""}
              </div>
            </div>
            <div class="views-col">
              <div class="views-main">${formatCompactViews(song.views)}</div>
              <div class="views-exact">${Number(song.views).toLocaleString("en-US")} 次播放</div>
              <div class="publish-date">${escapeHtml(song.publishDate || "日期未知")}</div>
            </div>
          </article>
        `;
      })
      .join("");
  }

  // 支持浏览器后退键的历史记录同步
  function syncUrlHash(usePush = false) {
    const params = new URLSearchParams();
    params.set("tab", state.tab);
    if (state.tab === "members" && state.selectedMemberId) {
      params.set("member", state.selectedMemberId);
      if (state.memberViewMode === "collab") {
        params.set("memberView", "collab");
      }
    }
    if (state.tab === "ktv" && state.ktvPerformer !== "ALL") {
      params.set("ktvPerformer", state.ktvPerformer);
    }
    if (state.tab === "akatsuki" && state.akatsukiMember !== "ALL") {
      params.set("akatsukiMember", state.akatsukiMember);
    }
    const nextHash = "#" + params.toString();
    if (window.location.hash !== nextHash) {
      if (usePush) {
        history.pushState(null, "", nextHash);
      } else {
        history.replaceState(null, "", nextHash);
      }
    }
  }

  function restoreFromHash() {
    const raw = window.location.hash.replace(/^#/, "");
    if (!raw) {
      state.tab = "all";
      state.selectedMemberId = null;
      state.memberViewMode = "solo";
      return;
    }
    const params = new URLSearchParams(raw);
    const tab = params.get("tab");
    if (["all", "original", "cover", "collab", "members", "ktv", "akatsuki"].includes(tab)) {
      state.tab = tab;
    } else {
      state.tab = "all";
    }
    const mid = params.get("member");
    if (mid && state.membersById.has(mid)) {
      state.tab = "members";
      state.selectedMemberId = mid;
      state.memberViewMode = params.get("memberView") === "collab" ? "collab" : "solo";
    } else {
      state.selectedMemberId = null;
      state.memberViewMode = "solo";
    }
    state.ktvPerformer = params.get("ktvPerformer") || "ALL";
    const akm = params.get("akatsukiMember");
    state.akatsukiMember = akm || "ALL";
  }

  function renderAll(opts = {}) {
    els.tabBtns.forEach((btn) => {
      const active = btn.dataset.tab === state.tab;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", String(active));
    });

    const isMembers = state.tab === "members";
    const isKtv = state.tab === "ktv";
    const isAkatsuki = state.tab === "akatsuki";
    els.rankingView.classList.toggle("hidden", isMembers || isKtv || isAkatsuki);
    els.membersView.classList.toggle("hidden", !isMembers);
    if (els.ktvView) els.ktvView.classList.toggle("hidden", !isKtv);
    els.akatsukiView.classList.toggle("hidden", !isAkatsuki);
    if (els.ruleBanner) {
      els.ruleBanner.classList.toggle("hidden", isKtv || isAkatsuki);
    }

    if (isMembers) {
      renderMembersView();
    } else if (isKtv) {
      renderKtvView();
    } else if (isAkatsuki) {
      renderAkatsukiView();
    } else {
      renderRankingView();
    }
    if (!opts.skipHash) {
      syncUrlHash(Boolean(opts.pushHistory));
    }
  }

  function openMember(mid, mode = "solo") {
    if (!state.membersById.has(mid)) return;
    state.tab = "members";
    state.selectedMemberId = mid;
    state.memberViewMode = mode === "collab" ? "collab" : "solo";
    state.memberSubtype = "all";
    state.memberSongSearch = "";
    state.memberSoloSort = "views_desc";
    state.memberCollabSubtype = "all";
    state.memberCollabSearch = "";
    state.memberCollabSort = "views_desc";
    els.memberSongSearch.value = "";
    els.memberSoloSort.value = "views_desc";
    els.memberCollabSearch.value = "";
    els.memberCollabSort.value = "views_desc";
    els.subTabs.forEach((b) => b.classList.toggle("active", b.dataset.subtype === "all"));
    els.collabSubTabs.forEach((b) => b.classList.toggle("active", b.dataset.collabSubtype === "all"));
    renderAll({ pushHistory: true });
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function populateQuickMemberSelect() {
    const byBranch = new Map();
    for (const m of state.data.members) {
      if (!byBranch.has(m.branch)) byBranch.set(m.branch, []);
      byBranch.get(m.branch).push(m);
    }
    let html = "";
    for (const [branch, list] of byBranch.entries()) {
      html += `<optgroup label="Hololive ${escapeHtml(branch)}">`;
      for (const m of list) {
        const label = m.zhName && m.zhName !== m.name ? `${m.emoji} ${m.zhName} (${m.name})` : `${m.emoji} ${m.name}`;
        html += `<option value="${escapeHtml(m.id)}">${escapeHtml(label)} · ${m.soloCount}首</option>`;
      }
      html += `</optgroup>`;
    }
    els.quickMemberSelect.innerHTML = html;
  }

  // 获取当前视图的歌曲池（供随机抽歌弹窗的“当前列表”范围使用）
  function getCurrentRandomPool() {
    if (state.randomScope === "all") {
      return state.data.songs || [];
    }
    if (state.tab === "members" && state.selectedMemberId) {
      const m = state.membersById.get(state.selectedMemberId);
      if (m) {
        if (state.memberViewMode === "collab") {
          const list = state.data.songs.filter(
            (s) =>
              s.isCollab &&
              (s.members || []).includes(m.id) &&
              (state.memberCollabSubtype === "all" || s.type === state.memberCollabSubtype) &&
              matchesMultiKeywords(s._searchKey || "", state.memberCollabSearch)
          );
          if (list.length > 0) return list;
        } else {
          const list = state.data.songs.filter(
            (s) =>
              !s.isCollab &&
              s.soloMember === m.id &&
              (state.memberSubtype === "all" || s.type === state.memberSubtype) &&
              matchesMultiKeywords(s._searchKey || "", state.memberSongSearch)
          );
          if (list.length > 0) return list;
        }
      }
    } else if (state.tab !== "members" && state.tab !== "akatsuki") {
      const list = getFilteredRankingSongs();
      if (list.length > 0) return list;
    }
    return state.data.songs || [];
  }

  function updateRandomScopeBtn() {
    if (!els.randomScopeBtn) return;
    els.randomScopeBtn.textContent = state.randomScope === "all" ? "范围：全库" : "范围：当前列表";
  }

  function openRandomSongModal() {
    if (!state.data || !state.data.songs || state.data.songs.length === 0) return;
    updateRandomScopeBtn();
    const pool = getCurrentRandomPool();
    if (pool.length === 0) return;

    let pick = pool[Math.floor(Math.random() * pool.length)];
    if (pool.length > 1 && pick.id === state.lastRandomSongId) {
      pick = pool[(pool.indexOf(pick) + 1 + Math.floor(Math.random() * (pool.length - 1))) % pool.length];
    }
    state.lastRandomSongId = pick.id;

    const ytUrl = `https://www.youtube.com/watch?v=${encodeURIComponent(pick.id)}`;
    const maxResUrl = `https://i.ytimg.com/vi/${encodeURIComponent(pick.id)}/maxresdefault.jpg`;
    const hqUrl = `https://i.ytimg.com/vi/${encodeURIComponent(pick.id)}/hqdefault.jpg`;

    els.randomCoverLink.href = ytUrl;
    els.randomCoverImg.onerror = () => {
      els.randomCoverImg.onerror = null;
      els.randomCoverImg.src = hqUrl;
    };
    els.randomCoverImg.src = maxResUrl;
    els.randomCoverImg.alt = pick.title;

    if (els.randomBackdropGlow) {
      els.randomBackdropGlow.style.backgroundImage = `url("${hqUrl}")`;
    }

    const dur = formatDuration(pick.duration);
    els.randomDurationTag.textContent = dur;
    els.randomDurationTag.classList.toggle("hidden", !dur);

    const typeBadge =
      pick.type === "original"
        ? `<span class="badge badge-original">原创</span>`
        : `<span class="badge badge-cover">翻唱</span>`;
    const collabBadge = pick.isCollab
      ? `<span class="badge badge-collab">合作作品</span>`
      : `<span class="badge badge-branch">个人作品</span>`;

    const memberIds = pick.members || [];
    let singersHtml = "";
    if (memberIds.length > 0) {
      singersHtml = memberIds
        .slice(0, 8)
        .map(
          (mid) =>
            `<button type="button" class="member-chip" data-open-member="${escapeHtml(mid)}" data-close-modal="1">${escapeHtml(
              formatMemberLabel(mid)
            )}</button>`
        )
        .join("");
      if (memberIds.length > 8) {
        singersHtml += `<span class="badge badge-grad">+${memberIds.length - 8} 人</span>`;
      }
    } else if (pick.channel) {
      singersHtml = `<span class="badge badge-grad">${escapeHtml(pick.channel)}</span>`;
    }

    els.randomBadges.innerHTML = `${typeBadge}${collabBadge}${singersHtml}`;
    els.randomSongTitle.textContent = pick.title;

    if (els.randomSongZh) {
      const showZh = shouldDisplayZh(pick, pick._zhTitle);
      els.randomSongZh.textContent = showZh ? `中文译名：${pick._zhTitle}` : "";
      els.randomSongZh.classList.toggle("hidden", !showZh);
    }

    els.randomSongMeta.innerHTML = `
      <span>播放量 <strong>${formatCompactViews(pick.views)}</strong>（${Number(pick.views).toLocaleString("en-US")} 次）</span>
      <span>发布日期：${escapeHtml(pick.publishDate || "日期未知")} · 频道：${escapeHtml(pick.channel || "--")}</span>
    `;

    els.randomSongModal.classList.remove("hidden");
    document.body.style.overflow = "hidden";

    els.randomModalCard.classList.remove("pop-anim");
    void els.randomModalCard.offsetWidth;
    els.randomModalCard.classList.add("pop-anim");
  }

  function closeRandomSongModal() {
    els.randomSongModal.classList.add("hidden");
    document.body.style.overflow = "";
  }

  function initTheme() {
    const saved = localStorage.getItem("holo_music_theme");
    const preferDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    const theme = saved || (preferDark ? "dark" : "light");
    document.documentElement.setAttribute("data-theme", theme);
    els.themeToggle.textContent = theme === "dark" ? "☀️" : "🌙";
    els.themeToggle.addEventListener("click", () => {
      const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      localStorage.setItem("holo_music_theme", next);
      els.themeToggle.textContent = next === "dark" ? "☀️" : "🌙";
    });
  }

  function bindEvents() {
    els.tabBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        state.tab = btn.dataset.tab;
        if (state.tab !== "members") {
          state.visibleCount = PAGE_SIZE;
        } else {
          state.selectedMemberId = null;
        }
        renderAll({ pushHistory: true });
      });
    });

    bindDebouncedSearch(els.songSearch, (val) => {
      state.search = val;
      state.visibleCount = PAGE_SIZE;
      renderRankingView();
      renderSearchDropdown(val);
    });

    els.songSearch.addEventListener("focus", () => {
      if (els.songSearch.value.trim()) {
        renderSearchDropdown(els.songSearch.value);
      }
    });

    els.songSearch.addEventListener("keydown", (e) => {
      if (!els.songSearchDropdown || els.songSearchDropdown.classList.contains("hidden")) return;
      const items = Array.from(els.songSearchDropdown.querySelectorAll(".suggest-item"));
      if (items.length === 0) return;

      if (e.key === "ArrowDown") {
        e.preventDefault();
        activeSuggestIndex = (activeSuggestIndex + 1) % items.length;
        items.forEach((el, idx) => el.classList.toggle("is-active", idx === activeSuggestIndex));
        items[activeSuggestIndex].scrollIntoView({ block: "nearest" });
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        activeSuggestIndex = (activeSuggestIndex - 1 + items.length) % items.length;
        items.forEach((el, idx) => el.classList.toggle("is-active", idx === activeSuggestIndex));
        items[activeSuggestIndex].scrollIntoView({ block: "nearest" });
      } else if (e.key === "Enter" && activeSuggestIndex >= 0) {
        e.preventDefault();
        items[activeSuggestIndex].click();
      } else if (e.key === "Escape") {
        closeSearchDropdown();
      }
    });

    if (els.songSearchDropdown) {
      els.songSearchDropdown.addEventListener("mousedown", (e) => {
        // 阻止点击下拉项时触发 input blur 导致点击失效
        e.preventDefault();
      });
      els.songSearchDropdown.addEventListener("click", (e) => {
        const qBtn = e.target.closest("[data-suggest-query]");
        if (qBtn) {
          applySuggestionQuery(qBtn.getAttribute("data-suggest-query") || "");
          return;
        }
        const mBtn = e.target.closest("[data-suggest-member]");
        if (mBtn) {
          closeSearchDropdown();
          openMember(mBtn.getAttribute("data-suggest-member"));
          return;
        }
        if (e.target.closest("a.suggest-item")) {
          closeSearchDropdown();
        }
      });
    }

    els.branchFilter.addEventListener("change", (e) => {
      state.branch = e.target.value;
      state.visibleCount = PAGE_SIZE;
      renderRankingView();
    });
    els.collabFilter.addEventListener("change", (e) => {
      state.collab = e.target.value;
      state.visibleCount = PAGE_SIZE;
      renderRankingView();
    });
    els.collabTypeFilter.addEventListener("change", (e) => {
      state.collabType = e.target.value;
      state.visibleCount = PAGE_SIZE;
      renderRankingView();
    });
    els.sortFilter.addEventListener("change", (e) => {
      state.sort = e.target.value;
      state.visibleCount = PAGE_SIZE;
      renderRankingView();
    });

    if (els.viewToggleList && els.viewToggleGrid) {
      els.viewToggleList.addEventListener("click", () => {
        state.viewMode = "list";
        localStorage.setItem("holo_music_view", "list");
        applyViewMode();
      });
      els.viewToggleGrid.addEventListener("click", () => {
        state.viewMode = "grid";
        localStorage.setItem("holo_music_view", "grid");
        applyViewMode();
      });
    }

    els.resetFiltersBtn.addEventListener("click", () => {
      state.search = "";
      state.branch = "ALL";
      state.collab = "ALL";
      state.collabType = "ALL";
      state.sort = "views_desc";
      state.visibleCount = PAGE_SIZE;
      els.songSearch.value = "";
      els.branchFilter.value = "ALL";
      els.collabFilter.value = "ALL";
      els.collabTypeFilter.value = "ALL";
      els.sortFilter.value = "views_desc";
      renderRankingView();
    });

    els.loadMoreBtn.addEventListener("click", () => {
      state.visibleCount += PAGE_SIZE;
      renderRankingView();
    });
    els.showAllBtn.addEventListener("click", () => {
      state.visibleCount = Number.MAX_SAFE_INTEGER;
      renderRankingView();
    });

    // 成员列表筛选
    bindDebouncedSearch(els.memberSearch, (val) => {
      state.memberSearch = val;
      renderMemberDirectory();
    });
    els.memberBranchFilter.addEventListener("change", (e) => {
      state.memberBranch = e.target.value;
      renderMemberDirectory();
    });
    els.memberStatusFilter.addEventListener("change", (e) => {
      state.memberStatus = e.target.value;
      renderMemberDirectory();
    });
    els.memberSortFilter.addEventListener("change", (e) => {
      state.memberSort = e.target.value;
      renderMemberDirectory();
    });

    // 成员详情控制
    els.backToMembersBtn.addEventListener("click", () => {
      state.selectedMemberId = null;
      state.memberViewMode = "solo";
      renderAll({ pushHistory: true });
    });
    els.backToMemberSoloBtn.addEventListener("click", () => {
      state.memberViewMode = "solo";
      renderMemberDetail();
      syncUrlHash(true);
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
    els.openMemberCollabPageBtn.addEventListener("click", () => {
      state.memberViewMode = "collab";
      state.memberCollabSubtype = "all";
      state.memberCollabSearch = "";
      state.memberCollabSort = "views_desc";
      els.memberCollabSearch.value = "";
      els.memberCollabSort.value = "views_desc";
      els.collabSubTabs.forEach((b) => b.classList.toggle("active", b.dataset.collabSubtype === "all"));
      renderMemberDetail();
      syncUrlHash(true);
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
    els.quickMemberSelect.addEventListener("change", (e) => {
      openMember(e.target.value, state.memberViewMode);
    });
    els.subTabs.forEach((btn) => {
      btn.addEventListener("click", () => {
        state.memberSubtype = btn.dataset.subtype;
        els.subTabs.forEach((b) => b.classList.toggle("active", b === btn));
        renderMemberDetail();
      });
    });
    bindDebouncedSearch(els.memberSongSearch, (val) => {
      state.memberSongSearch = val;
      renderMemberDetail();
    });
    els.memberSoloSort.addEventListener("change", (e) => {
      state.memberSoloSort = e.target.value;
      renderMemberDetail();
    });
    els.collabSubTabs.forEach((btn) => {
      btn.addEventListener("click", () => {
        state.memberCollabSubtype = btn.dataset.collabSubtype;
        els.collabSubTabs.forEach((b) => b.classList.toggle("active", b === btn));
        renderMemberDetail();
      });
    });
    bindDebouncedSearch(els.memberCollabSearch, (val) => {
      state.memberCollabSearch = val;
      renderMemberDetail();
    });
    els.memberCollabSort.addEventListener("change", (e) => {
      state.memberCollabSort = e.target.value;
      renderMemberDetail();
    });

    // KTV 字幕专区筛选控制
    bindDebouncedSearch(els.ktvSearch, (val) => {
      state.ktvSearch = val;
      renderKtvView();
    });
    if (els.ktvSortFilter) {
      els.ktvSortFilter.addEventListener("change", (e) => {
        state.ktvSort = e.target.value;
        renderKtvView();
      });
    }

    // 晓组织筛选控制
    bindDebouncedSearch(els.akatsukiSearch, (val) => {
      state.akatsukiSearch = val;
      renderAkatsukiView();
    });
    els.akatsukiTypeFilter.addEventListener("change", (e) => {
      state.akatsukiType = e.target.value;
      renderAkatsukiView();
    });
    els.akatsukiSortFilter.addEventListener("change", (e) => {
      state.akatsukiSort = e.target.value;
      renderAkatsukiView();
    });

    // 回到顶部悬浮按钮
    const updateBackToTop = () => {
      if (!els.backToTopBtn) return;
      els.backToTopBtn.classList.toggle("visible", window.scrollY > 300);
    };
    window.addEventListener("scroll", updateBackToTop, { passive: true });
    updateBackToTop();
    els.backToTopBtn.addEventListener("click", () => {
      window.scrollTo({ top: 0, behavior: "smooth" });
    });

    // 顶栏骰子随机抽歌弹窗控制
    els.randomDiceBtn.addEventListener("click", openRandomSongModal);
    els.rerollSongBtn.addEventListener("click", openRandomSongModal);
    els.closeRandomModalBtn.addEventListener("click", closeRandomSongModal);
    if (els.randomScopeBtn) {
      els.randomScopeBtn.addEventListener("click", () => {
        state.randomScope = state.randomScope === "all" ? "current" : "all";
        openRandomSongModal();
      });
    }
    window.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !els.randomSongModal.classList.contains("hidden")) {
        closeRandomSongModal();
      }
    });

    // 全局事件委托
    document.addEventListener("click", (e) => {
      if (!e.target.closest(".search-wrap")) {
        closeSearchDropdown();
      }
      if (e.target.closest("[data-close-modal]")) {
        closeRandomSongModal();
      }
      const ktvBtn = e.target.closest("[data-ktv-performer]");
      if (ktvBtn) {
        state.tab = "ktv";
        state.ktvPerformer = ktvBtn.getAttribute("data-ktv-performer") || "ALL";
        renderAll({ pushHistory: true });
        if (els.ktvVideoGrid && els.ktvVideoGrid.getBoundingClientRect().top > window.innerHeight - 260) {
          els.ktvSummary?.scrollIntoView({ behavior: "smooth", block: "start" });
        }
        return;
      }
      const akBtn = e.target.closest("[data-ak-member]");
      if (akBtn) {
        state.tab = "akatsuki";
        state.akatsukiMember = akBtn.getAttribute("data-ak-member") || "ALL";
        renderAll({ pushHistory: true });
        return;
      }
      const target = e.target.closest("[data-open-member]");
      if (target) {
        openMember(target.getAttribute("data-open-member"));
      }
    });

    window.addEventListener("hashchange", () => {
      restoreFromHash();
      renderAll({ skipHash: true });
    });
  }

  async function init() {
    initTheme();
    bindEvents();
    try {
      let data = window.__HOLO_MUSIC_DATA__ || null;
      if (!data) {
        const res = await fetch("data/songs.json", { cache: "no-cache" });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        data = await res.json();
      }
      state.data = data;
      state.membersById = new Map(data.members.map((m) => [m.id, m]));
      buildSearchIndexes(data);

      // 渲染顶栏统计
      const st = data.stats;
      els.statTotal.textContent = st.totalSongs.toLocaleString();
      els.statSoloCollab.textContent = `单人 ${st.soloSongs.toLocaleString()} · 合作 ${st.collabSongs.toLocaleString()}`;
      els.statOriginal.textContent = st.originalSongs.toLocaleString();
      els.statCover.textContent = st.coverSongs.toLocaleString();
      els.statViews.textContent = formatCompactViews(st.totalViews);
      els.statMembers.textContent = `覆盖 ${st.memberCount} 位成员`;

      els.tabCountAll.textContent = st.totalSongs.toLocaleString();
      els.tabCountOrig.textContent = st.originalSongs.toLocaleString();
      els.tabCountCover.textContent = st.coverSongs.toLocaleString();
      if (els.tabCountCollab) {
        els.tabCountCollab.textContent = st.collabSongs.toLocaleString();
      }
      els.tabCountMembers.textContent = st.memberCount.toLocaleString();
      if (els.tabCountKtv) {
        const ktvTotal = window.__HOLO_KTV_DATA__ && Array.isArray(window.__HOLO_KTV_DATA__.videos)
          ? window.__HOLO_KTV_DATA__.videos.length
          : 0;
        els.tabCountKtv.textContent = ktvTotal.toLocaleString();
      }
      if (els.tabCountAkatsuki) {
        const akTotal = data.akatsuki && data.akatsuki.stats ? data.akatsuki.stats.totalSongs : 0;
        els.tabCountAkatsuki.textContent = akTotal.toLocaleString();
      }

      const updatedDate = new Date(data.updatedAt);
      const formattedTime = Number.isNaN(updatedDate.getTime())
        ? data.updatedAt
        : updatedDate.toLocaleString("zh-CN", { hour12: false });
      els.updatedBadge.textContent = `更新于 ${formattedTime}`;
      els.footerMeta.textContent = `全库有效音乐视频 ${st.totalSongs.toLocaleString()} 首（跳过私密/失效视频 ${st.skippedUnavailable} 个）`;

      populateQuickMemberSelect();
      restoreFromHash();
      renderAll({ skipHash: false, pushHistory: false });
    } catch (err) {
      els.rankingSummary.textContent = `数据加载失败：${err.message}`;
      els.songList.innerHTML = `<div class="empty-state">无法加载 <code>data/songs.json</code>。如果你是在本地直接双击打开 HTML，请使用本地 HTTP 服务器预览（例如在项目根目录运行 <code>python -m http.server 8000</code> 后访问 <code>http://localhost:8000</code>）。</div>`;
    }
  }

  init();
})();
