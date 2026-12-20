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
    ktvStatus: "ALL", // ALL | exact | other | missing
    minViews: 0,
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
    memberSoloKtv: "ALL",
    memberSoloSort: "views_desc",
    memberCollabSubtype: "all",
    memberCollabSearch: "",
    memberCollabKtv: "ALL",
    memberCollabSort: "views_desc",

    // 筛选抽屉 / 折叠态（二级功能按需展开）
    filterDrawerOpen: false,
    memberBioOpen: false,
    ktvFilterPinned: false,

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
    brandLogoImg: document.getElementById("brandLogoImg"),
    updatedBadge: document.getElementById("updatedBadge"),
    updatedBadgeText: document.getElementById("updatedBadgeText"),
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
    mainTabsNav: document.getElementById("mainTabsNav"),
    mainTabIndicator: document.getElementById("mainTabIndicator"),
    ruleBanner: document.getElementById("ruleBanner"),
    rankingView: document.getElementById("rankingView"),
    membersView: document.getElementById("membersView"),
    ktvView: document.getElementById("ktvView"),
    ktvCoverageStrip: document.getElementById("ktvCoverageStrip"),
    ktvStatsMeta: document.getElementById("ktvStatsMeta"),
    ktvPerformerFilter: document.getElementById("ktvPerformerFilter"),
    ktvPerformerChips: document.getElementById("ktvPerformerChips"),
    ktvUnitChips: document.getElementById("ktvUnitChips"),
    toggleKtvPinBtn: document.getElementById("toggleKtvPinBtn"),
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
    toggleFilterDrawerBtn: document.getElementById("toggleFilterDrawerBtn"),
    activeFilterCount: document.getElementById("activeFilterCount"),
    rankingFilterDrawer: document.getElementById("rankingFilterDrawer"),
    rankingStatusBar: document.getElementById("rankingStatusBar"),
    exportMdBtn: document.getElementById("exportMdBtn"),
    exportCsvBtn: document.getElementById("exportCsvBtn"),
    quickResetBtn: document.getElementById("quickResetBtn"),
    branchFilter: document.getElementById("branchFilter"),
    collabFilter: document.getElementById("collabFilter"),
    collabTypeFilter: document.getElementById("collabTypeFilter"),
    ktvStatusFilter: document.getElementById("ktvStatusFilter"),
    minViewsFilter: document.getElementById("minViewsFilter"),
    ktvPopover: document.getElementById("ktvPopover"),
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
    memberModeBar: document.getElementById("memberModeBar"),
    memberModeIndicator: document.getElementById("memberModeIndicator"),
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
    memberSoloKtvFilter: document.getElementById("memberSoloKtvFilter"),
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
    memberCollabKtvFilter: document.getElementById("memberCollabKtvFilter"),
    memberCollabSort: document.getElementById("memberCollabSort"),
    memberCollabCountHint: document.getElementById("memberCollabCountHint"),
    memberCollabList: document.getElementById("memberCollabList"),
    footerMeta: document.getElementById("footerMeta"),
  };

  // 通用矢量图标（离线可用，替代冗余文字与不稳定系统 Emoji）
  const ICONS = {
    play: '<svg class="ui-ico" viewBox="0 0 14 14" width="11" height="11" fill="currentColor" aria-hidden="true"><polygon points="3,2 12,7 3,12"/></svg>',
    playOverlay: '<svg viewBox="0 0 24 24" width="24" height="24" fill="currentColor" aria-hidden="true"><polygon points="7,4 21,12 7,20"/></svg>',
    calendar: '<svg class="ui-ico" viewBox="0 0 16 16" width="12" height="12" fill="none" aria-hidden="true"><rect x="2.2" y="3.2" width="11.6" height="10.4" rx="1.6" stroke="currentColor" stroke-width="1.4"/><path d="M5.2 1.8v2.6M10.8 1.8v2.6M2.2 6.8h11.6" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg>',
    original: '<svg class="ui-ico" viewBox="0 0 14 14" width="11" height="11" fill="currentColor" aria-hidden="true"><path d="M7 1.2L8.55 5.45L12.8 7L8.55 8.55L7 12.8L5.45 8.55L1.2 7L5.45 5.45L7 1.2Z"/></svg>',
    cover: '<svg class="ui-ico" viewBox="0 0 14 14" width="11" height="11" fill="none" aria-hidden="true"><path d="M5.2 10.6V3.5l6-1.2v6.9" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/><circle cx="3.8" cy="10.8" r="1.6" fill="currentColor"/><circle cx="9.8" cy="9.4" r="1.6" fill="currentColor"/></svg>',
    collab: '<svg class="ui-ico" viewBox="0 0 18 14" width="13" height="11" fill="none" aria-hidden="true"><circle cx="6.2" cy="4.4" r="2.2" stroke="currentColor" stroke-width="1.5"/><circle cx="12.2" cy="4.8" r="1.9" stroke="currentColor" stroke-width="1.5"/><path d="M2.2 12.2c.5-2.1 1.9-3.1 4-3.1s3.5 1 4 3.1M10.8 9.4c1.9.1 3.3 1 3.8 2.8" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>',
    music: '<svg class="ui-ico" viewBox="0 0 16 16" width="14" height="14" fill="none" aria-hidden="true"><path d="M6 12.2V3.8l7-1.4v8.2" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/><circle cx="4.3" cy="12.2" r="1.8" stroke="currentColor" stroke-width="1.5"/><circle cx="11.3" cy="10.6" r="1.8" stroke="currentColor" stroke-width="1.5"/></svg>',
    info: '<svg class="ui-ico" viewBox="0 0 16 16" width="14" height="14" fill="none" aria-hidden="true"><circle cx="8" cy="8" r="6" stroke="currentColor" stroke-width="1.5"/><path d="M8 7.2v3.6M8 5h.01" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>',
    search: '<svg class="ui-ico" viewBox="0 0 16 16" width="14" height="14" fill="none" aria-hidden="true"><circle cx="7.2" cy="7.2" r="4.8" stroke="currentColor" stroke-width="1.5"/><path d="M11 11l3 3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>',
    external: '<svg class="ui-ico" viewBox="0 0 14 14" width="12" height="12" fill="none" aria-hidden="true"><path d="M5.5 3H3a1 1 0 0 0-1 1v7a1 1 0 0 0 1 1h7a1 1 0 0 0 1-1V8.5M8 2h4v4M12 2L6.5 7.5" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  };

  function padRank(rank) {
    return rank < 10 ? `0${rank}` : String(rank);
  }

  function getRowPenlightAttrs(song) {
    const ids = song.members || [];
    if (song.isCollab) {
      if (ids.length === 2) {
        const c1 = getMemberColor(ids[0]) || "var(--collab)";
        const c2 = getMemberColor(ids[1]) || "var(--accent)";
        return {
          cls: "is-collab is-duo",
          style: ` style="--row-color:${escapeHtml(c1)};--row-color-2:${escapeHtml(c2)}"`,
        };
      }
      return {
        cls: "is-collab",
        style: ` style="--row-color:var(--collab)"`,
      };
    }
    const primaryId = song.soloMember || ids[0];
    const c = primaryId ? getMemberColor(primaryId) : "";
    return {
      cls: "",
      style: c ? ` style="--row-color:${escapeHtml(c)}"` : "",
    };
  }

  function syncSlidingIndicator(navEl, indicatorEl, activeBtn, instant = false) {
    if (!navEl || !indicatorEl || !activeBtn) return;
    const inset = 6;
    const left = activeBtn.offsetLeft + inset;
    const width = Math.max(12, activeBtn.offsetWidth - inset * 2);
    if (instant) {
      indicatorEl.style.transition = "none";
    }
    indicatorEl.style.width = `${width}px`;
    indicatorEl.style.transform = `translateX(${left}px)`;
    indicatorEl.style.opacity = "1";
    if (instant) {
      void indicatorEl.offsetWidth;
      indicatorEl.style.transition = "";
    }
  }

  function syncFilterDrawerUI() {
    if (!els.rankingFilterDrawer || !els.toggleFilterDrawerBtn) return;
    els.rankingFilterDrawer.classList.toggle("is-open", state.filterDrawerOpen);
    els.rankingFilterDrawer.setAttribute("aria-hidden", String(!state.filterDrawerOpen));
    els.toggleFilterDrawerBtn.setAttribute("aria-expanded", String(state.filterDrawerOpen));
    els.toggleFilterDrawerBtn.classList.toggle("is-active", state.filterDrawerOpen);
  }

  function setPageStageAccent(color) {
    if (color) {
      document.documentElement.style.setProperty("--stage-accent", color);
      document.documentElement.setAttribute("data-stage-custom", "1");
    } else {
      document.documentElement.style.removeProperty("--stage-accent");
      document.documentElement.removeAttribute("data-stage-custom");
    }
  }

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

  function getAvatarStore() {
    return window.__HOLO_AVATARS__ || {};
  }

  function getMemberAvatarUrl(mid) {
    const store = getAvatarStore();
    return (store.members && store.members[mid]) || "";
  }

  function getAkatsukiAvatarUrl(aid) {
    const store = getAvatarStore();
    return (store.akatsuki && store.akatsuki[aid]) || "";
  }

  function getUnitLogoUrl(unitName) {
    const store = getAvatarStore();
    return (store.units && store.units[unitName]) || "";
  }

  function getMonogram(label) {
    const s = String(label || "").trim();
    if (!s) return "H";
    return Array.from(s)[0].toUpperCase();
  }

  function renderAvatarBadge(url, label, color, cls = "") {
    const mono = escapeHtml(getMonogram(label));
    const styleAttr = color ? ` style="--av-color:${escapeHtml(color)}"` : "";
    const imgHtml = url
      ? `<img src="${escapeHtml(url)}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()" />`
      : "";
    return `<span class="av-frame ${cls}"${styleAttr} aria-hidden="true"><span class="av-fallback">${mono}</span>${imgHtml}</span>`;
  }

  function renderUnitVisual(unitName) {
    const logoUrl = getUnitLogoUrl(unitName);
    if (logoUrl) {
      return renderAvatarBadge(logoUrl, unitName, "", "av-unit-logo");
    }
    const store = getAvatarStore();
    const memberIds = (store.unitMembers && store.unitMembers[unitName]) || [];
    const urls = memberIds
      .slice(0, 3)
      .map((mid) => ({
        url: getMemberAvatarUrl(mid),
        m: state.membersById.get(mid),
        color: getMemberColor(mid),
      }))
      .filter((x) => x.url || x.m);
    if (urls.length > 0) {
      const imgs = urls
        .map((x) =>
          renderAvatarBadge(
            x.url,
            x.m ? x.m.zhName || x.m.name : unitName,
            x.color,
            "av-stack-item"
          )
        )
        .join("");
      return `<span class="av-stack" aria-hidden="true">${imgs}</span>`;
    }
    return "";
  }

  function formatMemberLabel(mid) {
    const m = state.membersById.get(mid);
    if (!m) return mid;
    return m.zhName || m.name;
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
        <span class="suggest-icon" aria-hidden="true">${ICONS.search}</span>
        <span class="suggest-text">
          <span class="suggest-main">搜索“${escapeHtml(q)}”</span>
        </span>
      </button>
    `);

    // 2. 热门直达歌曲（最多 2 首）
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
      const subText = singers || s.channel || "Hololive";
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
      const displayName = m.zhName && m.zhName !== m.name ? `${m.zhName} (${m.name})` : m.name;
      itemsHtml.push(`
        <button type="button" class="suggest-item" role="option" data-suggest-member="${escapeHtml(m.id)}">
          ${renderAvatarBadge(getMemberAvatarUrl(m.id), m.zhName || m.name, color, "av-suggest")}
          <span class="suggest-text">
            <span class="suggest-main">${highlightMatch(displayName, q)}</span>
            <span class="suggest-sub">${escapeHtml(m.gen)} / 单人 ${m.soloCount} 首</span>
          </span>
          <span class="suggest-tag">个人榜</span>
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
            <span class="suggest-icon" aria-hidden="true">${ICONS.search}</span>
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

  let _ktvVideoMap = null;
  function getKtvVideoMap() {
    if (_ktvVideoMap) return _ktvVideoMap;
    _ktvVideoMap = new Map();
    const videos = (window.__HOLO_KTV_DATA__ && window.__HOLO_KTV_DATA__.videos) || [];
    for (const v of videos) {
      if (v && v.bvid) _ktvVideoMap.set(v.bvid, v);
    }
    return _ktvVideoMap;
  }

  function getSongKtvInfo(songId) {
    const cov = window.__HOLO_KTV_COVERAGE__;
    const entry = cov && cov.bySong && cov.bySong[songId];
    if (!entry) return { status: "missing", exact: [], other: [] };
    const exact = Array.isArray(entry.exact) ? entry.exact : [];
    const other = Array.isArray(entry.other) ? entry.other : [];
    if (exact.length > 0) return { status: "exact", exact, other };
    if (other.length > 0) return { status: "other", exact, other };
    return { status: "missing", exact: [], other: [] };
  }

  function renderSongKtvBadge(song) {
    const info = getSongKtvInfo(song.id);
    if (info.status === "missing") return "";
    const map = getKtvVideoMap();
    if (info.status === "exact") {
      if (info.exact.length === 1 && info.other.length === 0) {
        const v = map.get(info.exact[0]);
        const url = (v && v.url) || `https://www.bilibili.com/video/${encodeURIComponent(info.exact[0])}/`;
        const tip = v && v.title ? `KTV 字幕：${v.title}` : "打开 B 站 KTV 字幕";
        return `<a class="badge badge-ktv-exact" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(tip)}">KTV</a>`;
      }
      return `<button type="button" class="badge badge-ktv-exact" data-ktv-pop="${escapeHtml(song.id)}" title="查看关联的 KTV 字幕视频">KTV ${info.exact.length}</button>`;
    }
    return `<button type="button" class="badge badge-ktv-other" data-ktv-pop="${escapeHtml(song.id)}" title="暂无同演唱者版本，点击查看同曲其他版本">他版 KTV</button>`;
  }

  function closeKtvPopover() {
    if (!els.ktvPopover) return;
    els.ktvPopover.classList.add("hidden");
    els.ktvPopover.innerHTML = "";
  }

  function openKtvPopover(songId, anchorEl) {
    if (!els.ktvPopover || !anchorEl) return;
    const info = getSongKtvInfo(songId);
    if (info.status === "missing") return;
    const map = getKtvVideoMap();
    const renderItems = (bvids, tag, cls) =>
      bvids
        .map((bvid) => {
          const v = map.get(bvid) || { bvid, title: bvid, url: `https://www.bilibili.com/video/${encodeURIComponent(bvid)}/` };
          const url = v.url || `https://www.bilibili.com/video/${encodeURIComponent(bvid)}/`;
          const metaParts = [];
          if (v.views) metaParts.push(`${formatCompactViews(v.views)}播放`);
          if (v.publishDate) metaParts.push(v.publishDate);
          const singers = (v.singerIds || [])
            .map((mid) => {
              const m = state.membersById.get(mid);
              return m ? m.zhName || m.name : mid;
            })
            .slice(0, 3)
            .join(" / ");
          return `
            <a class="ktv-pop-item" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">
              <div class="ktv-pop-top">
                <span class="badge ${cls}">${tag}</span>
                ${singers ? `<span class="ktv-pop-singer">${escapeHtml(singers)}</span>` : ""}
                <span class="ktv-pop-meta">${escapeHtml(metaParts.join(" "))}</span>
              </div>
              <div class="ktv-pop-title">${escapeHtml(v.title || bvid)}</div>
            </a>
          `;
        })
        .join("");

    const parts = [];
    if (info.exact.length > 0) parts.push(renderItems(info.exact, "同版", "badge-ktv-exact"));
    if (info.other.length > 0) parts.push(renderItems(info.other, "他版", "badge-ktv-other"));

    els.ktvPopover.innerHTML = `
      <div class="ktv-pop-head">
        <span>KTV 字幕</span>
        <button type="button" class="ktv-pop-close" data-ktv-pop-close="1" aria-label="关闭">×</button>
      </div>
      <div class="ktv-pop-list">${parts.join("")}</div>
    `;
    els.ktvPopover.classList.remove("hidden");

    const rect = anchorEl.getBoundingClientRect();
    const popW = Math.min(360, window.innerWidth - 24);
    els.ktvPopover.style.width = `${popW}px`;
    const left = Math.max(12, Math.min(rect.left, window.innerWidth - popW - 12));
    const spaceBelow = window.innerHeight - rect.bottom - 16;
    const popH = els.ktvPopover.offsetHeight || 160;
    const top = spaceBelow >= Math.min(popH, 220) || rect.top < popH + 16
      ? rect.bottom + 8
      : Math.max(12, rect.top - popH - 8);
    els.ktvPopover.style.left = `${left}px`;
    els.ktvPopover.style.top = `${top}px`;
  }

  function exportFilteredSongs(format) {
    const list = getFilteredRankingSongs();
    if (list.length === 0) return;

    if (format === "md") {
      const ktvLabelMap = { ALL: "全部", exact: "已有同版 KTV", other: "仅有他版 KTV", missing: "未做 KTV" };
      const minViewsLabel = state.minViews > 0
        ? (state.minViews >= 1e6 && state.minViews % 1e6 === 0 ? `${state.minViews / 1e6}M+` : `${formatCompactViews(state.minViews)}+`)
        : "";
      const lines = [
        `# hololive 音乐库筛选歌单（${list.length} 首）`,
        "",
        `筛选：${ktvLabelMap[state.ktvStatus] || "全部"}${minViewsLabel ? ` / ${minViewsLabel}` : ""}`,
        "",
        "| # | 播放量 | 类型 | 状态 | 歌名 | 演唱者 | 链接 |",
        "| ---: | ---: | --- | --- | --- | --- | --- |",
      ];
      list.slice(0, 500).forEach((s, idx) => {
        const ktvSt = getSongKtvInfo(s.id).status;
        const stLabel = ktvSt === "exact" ? "已有同版" : ktvSt === "other" ? "仅有他版" : "未做 KTV";
        const kind = s.type === "original" ? "原创" : "翻唱";
        const singers = (s.members || []).map((mid) => {
          const m = state.membersById.get(mid);
          return m ? m.zhName || m.name : mid;
        }).slice(0, 4).join(" / ");
        const safeTitle = String(s.title || "").replace(/\|/g, "\\|");
        lines.push(`| ${idx + 1} | ${Number(s.views).toLocaleString("en-US")} | ${kind} | ${stLabel} | ${safeTitle} | ${singers} | https://youtu.be/${s.id} |`);
      });
      const text = lines.join("\n");
      const markDone = () => {
        if (!els.exportMdBtn) return;
        const orig = els.exportMdBtn.textContent;
        els.exportMdBtn.textContent = "已复制";
        setTimeout(() => { if (els.exportMdBtn) els.exportMdBtn.textContent = orig; }, 1600);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(markDone).catch(() => fallbackCopy(text, markDone));
      } else {
        fallbackCopy(text, markDone);
      }
      return;
    }

    const csvCell = (val) => `"${String(val ?? "").replace(/"/g, '""')}"`;
    const rows = [["名次", "播放量", "类型", "合作", "KTV状态", "歌名", "中文译名", "演唱者", "发布日期", "YouTube链接"].map(csvCell).join(",")];
    list.forEach((s, idx) => {
      const ktvSt = getSongKtvInfo(s.id).status;
      const stLabel = ktvSt === "exact" ? "已有同版" : ktvSt === "other" ? "仅有他版" : "未做 KTV";
      const singers = (s.members || []).map((mid) => {
        const m = state.membersById.get(mid);
        return m ? m.zhName || m.name : mid;
      }).join(" / ");
      rows.push([
        idx + 1,
        s.views || 0,
        s.type === "original" ? "原创" : "翻唱",
        s.isCollab ? "合作" : "单人",
        stLabel,
        s.title || "",
        s._zhTitle || "",
        singers,
        s.publishDate || "",
        `https://www.youtube.com/watch?v=${s.id}`,
      ].map(csvCell).join(","));
    });
    const blob = new Blob(["\uFEFF" + rows.join("\r\n")], { type: "text/csv;charset=utf-8;" });
    const a = document.createElement("a");
    const url = URL.createObjectURL(blob);
    a.href = url;
    a.download = `hololive-songs-${state.ktvStatus === "ALL" ? "filtered" : state.ktvStatus}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function fallbackCopy(text, done) {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); } catch (_) {}
    ta.remove();
    done();
  }

  function renderKtvCoverageStrip() {
    if (!els.ktvCoverageStrip) return;
    const cov = window.__HOLO_KTV_COVERAGE__;
    const tiers = cov && cov.summary && cov.summary.tiers;
    if (!tiers) {
      els.ktvCoverageStrip.classList.add("hidden");
      return;
    }
    const defs = [
      { key: "all", label: "全库", minViews: 0 },
      { key: "30m", label: "30M+", minViews: 30000000 },
      { key: "10m", label: "10M+", minViews: 10000000 },
      { key: "5m", label: "5M+", minViews: 5000000 },
      { key: "1m", label: "1M+", minViews: 1000000 },
    ];
    const cells = defs.map((d) => {
      const t = tiers[d.key] || { total: 0, exact: 0, other: 0, missing: 0 };
      const exactPct = t.total ? (t.exact / t.total) * 100 : 0;
      const otherPct = t.total ? (t.other / t.total) * 100 : 0;
      return `
        <button type="button" class="ktv-tier-cell" data-open-gap-min="${d.minViews}" title="查看 ${d.label} 档位未做同版 KTV 的曲目（待补 ${t.missing} 首）">
          <div class="ktv-tier-head">
            <span class="ktv-tier-label">${d.label}</span>
            <span class="ktv-tier-pct">${exactPct.toFixed(1)}%</span>
          </div>
          <div class="ktv-tier-bar" aria-hidden="true">
            <i class="bar-exact" style="width:${exactPct.toFixed(2)}%"></i>
            <i class="bar-other" style="width:${otherPct.toFixed(2)}%"></i>
          </div>
          <div class="ktv-tier-nums">
            <span>同版 <strong>${t.exact}</strong>/${t.total}</span>
            <span>缺口 <strong>${t.missing}</strong></span>
          </div>
        </button>
      `;
    });
    els.ktvCoverageStrip.innerHTML = `
      <div class="ktv-cov-top">
        <span class="ktv-cov-title">曲库字幕覆盖</span>
        <div class="ktv-cov-legend">
          <span><i class="dot-exact"></i>同版</span>
          <span><i class="dot-other"></i>他版</span>
          <button type="button" class="ktv-gap-jump" data-open-gap-min="10000000">查看 10M+ 缺口</button>
        </div>
      </div>
      <div class="ktv-tier-grid">${cells.join("")}</div>
    `;
    els.ktvCoverageStrip.classList.remove("hidden");
  }

  function renderSongRow(song, rank, opts = {}) {
    const rankClass =
      rank === 1 ? "rank-num rank-1" : rank === 2 ? "rank-num rank-2" : rank === 3 ? "rank-num rank-3" : "rank-num";
    const rowRankCls = rank <= 3 ? `is-top-${rank}` : "";
    const ytUrl = `https://www.youtube.com/watch?v=${encodeURIComponent(song.id)}`;
    const thumbUrl = `https://i.ytimg.com/vi/${encodeURIComponent(song.id)}/mqdefault.jpg`;
    const dur = formatDuration(song.duration);
    const penlight = getRowPenlightAttrs(song);

    const typeBadge =
      song.type === "original"
        ? `<span class="badge badge-original">原创</span>`
        : `<span class="badge badge-cover">翻唱</span>`;

    const collabBadge = song.isCollab
      ? `<span class="badge badge-collab-ico" title="合作作品" aria-label="合作作品">${ICONS.collab}</span>`
      : "";

    let membersHtml = "";
    const rawMemberIds = song.members || [];
    const memberIds = opts.hideSelfMemberId
      ? rawMemberIds.filter((mid) => mid !== opts.hideSelfMemberId)
      : rawMemberIds;

    if (memberIds.length > 0) {
      const maxChips = 4;
      const showIds = memberIds.slice(0, maxChips);
      membersHtml = showIds
        .map((mid) => {
          const m = state.membersById.get(mid);
          const name = m ? (m.zhName || m.name) : mid;
          const c = getMemberColor(mid);
          const styleAttr = c ? ` style="--chip-color:${escapeHtml(c)}"` : "";
          const avHtml = renderAvatarBadge(getMemberAvatarUrl(mid), name, c, "av-chip");
          return `<button type="button" class="member-chip" data-open-member="${escapeHtml(mid)}"${styleAttr}>${avHtml}<span>${escapeHtml(name)}</span></button>`;
        })
        .join("");
      if (memberIds.length > maxChips) {
        membersHtml += `<span class="badge badge-more" title="共 ${memberIds.length} 位成员参与">+${memberIds.length - maxChips}</span>`;
      }
    } else if (!opts.hideSelfMemberId && song.channel) {
      membersHtml = `<span class="badge badge-more">${escapeHtml(song.channel)}</span>`;
    }

    const ktvBadge = opts.hideKtvBadge ? "" : renderSongKtvBadge(song);

    const zhHtml = shouldDisplayZh(song, song._zhTitle)
      ? `<div class="song-zh-line">${escapeHtml(song._zhTitle)}</div>`
      : "";
    const exactViewsText = `${Number(song.views).toLocaleString("en-US")} 次播放`;

    return `
      <article class="song-row ${penlight.cls} ${rowRankCls}"${penlight.style}>
        <div class="rank-col">
          <span class="${rankClass}">${opts.hideRank ? "—" : padRank(rank)}</span>
        </div>
        <a class="thumb-link" href="${ytUrl}" target="_blank" rel="noopener noreferrer" aria-label="在 YouTube 打开 ${escapeHtml(song.title)}">
          <img src="${thumbUrl}" alt="${escapeHtml(song.title)}" loading="lazy" />
          <span class="thumb-play" aria-hidden="true">${ICONS.playOverlay}</span>
          ${dur ? `<span class="duration-tag">${dur}</span>` : ""}
        </a>
        <div class="song-info">
          <a class="song-title" href="${ytUrl}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(song.title)}">${escapeHtml(song.title)}</a>
          ${zhHtml}
          <div class="meta-tags">
            ${typeBadge}
            ${collabBadge}
            ${ktvBadge}
            ${membersHtml}
          </div>
        </div>
        <div class="views-col" title="${escapeHtml(exactViewsText)}">
          <div class="views-main">${ICONS.play}<span>${formatCompactViews(song.views)}</span></div>
          ${song.publishDate ? `<div class="publish-date">${ICONS.calendar}<span>${escapeHtml(song.publishDate)}</span></div>` : ""}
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
      if (state.ktvStatus !== "ALL") {
        if (getSongKtvInfo(s.id).status !== state.ktvStatus) return false;
      }
      if (state.minViews > 0 && (Number(s.views) || 0) < state.minViews) return false;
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

    const secondaryFilterCount =
      (state.branch !== "ALL" ? 1 : 0) +
      (!isCollabTab && state.collab !== "ALL" ? 1 : 0) +
      (isCollabTab && state.collabType !== "ALL" ? 1 : 0) +
      (state.ktvStatus !== "ALL" ? 1 : 0) +
      (state.minViews > 0 ? 1 : 0);

    const hasActiveFilter =
      state.search.trim() !== "" ||
      secondaryFilterCount > 0 ||
      state.sort !== "views_desc";

    els.resetFiltersBtn.classList.toggle("hidden", !hasActiveFilter);
    if (els.activeFilterCount) {
      els.activeFilterCount.textContent = String(secondaryFilterCount);
      els.activeFilterCount.classList.toggle("hidden", secondaryFilterCount === 0);
    }
    if (els.toggleFilterDrawerBtn) {
      els.toggleFilterDrawerBtn.classList.toggle("has-filters", secondaryFilterCount > 0);
    }
    if (els.rankingStatusBar) {
      els.rankingStatusBar.classList.toggle("hidden", !hasActiveFilter);
    }

    els.rankingSummary.textContent = `找到 ${total.toLocaleString()} 首`;

    if (slice.length === 0) {
      els.songList.innerHTML = `<div class="empty-state">没找到相关歌曲</div>`;
      els.paginationBar.classList.add("hidden");
      return;
    }

    els.songList.innerHTML = slice.map((song, idx) => renderSongRow(song, idx + 1)).join("");

    const remaining = total - slice.length;
    if (remaining > 0) {
      els.paginationBar.classList.remove("hidden");
      const nextBatch = Math.min(PAGE_SIZE, remaining);
      els.loadMoreBtn.textContent = `再看 ${nextBatch} 首`;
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
              ${renderAvatarBadge(getMemberAvatarUrl(m.id), primary, color, "av-card")}
              <div class="member-names">
                <div class="member-primary-name">${escapeHtml(primary)}</div>
                <div class="member-secondary-name">${escapeHtml(secondary)}</div>
              </div>
            </div>
            <div class="member-card-meta">
              <span class="badge badge-branch">${escapeHtml(m.gen)}</span>
              ${statusBadge}
              ${getMemberArchivedSongs(m.id).length > 0 ? `<span class="badge badge-bili">补档 ${getMemberArchivedSongs(m.id).length}</span>` : ""}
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
      setPageStageAccent("");
      renderMembersView();
      return;
    }

    els.quickMemberSelect.value = m.id;

    const primaryName = m.zhName || m.name;
    const secondaryName = m.zhName && m.zhName !== m.name ? m.name : "";
    const statusBadge =
      m.status === "graduated" ? `<span class="badge badge-grad">已毕业</span>` : "";
    const profileInfo = getMemberProfile(m.id);
    const memberColor = (profileInfo && profileInfo.color) || "";
    setPageStageAccent(memberColor);
    if (memberColor) {
      els.memberDetail.style.setProperty("--member-color", memberColor);
      els.memberProfileCard.style.setProperty("--member-color", memberColor);
    } else {
      els.memberDetail.style.removeProperty("--member-color");
      els.memberProfileCard.style.removeProperty("--member-color");
    }

    const bioToggleBtnHtml = profileInfo
      ? `<button id="toggleMemberBioBtn" class="bio-toggle-btn ${state.memberBioOpen ? "is-open" : ""}" type="button" aria-expanded="${String(state.memberBioOpen)}" aria-controls="memberBioDrawer" title="成员简介">${ICONS.info}<span>简介</span></button>`
      : "";

    const bioDrawerHtml = profileInfo
      ? `
        <div id="memberBioDrawer" class="collapse-drawer member-bio-drawer ${state.memberBioOpen ? "is-open" : ""}" aria-hidden="${String(!state.memberBioOpen)}">
          <div class="collapse-inner">
            <div class="profile-editorial">
              <p class="profile-greeting">${escapeHtml(profileInfo.greeting)}</p>
              <p class="profile-style-line">${ICONS.music}<span>${escapeHtml(profileInfo.musicStyle)}</span></p>
            </div>
          </div>
        </div>
      `
      : "";

    const soloAllForKtv = state.data.songs.filter((s) => !s.isCollab && s.soloMember === m.id);
    const soloExactKtv = soloAllForKtv.filter((s) => getSongKtvInfo(s.id).status === "exact").length;
    const soloKtvMetricHtml = soloAllForKtv.length > 0 && window.__HOLO_KTV_COVERAGE__
      ? `
        <div class="profile-metric">
          <strong>${soloExactKtv} / ${soloAllForKtv.length}</strong>
          <span>KTV 同版</span>
        </div>
      `
      : "";

    els.memberProfileCard.innerHTML = `
      <div class="profile-stage-body">
        <div class="profile-identity">
          <div class="profile-head-row">
            ${renderAvatarBadge(getMemberAvatarUrl(m.id), primaryName, memberColor, "av-profile")}
            <div class="profile-titles">
              <div class="profile-name-line">
                <h2>${escapeHtml(primaryName)}</h2>
                ${secondaryName ? `<span class="profile-en-name">${escapeHtml(secondaryName)}</span>` : ""}
                ${bioToggleBtnHtml}
              </div>
              <div class="profile-meta-chips">
                <span class="profile-tag">${escapeHtml(m.gen)}</span>
                <span class="profile-tag">${escapeHtml(m.branch)}</span>
                <span class="profile-date">${ICONS.calendar}<span>${escapeHtml(cleanDebut(m.debut))}</span></span>
                ${statusBadge}
              </div>
            </div>
          </div>
          ${bioDrawerHtml}
        </div>
      </div>
      <div class="profile-metrics-rail">
        <div class="profile-metric">
          <strong class="metric-accent">${formatCompactViews(m.soloViews)}</strong>
          <span>单人播放</span>
        </div>
        <div class="profile-metric">
          <strong>${m.soloCount}</strong>
          <span>单人曲</span>
        </div>
        <div class="profile-metric">
          <strong>${m.soloOriginalCount} / ${m.soloCoverCount}</strong>
          <span>原创 / 翻唱</span>
        </div>
        <div class="profile-metric">
          <strong>${m.collabCount}</strong>
          <span>合作曲</span>
        </div>
        ${soloKtvMetricHtml}
      </div>
    `;

    const isCollabPage = state.memberViewMode === "collab";
    els.memberSoloPage.classList.toggle("hidden", isCollabPage);
    els.memberCollabPage.classList.toggle("hidden", !isCollabPage);
    els.backToMemberSoloBtn.classList.toggle("active", !isCollabPage);
    els.backToMemberSoloBtn.setAttribute("aria-selected", String(!isCollabPage));
    els.openMemberCollabPageBtn.classList.toggle("active", isCollabPage);
    els.openMemberCollabPageBtn.setAttribute("aria-selected", String(isCollabPage));
    requestAnimationFrame(() => {
      syncSlidingIndicator(
        els.memberModeBar,
        els.memberModeIndicator,
        isCollabPage ? els.openMemberCollabPageBtn : els.backToMemberSoloBtn
      );
    });

    const allMemberCollabs = state.data.songs.filter((s) => s.isCollab && (s.members || []).includes(m.id));
    const collabOrigCount = allMemberCollabs.filter((s) => s.type === "original").length;
    const collabCoverCount = allMemberCollabs.length - collabOrigCount;
    const collabTotalViews = allMemberCollabs.reduce((acc, s) => acc + (s.views || 0), 0);

    els.memberSoloModeCount.textContent = String(m.soloCount);
    els.memberCollabEntryMeta.textContent = String(allMemberCollabs.length);

    if (!isCollabPage) {
      const soloSongs = sortSongList(
        state.data.songs
          .filter((s) => !s.isCollab && s.soloMember === m.id)
          .filter((s) => (state.memberSubtype === "all" ? true : s.type === state.memberSubtype))
          .filter((s) => (state.memberSoloKtv === "ALL" ? true : getSongKtvInfo(s.id).status === state.memberSoloKtv))
          .filter((s) => matchesMultiKeywords(s._searchKey || "", state.memberSongSearch)),
        state.memberSoloSort
      );

      els.memberSoloCountHint.textContent = `${soloSongs.length} 首`;
      const archivedAll = getMemberArchivedSongs(m.id);
      const archivedFiltered = archivedAll
        .filter((a) => (state.memberSubtype === "all" ? true : a.type === state.memberSubtype))
        .filter((a) => matchesMultiKeywords(`${a.title || ""} ${a.zhTitle || ""} ${a.note || ""} ${a.platform || ""}`.toLowerCase(), state.memberSongSearch));

      if (soloSongs.length === 0) {
        const emptyHint =
          archivedAll.length > 0
            ? "原频道已下架，下方有站外补档"
            : "暂无单人曲";
        els.memberSoloList.innerHTML = `<div class="empty-state">${emptyHint}</div>`;
      } else {
        els.memberSoloList.innerHTML = soloSongs
          .map((song, idx) => renderSongRow(song, idx + 1, { hideSelfMemberId: m.id }))
          .join("");
      }

      if (els.memberArchiveSection) {
        if (archivedFiltered.length > 0) {
          els.memberArchiveSection.classList.remove("hidden");
          els.memberArchiveCount.textContent = `${archivedFiltered.length} 首`;
          els.memberArchiveList.innerHTML = archivedFiltered
            .map((a) => {
              const typeBadge =
                a.type === "original"
                  ? `<span class="badge badge-original">原创</span>`
                  : `<span class="badge badge-cover">翻唱</span>`;
              const zhHtml = a.zhTitle ? `<span class="song-zh-line">${escapeHtml(a.zhTitle)}</span>` : "";
              return `
                <article class="archive-row">
                  <div class="archive-info">
                    <div class="archive-title-line">
                      <a class="archive-title" href="${escapeHtml(a.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(a.title)}</a>
                    </div>
                    ${zhHtml}
                    <div class="meta-tags">
                      <span class="badge badge-bili">${escapeHtml(a.platform || "Bilibili")}</span>
                      ${typeBadge}
                    </div>
                  </div>
                  <a class="archive-jump-btn" href="${escapeHtml(a.url)}" target="_blank" rel="noopener noreferrer" aria-label="前往 ${escapeHtml(a.platform || "Bilibili")} 观看">${ICONS.external}</a>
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
      els.memberCollabPageTitle.textContent = `${shortName} 合作作品`;
      els.memberCollabPageStats.innerHTML = `
        <span>合作 <strong>${allMemberCollabs.length}</strong></span>
        <span>原创 <strong>${collabOrigCount}</strong></span>
        <span>翻唱 <strong>${collabCoverCount}</strong></span>
        <span>累计播放 <strong>${formatCompactViews(collabTotalViews)}</strong></span>
      `;

      const filteredCollabs = sortSongList(
        allMemberCollabs
          .filter((s) => (state.memberCollabSubtype === "all" ? true : s.type === state.memberCollabSubtype))
          .filter((s) => (state.memberCollabKtv === "ALL" ? true : getSongKtvInfo(s.id).status === state.memberCollabKtv))
          .filter((s) => matchesMultiKeywords(s._searchKey || "", state.memberCollabSearch)),
        state.memberCollabSort
      );

      els.memberCollabCountHint.textContent = `${filteredCollabs.length} 首`;

      if (filteredCollabs.length === 0) {
        els.memberCollabList.innerHTML = `<div class="empty-state">暂无匹配合作曲</div>`;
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
      setPageStageAccent("");
      renderMemberDirectory();
    }
  }

  function normalizeKtvDate(val) {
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

  function renderKtvView() {
    renderKtvCoverageStrip();
    const ktv = window.__HOLO_KTV_DATA__ || { uploaders: [], videos: [] };
    const uploaders = ktv.uploaders || [];
    const videos = (ktv.videos || []).filter((v) => v && String(v.title || "").trim());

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
      const holoLogo = getUnitLogoUrl("hololive");
      const allPerformers = members
        .filter((m) => singerCountMap.has(m.id))
        .sort((a, b) => (singerCountMap.get(b.id) || 0) - (singerCountMap.get(a.id) || 0));
      const PERF_LIMIT = 12;
      const pills = [
        `<button type="button" class="ktv-up-pill ${activePerformer === "ALL" ? "active" : ""}" data-ktv-performer="ALL">
          ${renderAvatarBadge(holoLogo, "H", "", "av-pill")}
          <span>全部</span>
          <span class="ak-pill-meta">${videos.length}</span>
        </button>`,
        ...allPerformers.map((m, idx) => {
          const key = `member:${m.id}`;
          const displayName = m.zhName || m.name || m.id;
          const avHtml = renderAvatarBadge(getMemberAvatarUrl(m.id), displayName, getMemberColor(m.id), "av-pill");
          const isExtra = idx >= PERF_LIMIT && activePerformer !== key ? " is-extra" : "";
          return `
            <button type="button" class="ktv-up-pill${activePerformer === key ? " active" : ""}${isExtra}" data-ktv-performer="${escapeHtml(key)}" title="${escapeHtml(m.name || m.id)}">
              ${avHtml}
              <span>${escapeHtml(displayName)}</span>
              <span class="ak-pill-meta">${singerCountMap.get(m.id)}</span>
            </button>
          `;
        }),
      ];
      els.ktvPerformerChips.innerHTML = pills.join("");
      els._hasExtraPerformers = allPerformers.length > PERF_LIMIT;
    }

    if (els.ktvUnitChips) {
      const units = Array.from(unitCountMap.keys()).sort((a, b) => unitCountMap.get(b) - unitCountMap.get(a) || a.localeCompare(b, "zh"));
      const UNIT_LIMIT = 8;
      els.ktvUnitChips.innerHTML = units.map((unit, idx) => {
        const key = `unit:${unit}`;
        const visual = renderUnitVisual(unit);
        const isExtra = idx >= UNIT_LIMIT && activePerformer !== key ? " is-extra" : "";
        return `
          <button type="button" class="ktv-up-pill${activePerformer === key ? " active" : ""}${isExtra}" data-ktv-performer="${escapeHtml(key)}">
            ${visual}
            <span>${escapeHtml(unit)}</span>
            <span class="ak-pill-meta">${unitCountMap.get(unit)}</span>
          </button>
        `;
      }).join("");
      els._hasExtraUnits = units.length > UNIT_LIMIT;
    }

    if (els.toggleKtvPinBtn) {
      const hasExtra = Boolean(els._hasExtraPerformers || els._hasExtraUnits);
      els.toggleKtvPinBtn.classList.toggle("hidden", !hasExtra);
      els.toggleKtvPinBtn.setAttribute("aria-expanded", String(state.ktvFilterPinned));
      els.toggleKtvPinBtn.title = state.ktvFilterPinned ? "取消固定并收起" : "固定展开完整栏目";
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
      list.sort((a, b) => (normalizeKtvDate(a.publishDate) || "9999").localeCompare(normalizeKtvDate(b.publishDate) || "9999"));
    } else {
      list.sort((a, b) => normalizeKtvDate(b.publishDate).localeCompare(normalizeKtvDate(a.publishDate)) || (Number(b.views) || 0) - (Number(a.views) || 0));
    }

    els.ktvSummary.textContent = `${list.length.toLocaleString()} 个`;

    if (list.length === 0) {
      els.ktvVideoGrid.innerHTML = `<div class="empty-state" style="grid-column: 1 / -1;">当前筛选条件下暂无匹配的 KTV 字幕视频。</div>`;
      return;
    }

    els.ktvVideoGrid.innerHTML = list
      .map((v) => {
        const url = v.url || `https://www.bilibili.com/video/${encodeURIComponent(v.bvid)}/`;
        const cover = String(v.cover || "").replace(/^http:\/\//i, "https://");
        const dur = typeof v.duration === "number" ? formatDuration(v.duration) : (v.duration || "");
        const pubDate = normalizeKtvDate(v.publishDate);
        const spaceUrl = `https://space.bilibili.com/${encodeURIComponent(v.uid)}`;
        const upObj = uploaders.find((u) => String(u.uid) === String(v.uid));
        const isOwner = upObj && upObj.isOwner;
        return `
          <article class="ktv-card">
            <a class="ktv-thumb-wrap" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">
              ${cover ? `<img src="${escapeHtml(cover)}" alt="${escapeHtml(v.title)}" loading="lazy" referrerpolicy="no-referrer" />` : ""}
              ${dur ? `<span class="duration-tag">${escapeHtml(dur)}</span>` : ""}
            </a>
            <div class="ktv-card-body">
              <a class="ktv-title" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(v.title)}">${escapeHtml(v.title)}</a>
              <div class="ktv-meta-row">
                <a class="ktv-up-link" href="${escapeHtml(spaceUrl)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(v.uploader || `UID ${v.uid}`)}">
                  <span class="ktv-up-name">${escapeHtml(v.uploader || `UID ${v.uid}`)}</span>
                  ${isOwner ? '<span class="ktv-owner-tag">站长</span>' : ""}
                </a>
                <span class="ktv-meta-stat">${v.views ? formatCompactViews(v.views) + " / " : ""}${escapeHtml(pubDate)}</span>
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
        <span>全部晓组织</span> <span class="ak-pill-meta">${st.totalSongs}</span>
      </button>`,
      ...members.map(
        (m) => `
          <button type="button" class="ak-member-pill ${state.akatsukiMember === m.id ? "active" : ""}" data-ak-member="${escapeHtml(m.id)}">
            ${renderAvatarBadge(getAkatsukiAvatarUrl(m.id), m.name, "#dc2626", "av-pill")}
            <span>${escapeHtml(m.name)}</span>
            <span class="ak-pill-meta">${m.songCount} / ${formatCompactViews(m.totalViews)}</span>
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

    els.akatsukiSummary.textContent = `${list.length} 首`;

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
        const mLabel = m ? m.name : song.memberName;
        const mAv = renderAvatarBadge(getAkatsukiAvatarUrl(song.memberId), mLabel, "#dc2626", "av-chip");
        const ktvBadge = opts.hideKtvBadge ? "" : renderSongKtvBadge(song);

    const zhHtml = shouldDisplayZh(song, song._zhTitle)
          ? `<div class="song-zh-line">${escapeHtml(song._zhTitle)}</div>`
          : "";

        return `
          <article class="song-row">
            <div class="rank-col">
              <span class="${rankClass}">${padRank(rank)}</span>
            </div>
            <a class="thumb-link" href="${ytUrl}" target="_blank" rel="noopener noreferrer">
              <img src="${thumbUrl}" alt="${escapeHtml(song.title)}" loading="lazy" />
              <span class="thumb-play" aria-hidden="true">${ICONS.playOverlay}</span>
              ${dur ? `<span class="duration-tag">${dur}</span>` : ""}
            </a>
            <div class="song-info">
              <a class="song-title" href="${ytUrl}" target="_blank" rel="noopener noreferrer">${escapeHtml(song.title)}</a>
              ${zhHtml}
              <div class="meta-tags">
                <span class="badge badge-akatsuki">晓组织</span>
                ${typeBadge}
                <button type="button" class="member-chip" data-ak-member="${escapeHtml(song.memberId)}">${mAv}<span>${escapeHtml(mLabel)}</span></button>
              </div>
            </div>
            <div class="views-col" title="${Number(song.views).toLocaleString("en-US")} 次播放">
              <div class="views-main">${ICONS.play}<span>${formatCompactViews(song.views)}</span></div>
              ${song.publishDate ? `<div class="publish-date">${ICONS.calendar}<span>${escapeHtml(song.publishDate)}</span></div>` : ""}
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
    if (["all", "original", "cover", "collab"].includes(state.tab)) {
      if (state.ktvStatus !== "ALL") params.set("ktv", state.ktvStatus);
      if (state.minViews > 0) params.set("minViews", String(state.minViews));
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
    const ktvSt = params.get("ktv");
    state.ktvStatus = ["exact", "other", "missing"].includes(ktvSt) ? ktvSt : "ALL";
    const mv = Number(params.get("minViews") || 0);
    state.minViews = Number.isFinite(mv) && mv > 0 ? mv : 0;
    if (els.ktvStatusFilter) els.ktvStatusFilter.value = state.ktvStatus;
    if (els.minViewsFilter) els.minViewsFilter.value = String(state.minViews);
    const akm = params.get("akatsukiMember");
    state.akatsukiMember = akm || "ALL";
  }

  function renderAll(opts = {}) {
    let activeTabBtn = null;
    els.tabBtns.forEach((btn) => {
      const active = btn.dataset.tab === state.tab;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", String(active));
      if (active) {
        activeTabBtn = btn;
        if (typeof btn.scrollIntoView === "function") {
          btn.scrollIntoView({ inline: "center", block: "nearest" });
        }
      }
    });
    requestAnimationFrame(() => {
      syncSlidingIndicator(els.mainTabsNav, els.mainTabIndicator, activeTabBtn, Boolean(opts.instantIndicator));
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
      setPageStageAccent("");
      renderKtvView();
    } else if (isAkatsuki) {
      setPageStageAccent("");
      renderAkatsukiView();
    } else {
      setPageStageAccent("");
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
    state.memberBioOpen = false;
    state.memberViewMode = mode === "collab" ? "collab" : "solo";
    state.memberSubtype = "all";
    state.memberSongSearch = "";
    state.memberSoloKtv = "ALL";
    state.memberSoloSort = "views_desc";
    state.memberCollabSubtype = "all";
    state.memberCollabSearch = "";
    state.memberCollabKtv = "ALL";
    state.memberCollabSort = "views_desc";
    els.memberSongSearch.value = "";
    if (els.memberSoloKtvFilter) els.memberSoloKtvFilter.value = "ALL";
    els.memberSoloSort.value = "views_desc";
    els.memberCollabSearch.value = "";
    if (els.memberCollabKtvFilter) els.memberCollabKtvFilter.value = "ALL";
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
        const label = m.zhName && m.zhName !== m.name ? `${m.zhName} / ${m.name}` : m.name;
        html += `<option value="${escapeHtml(m.id)}">${escapeHtml(label)} (${m.soloCount})</option>`;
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
    els.randomScopeBtn.textContent = state.randomScope === "all" ? "全库" : "当前列表";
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
        .map((mid) => {
          const label = formatMemberLabel(mid);
          const c = getMemberColor(mid);
          const styleAttr = c ? ` style="--chip-color:${escapeHtml(c)}"` : "";
          const avHtml = renderAvatarBadge(getMemberAvatarUrl(mid), label, c, "av-chip");
          return `<button type="button" class="member-chip" data-open-member="${escapeHtml(mid)}" data-close-modal="1"${styleAttr}>${avHtml}<span>${escapeHtml(label)}</span></button>`;
        })
        .join("");
      if (memberIds.length > 8) {
        singersHtml += `<span class="badge badge-more">+${memberIds.length - 8}</span>`;
      }
    } else if (pick.channel) {
      singersHtml = `<span class="badge badge-more">${escapeHtml(pick.channel)}</span>`;
    }

    els.randomBadges.innerHTML = `${typeBadge}${collabBadge}${singersHtml}`;
    els.randomSongTitle.textContent = pick.title;

    if (els.randomSongZh) {
      const showZh = shouldDisplayZh(pick, pick._zhTitle);
      els.randomSongZh.textContent = showZh ? `中文译名：${pick._zhTitle}` : "";
      els.randomSongZh.classList.toggle("hidden", !showZh);
    }

    els.randomSongMeta.innerHTML = `
      <span class="random-meta-views">${ICONS.play}<strong>${formatCompactViews(pick.views)}</strong></span>
      <span class="random-meta-date">${ICONS.calendar}${escapeHtml(pick.publishDate || "--")}</span>
    `;

    const primaryId = pick.soloMember || (pick.members && pick.members[0]);
    const pickColor = primaryId ? getMemberColor(primaryId) : "";
    if (pickColor) {
      els.randomModalCard.style.setProperty("--modal-accent", pickColor);
    } else {
      els.randomModalCard.style.removeProperty("--modal-accent");
    }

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
    els.themeToggle.addEventListener("click", (e) => {
      const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      const applyTheme = () => {
        document.documentElement.setAttribute("data-theme", next);
        localStorage.setItem("holo_music_theme", next);
      };
      const reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      if (!document.startViewTransition || reduceMotion) {
        applyTheme();
        return;
      }
      const rect = els.themeToggle.getBoundingClientRect();
      const x = e.clientX || rect.left + rect.width / 2;
      const y = e.clientY || rect.top + rect.height / 2;
      const endRadius = Math.hypot(Math.max(x, window.innerWidth - x), Math.max(y, window.innerHeight - y));
      const transition = document.startViewTransition(applyTheme);
      transition.ready.then(() => {
        document.documentElement.animate(
          {
            clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${endRadius}px at ${x}px ${y}px)`],
          },
          {
            duration: 420,
            easing: "cubic-bezier(0.22, 1, 0.36, 1)",
            pseudoElement: "::view-transition-new(root)",
          }
        );
      });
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
    if (els.ktvStatusFilter) {
      els.ktvStatusFilter.addEventListener("change", (e) => {
        state.ktvStatus = e.target.value;
        state.visibleCount = PAGE_SIZE;
        syncUrlHash(false);
        renderRankingView();
      });
    }
    if (els.minViewsFilter) {
      els.minViewsFilter.addEventListener("change", (e) => {
        state.minViews = Number(e.target.value) || 0;
        state.visibleCount = PAGE_SIZE;
        syncUrlHash(false);
        renderRankingView();
      });
    }
    if (els.exportMdBtn) {
      els.exportMdBtn.addEventListener("click", () => exportFilteredSongs("md"));
    }
    if (els.exportCsvBtn) {
      els.exportCsvBtn.addEventListener("click", () => exportFilteredSongs("csv"));
    }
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

    const resetAllRankingFilters = () => {
      state.search = "";
      state.branch = "ALL";
      state.collab = "ALL";
      state.collabType = "ALL";
      state.ktvStatus = "ALL";
      state.minViews = 0;
      state.sort = "views_desc";
      state.visibleCount = PAGE_SIZE;
      els.songSearch.value = "";
      els.branchFilter.value = "ALL";
      els.collabFilter.value = "ALL";
      els.collabTypeFilter.value = "ALL";
      if (els.ktvStatusFilter) els.ktvStatusFilter.value = "ALL";
      if (els.minViewsFilter) els.minViewsFilter.value = "0";
      els.sortFilter.value = "views_desc";
      syncUrlHash(false);
      renderRankingView();
    };

    els.resetFiltersBtn.addEventListener("click", resetAllRankingFilters);
    if (els.quickResetBtn) {
      els.quickResetBtn.addEventListener("click", resetAllRankingFilters);
    }
    if (els.toggleFilterDrawerBtn) {
      els.toggleFilterDrawerBtn.addEventListener("click", () => {
        state.filterDrawerOpen = !state.filterDrawerOpen;
        syncFilterDrawerUI();
      });
    }
    if (els.ktvPerformerFilter) {
      let hoverTimer = null;
      els.ktvPerformerFilter.addEventListener("mouseenter", () => {
        clearTimeout(hoverTimer);
        if (!state.ktvFilterPinned) {
          els.ktvPerformerFilter.classList.add("is-hovered");
        }
      });
      els.ktvPerformerFilter.addEventListener("mouseleave", () => {
        clearTimeout(hoverTimer);
        hoverTimer = setTimeout(() => {
          if (!state.ktvFilterPinned) {
            els.ktvPerformerFilter.classList.remove("is-hovered");
          }
        }, 160);
      });
    }
    if (els.toggleKtvPinBtn) {
      els.toggleKtvPinBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        state.ktvFilterPinned = !state.ktvFilterPinned;
        els.ktvPerformerFilter.classList.toggle("is-pinned", state.ktvFilterPinned);
        if (!state.ktvFilterPinned) {
          els.ktvPerformerFilter.classList.remove("is-hovered");
        }
        els.toggleKtvPinBtn.setAttribute("aria-expanded", String(state.ktvFilterPinned));
        els.toggleKtvPinBtn.title = state.ktvFilterPinned ? "取消固定并收起" : "固定展开完整栏目";
      });
    }
    window.addEventListener("resize", () => {
      const activeMain = els.tabBtns.find((b) => b.classList.contains("active"));
      syncSlidingIndicator(els.mainTabsNav, els.mainTabIndicator, activeMain, true);
      if (state.tab === "members" && state.selectedMemberId) {
        const activeMode = state.memberViewMode === "collab" ? els.openMemberCollabPageBtn : els.backToMemberSoloBtn;
        syncSlidingIndicator(els.memberModeBar, els.memberModeIndicator, activeMode, true);
      }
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
    if (els.memberSoloKtvFilter) {
      els.memberSoloKtvFilter.addEventListener("change", (e) => {
        state.memberSoloKtv = e.target.value;
        renderMemberDetail();
      });
    }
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
    if (els.memberCollabKtvFilter) {
      els.memberCollabKtvFilter.addEventListener("change", (e) => {
        state.memberCollabKtv = e.target.value;
        renderMemberDetail();
      });
    }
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
    els.rerollSongBtn.addEventListener("click", () => {
      els.rerollSongBtn.classList.remove("is-spinning");
      void els.rerollSongBtn.offsetWidth;
      els.rerollSongBtn.classList.add("is-spinning");
      openRandomSongModal();
    });
    els.closeRandomModalBtn.addEventListener("click", closeRandomSongModal);
    if (els.randomScopeBtn) {
      els.randomScopeBtn.addEventListener("click", () => {
        state.randomScope = state.randomScope === "all" ? "current" : "all";
        openRandomSongModal();
      });
    }
    window.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        if (els.ktvPopover && !els.ktvPopover.classList.contains("hidden")) {
          closeKtvPopover();
        }
        if (!els.randomSongModal.classList.contains("hidden")) {
          closeRandomSongModal();
        }
      }
    });

    // 全局事件委托
    document.addEventListener("click", (e) => {
      if (!e.target.closest(".search-wrap")) {
        closeSearchDropdown();
      }
      if (e.target.closest("[data-ktv-pop-close]")) {
        closeKtvPopover();
        return;
      }
      const ktvPopTrigger = e.target.closest("[data-ktv-pop]");
      if (ktvPopTrigger) {
        e.preventDefault();
        openKtvPopover(ktvPopTrigger.getAttribute("data-ktv-pop"), ktvPopTrigger);
        return;
      }
      if (els.ktvPopover && !els.ktvPopover.classList.contains("hidden") && !e.target.closest("#ktvPopover")) {
        closeKtvPopover();
      }
      const gapJump = e.target.closest("[data-open-gap-min]");
      if (gapJump) {
        const minV = Number(gapJump.getAttribute("data-open-gap-min")) || 0;
        state.tab = "all";
        state.ktvStatus = "missing";
        state.minViews = minV;
        state.sort = "views_desc";
        state.branch = "ALL";
        state.collab = "ALL";
        state.search = "";
        state.visibleCount = PAGE_SIZE;
        state.filterDrawerOpen = true;
        if (els.songSearch) els.songSearch.value = "";
        if (els.branchFilter) els.branchFilter.value = "ALL";
        if (els.collabFilter) els.collabFilter.value = "ALL";
        if (els.sortFilter) els.sortFilter.value = "views_desc";
        if (els.ktvStatusFilter) els.ktvStatusFilter.value = "missing";
        if (els.minViewsFilter) els.minViewsFilter.value = String(minV);
        syncFilterDrawerUI();
        renderAll({ pushHistory: true });
        window.scrollTo({ top: 0, behavior: "smooth" });
        return;
      }
      if (e.target.closest("[data-close-modal]")) {
        closeRandomSongModal();
      }
      const bioBtn = e.target.closest("#toggleMemberBioBtn");
      if (bioBtn) {
        state.memberBioOpen = !state.memberBioOpen;
        const drawer = document.getElementById("memberBioDrawer");
        bioBtn.classList.toggle("is-open", state.memberBioOpen);
        bioBtn.setAttribute("aria-expanded", String(state.memberBioOpen));
        if (drawer) {
          drawer.classList.toggle("is-open", state.memberBioOpen);
          drawer.setAttribute("aria-hidden", String(!state.memberBioOpen));
        }
        return;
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
    if (els.brandLogoImg) {
      const holoLogo = getUnitLogoUrl("hololive");
      if (holoLogo) {
        els.brandLogoImg.onload = () => els.brandLogoImg.classList.add("is-loaded");
        els.brandLogoImg.onerror = () => els.brandLogoImg.remove();
        els.brandLogoImg.src = holoLogo;
      } else {
        els.brandLogoImg.remove();
      }
    }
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
      if (els.statSoloCollab) els.statSoloCollab.textContent = `单人 ${st.soloSongs.toLocaleString()} / 合作 ${st.collabSongs.toLocaleString()}`;
      els.statOriginal.textContent = st.originalSongs.toLocaleString();
      els.statCover.textContent = st.coverSongs.toLocaleString();
      els.statViews.textContent = formatCompactViews(st.totalViews);
      if (els.statMembers) els.statMembers.textContent = `${st.memberCount} 位成员`;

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
      const shortDate = Number.isNaN(updatedDate.getTime())
        ? String(data.updatedAt || "").slice(5, 10)
        : `${String(updatedDate.getMonth() + 1).padStart(2, "0")}/${String(updatedDate.getDate()).padStart(2, "0")}`;
      if (els.updatedBadgeText) {
        els.updatedBadgeText.textContent = shortDate;
      } else {
        els.updatedBadge.textContent = shortDate;
      }
      els.updatedBadge.title = `更新于 ${formattedTime}`;
      els.footerMeta.textContent = `${st.totalSongs.toLocaleString()} 首`;

      populateQuickMemberSelect();
      restoreFromHash();
      renderAll({ skipHash: false, pushHistory: false, instantIndicator: true });
    } catch (err) {
      els.rankingSummary.textContent = `数据加载失败：${err.message}`;
      els.songList.innerHTML = `<div class="empty-state">无法加载 <code>data/songs.json</code>。如果你是在本地直接双击打开 HTML，请使用本地 HTTP 服务器预览（例如在项目根目录运行 <code>python -m http.server 8000</code> 后访问 <code>http://localhost:8000</code>）。</div>`;
    }
  }

  init();
})();
