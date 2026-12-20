(() => {
  "use strict";

  const PAGE_SIZE = 100;
  const MAX_SHOW_ALL = 500;

  const KTV_USER_HIDDEN_KEY = "ktv_user_hidden_bvids";
  const KTV_ADMIN_STAGED_KEY = "ktv_admin_staged_rejected_bvids";
  const KTV_OVERRIDES_EDIT_URL = "https://github.com/NH4ZZ/hololive-music-db/edit/main/data/ktv_overrides.json";

  function readStorage(key, fallback = "") {
    try {
      const val = localStorage.getItem(key);
      return val === null ? fallback : val;
    } catch {
      return fallback;
    }
  }

  function writeStorage(key, value) {
    try {
      localStorage.setItem(key, String(value));
    } catch {}
  }

  function readBvidArrayStorage(key) {
    try {
      const raw = localStorage.getItem(key);
      if (!raw) return [];
      const arr = JSON.parse(raw);
      if (!Array.isArray(arr)) return [];
      const seen = new Set();
      const out = [];
      for (const item of arr) {
        const id = String(item || "").trim();
        if (id && !seen.has(id)) {
          seen.add(id);
          out.push(id);
        }
      }
      return out;
    } catch {
      return [];
    }
  }

  function writeBvidArrayStorage(key, arr) {
    try {
      localStorage.setItem(key, JSON.stringify(arr));
    } catch {}
  }

  function detectInitialAdminMode() {
    try {
      return new URLSearchParams(window.location.search).get("admin") === "1";
    } catch {
      return false;
    }
  }

  const savedKtvPickerSection = readStorage("holo_ktv_picker_section", "all");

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
    collapseVersions: true, // 默认折叠同曲非主版本，保留全部数据，支持展开/平铺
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
    ktvCovExpanded: false,

    // KTV 字幕专区状态
    ktvPerformer: "ALL",
    ktvMode: "all", // all | uploader | gaps
    ktvUploader: "ALL",
    ktvGapMinViews: 10000000,
    ktvGapIncludeOther: false,
    ktvSort: "date_desc",
    ktvSearch: "",

    // KTV 全屏点歌机艺人选择状态
    ktvPickerOpen: false,
    ktvPickerSection:
      savedKtvPickerSection === "members" || savedKtvPickerSection === "units"
        ? savedKtvPickerSection
        : "all", // all | members | units
    ktvPickerSearch: "",
    ktvPickerBranch: "ALL",
    ktvPickerStatus: "ALL",
    ktvPickerOnlyWithKtv: readStorage("holo_ktv_picker_only_ktv", "0") === "1",

    // KTV 双层隐藏 / 站长管理模式（零后端）
    ktvUserHiddenBvids: readBvidArrayStorage(KTV_USER_HIDDEN_KEY),
    ktvAdminMode: detectInitialAdminMode(),
    ktvAdminStagedRejected: readBvidArrayStorage(KTV_ADMIN_STAGED_KEY),
    ktvOverrides: null,
    ktvOverridesLoaded: false,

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
    ktvHiddenBanner: document.getElementById("ktvHiddenBanner"),
    ktvCoverageStrip: document.getElementById("ktvCoverageStrip"),
    ktvStatsMeta: document.getElementById("ktvStatsMeta"),
    ktvControlStrip: document.getElementById("ktvControlStrip"),
    ktvArtistPickerSlot: document.getElementById("ktvArtistPickerSlot"),
    ktvModeSwitch: document.getElementById("ktvModeSwitch"),
    ktvSubBar: document.getElementById("ktvSubBar"),
    ktvArtistPicker: document.getElementById("ktvArtistPicker"),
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
    versionModeFilter: document.getElementById("versionModeFilter"),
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

  function renderUnitCollage(unitName, sizeCls = "is-lg") {
    const logoUrl = getUnitLogoUrl(unitName);
    if (logoUrl) {
      return `<span class="ktv-unit-visual is-logo ${sizeCls}" aria-hidden="true"><img src="${escapeHtml(logoUrl)}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()" /><span class="av-fallback">${escapeHtml(getMonogram(unitName))}</span></span>`;
    }
    const store = getAvatarStore();
    const memberIds = (store.unitMembers && store.unitMembers[unitName]) || [];
    const picks = memberIds
      .slice(0, 4)
      .map((mid) => ({
        url: getMemberAvatarUrl(mid),
        m: state.membersById.get(mid),
        color: getMemberColor(mid),
      }))
      .filter((x) => x.url || x.m);
    if (picks.length > 0) {
      const countCls = `collage-${Math.min(picks.length, 4)}`;
      const tiles = picks
        .map((x) => {
          const label = x.m ? x.m.zhName || x.m.name : unitName;
          const styleAttr = x.color ? ` style="--av-color:${escapeHtml(x.color)}"` : "";
          const imgHtml = x.url
            ? `<img src="${escapeHtml(x.url)}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()" />`
            : "";
          return `<span class="ktv-collage-tile"${styleAttr}><span class="av-fallback">${escapeHtml(getMonogram(label))}</span>${imgHtml}</span>`;
        })
        .join("");
      return `<span class="ktv-unit-visual is-collage ${countCls} ${sizeCls}" aria-hidden="true">${tiles}</span>`;
    }
    return `<span class="ktv-unit-visual is-mono ${sizeCls}" aria-hidden="true"><span class="av-fallback">${escapeHtml(getMonogram(unitName))}</span></span>`;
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
    const hay = `${song.title || ""} ${song.title_ja || ""} ${song.title_en || ""} ${song.ytTitle || ""} ${(song.aliases || []).join(" ")}`;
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
        s.title_ja || "",
        s.title_en || "",
        s.ytTitle || "",
        (s.aliases || []).join(" "),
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

  function getOverridesRejectedBvids() {
    const ov = state.ktvOverrides || window.__HOLO_KTV_OVERRIDES__ || null;
    if (!ov || !Array.isArray(ov.rejected_bvids)) return [];
    return ov.rejected_bvids.map((x) => String(x || "").trim()).filter(Boolean);
  }

  function getHiddenKtvBvidSet() {
    const set = new Set();
    for (const id of getOverridesRejectedBvids()) set.add(id);
    for (const id of state.ktvAdminStagedRejected || []) set.add(id);
    for (const id of state.ktvUserHiddenBvids || []) set.add(id);
    return set;
  }

  function getPublishedKtvVideos() {
    const raw = (window.__HOLO_KTV_DATA__ && window.__HOLO_KTV_DATA__.videos) || [];
    const hiddenSet = getHiddenKtvBvidSet();
    return raw.filter(
      (v) =>
        v &&
        String(v.title || "").trim() &&
        v.reviewStatus !== "rejected" &&
        v.reviewStatus !== "pending" &&
        !hiddenSet.has(String(v.bvid || "").trim())
    );
  }

  let ktvToastTimer = null;
  function showKtvToast(message) {
    let el = document.getElementById("ktvActionToast");
    if (!el) {
      el = document.createElement("div");
      el.id = "ktvActionToast";
      el.className = "ktv-toast hidden";
      el.setAttribute("role", "status");
      el.setAttribute("aria-live", "polite");
      document.body.appendChild(el);
    }
    el.textContent = message;
    el.classList.remove("hidden");
    el.classList.add("is-show");
    if (ktvToastTimer) clearTimeout(ktvToastTimer);
    ktvToastTimer = setTimeout(() => {
      el.classList.remove("is-show");
      setTimeout(() => el.classList.add("hidden"), 200);
    }, 2400);
  }

  function buildMergedKtvOverridesPayload() {
    const base =
      state.ktvOverrides && typeof state.ktvOverrides === "object"
        ? JSON.parse(JSON.stringify(state.ktvOverrides))
        : {
            approved_bvids: [],
            rejected_bvids: [],
            trusted_uploaders: [
              {
                uid: "510429025",
                name: "HanayumeCh",
                note: "已核验长期稳定输出 Hololive 卡拉OK 字幕单曲（仍受时长与录播硬排除词约束）",
              },
            ],
            notes: {},
          };
    const mergedRejected = [];
    const seen = new Set();
    for (const id of [
      ...(Array.isArray(base.rejected_bvids) ? base.rejected_bvids : []),
      ...(state.ktvAdminStagedRejected || []),
    ]) {
      const clean = String(id || "").trim();
      if (clean && !seen.has(clean)) {
        seen.add(clean);
        mergedRejected.push(clean);
      }
    }
    base.rejected_bvids = mergedRejected;
    if (!Array.isArray(base.approved_bvids)) base.approved_bvids = [];
    if (!Array.isArray(base.trusted_uploaders)) base.trusted_uploaders = [];
    if (!base.notes || typeof base.notes !== "object") base.notes = {};
    return base;
  }

  function refreshAfterKtvFilterChange() {
    _ktvVideoMap = null;
    if (els.tabCountKtv) {
      els.tabCountKtv.textContent = getPublishedKtvVideos().length.toLocaleString();
    }
    // 如果版本选择弹层正打开，刷新剩余同组条目或自动关闭
    if (activeKtvModalBundle && ktvModalEl && !ktvModalEl.classList.contains("hidden")) {
      const hiddenSet = getHiddenKtvBvidSet();
      const remaining = (activeKtvModalBundle.items || []).filter(
        (v) => v && !hiddenSet.has(String(v.bvid || "").trim())
      );
      if (remaining.length === 0) {
        closeKtvVersionModal();
      } else {
        activeKtvModalBundle.items = remaining;
        if (hiddenSet.has(activeKtvPreviewBvid)) {
          activeKtvPreviewBvid = remaining[0].bvid;
        }
        renderKtvVersionModalContent();
      }
    }
    if (state.tab === "ktv") {
      renderKtvView();
    } else if (state.data) {
      renderAll({ skipHash: true, instantIndicator: true });
    }
    renderKtvAdminDock();
  }

  function hideKtvForUser(bvid) {
    const id = String(bvid || "").trim();
    if (!id) return;
    if (!state.ktvUserHiddenBvids.includes(id)) {
      state.ktvUserHiddenBvids = [...state.ktvUserHiddenBvids, id];
      writeBvidArrayStorage(KTV_USER_HIDDEN_KEY, state.ktvUserHiddenBvids);
    }
    refreshAfterKtvFilterChange();
    showKtvToast(`已本地隐藏 ${id}（可在顶部随时恢复）`);
  }

  function restoreAllUserHiddenKtv() {
    if (!state.ktvUserHiddenBvids.length) return;
    const count = state.ktvUserHiddenBvids.length;
    state.ktvUserHiddenBvids = [];
    writeBvidArrayStorage(KTV_USER_HIDDEN_KEY, []);
    refreshAfterKtvFilterChange();
    showKtvToast(`已恢复全部 ${count} 条本地隐藏的 KTV`);
  }

  function stageAdminRejectKtv(bvid) {
    const id = String(bvid || "").trim();
    if (!id) return;
    if (!state.ktvAdminStagedRejected.includes(id)) {
      state.ktvAdminStagedRejected = [...state.ktvAdminStagedRejected, id];
      writeBvidArrayStorage(KTV_ADMIN_STAGED_KEY, state.ktvAdminStagedRejected);
    }
    refreshAfterKtvFilterChange();
    showKtvToast(`已暂存全站剔除 ${id}（共 ${state.ktvAdminStagedRejected.length} 条）`);
  }

  function undoLastAdminRejectKtv() {
    if (!state.ktvAdminStagedRejected.length) return;
    const next = state.ktvAdminStagedRejected.slice(0, -1);
    const removed = state.ktvAdminStagedRejected[state.ktvAdminStagedRejected.length - 1];
    state.ktvAdminStagedRejected = next;
    writeBvidArrayStorage(KTV_ADMIN_STAGED_KEY, next);
    refreshAfterKtvFilterChange();
    showKtvToast(`已撤销剔除 ${removed}`);
  }

  function exportKtvOverridesJson() {
    const payload = buildMergedKtvOverridesPayload();
    const text = JSON.stringify(payload, null, 2) + "\n";
    const blob = new Blob([text], { type: "application/json;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "ktv_overrides.json";
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    showKtvToast(`已导出 ktv_overrides.json（含 ${payload.rejected_bvids.length} 条 rejected_bvids）`);
  }

  async function copyRejectedBvidsJson() {
    const payload = buildMergedKtvOverridesPayload();
    const text = JSON.stringify(payload.rejected_bvids, null, 2);
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
      } else {
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        ta.remove();
      }
      showKtvToast(`已复制 ${payload.rejected_bvids.length} 条 rejected_bvids`);
    } catch {
      showKtvToast("复制失败，请使用「导出 ktv_overrides.json」");
    }
  }

  function toggleKtvAdminMode(forceVal) {
    const next = typeof forceVal === "boolean" ? forceVal : !state.ktvAdminMode;
    state.ktvAdminMode = next;
    document.body.classList.toggle("ktv-admin-mode", next);
    if (activeKtvModalBundle && ktvModalEl && !ktvModalEl.classList.contains("hidden")) {
      renderKtvVersionModalContent();
    }
    if (state.tab === "ktv") {
      renderKtvView();
    }
    renderKtvAdminDock();
    showKtvToast(next ? "已开启站长管理模式（可全站剔除并导出覆写表）" : "已退出站长管理模式");
  }

  function renderKtvHiddenBanner() {
    if (!els.ktvHiddenBanner) return;
    const raw = (window.__HOLO_KTV_DATA__ && window.__HOLO_KTV_DATA__.videos) || [];
    const rawSet = new Set(raw.map((v) => v && String(v.bvid || "").trim()).filter(Boolean));
    const userHiddenCount = (state.ktvUserHiddenBvids || []).filter((id) => rawSet.size === 0 || rawSet.has(id)).length;
    if (userHiddenCount <= 0) {
      els.ktvHiddenBanner.classList.add("hidden");
      els.ktvHiddenBanner.innerHTML = "";
      return;
    }
    els.ktvHiddenBanner.classList.remove("hidden");
    els.ktvHiddenBanner.innerHTML = `
      <span class="ktv-hidden-banner-text">已隐藏 <strong>${userHiddenCount}</strong> 条</span>
      <span class="ktv-hidden-banner-sep" aria-hidden="true">·</span>
      <button type="button" class="ktv-hidden-restore-btn" data-ktv-restore-hidden="1">恢复</button>
    `;
  }

  function renderKtvAdminDock() {
    let dock = document.getElementById("ktvAdminDock");
    document.body.classList.toggle("ktv-admin-mode", Boolean(state.ktvAdminMode));
    if (!state.ktvAdminMode) {
      if (dock) {
        dock.classList.add("hidden");
        dock.innerHTML = "";
      }
      return;
    }
    if (!dock) {
      dock = document.createElement("aside");
      dock.id = "ktvAdminDock";
      dock.className = "ktv-admin-dock";
      dock.setAttribute("aria-label", "KTV 站长管理悬浮条");
      document.body.appendChild(dock);
    }
    const stagedCount = (state.ktvAdminStagedRejected || []).length;
    const mergedCount = buildMergedKtvOverridesPayload().rejected_bvids.length;
    const lastStaged = stagedCount > 0 ? state.ktvAdminStagedRejected[stagedCount - 1] : "";
    dock.classList.remove("hidden");
    dock.innerHTML = `
      <div class="ktv-admin-dock-head">
        <span class="ktv-admin-badge">站长模式</span>
        <span class="ktv-admin-stat">暂存剔除 <strong>${stagedCount}</strong> 条${mergedCount > stagedCount ? ` · 合计 ${mergedCount}` : ""}</span>
        <button type="button" class="ktv-admin-close" data-ktv-admin-toggle="0" title="退出站长模式 (Ctrl+Shift+M)" aria-label="退出站长管理模式">×</button>
      </div>
      <div class="ktv-admin-dock-actions">
        <button type="button" class="ktv-admin-btn" data-ktv-admin-undo="1"${stagedCount === 0 ? " disabled" : ""} title="${lastStaged ? `撤销 ${escapeHtml(lastStaged)}` : "暂无可撤销项"}">撤销上一条</button>
        <button type="button" class="ktv-admin-btn is-primary" data-ktv-admin-export="1">导出 ktv_overrides.json</button>
        <button type="button" class="ktv-admin-btn" data-ktv-admin-copy="1">复制 rejected_bvids</button>
        <a class="ktv-admin-btn is-link" href="${KTV_OVERRIDES_EDIT_URL}" target="_blank" rel="noopener noreferrer">GitHub 编辑页</a>
      </div>
    `;
  }

  async function loadKtvOverrides() {
    try {
      const res = await fetch("data/ktv_overrides.json", { cache: "no-store" });
      if (!res.ok) return;
      const parsed = await res.json();
      if (parsed && typeof parsed === "object") {
        state.ktvOverrides = parsed;
        state.ktvOverridesLoaded = true;
        refreshAfterKtvFilterChange();
      }
    } catch {
      // file:// 离线打开或网络受限时静默保留内嵌 reviewStatus 与本地暂存状态
    }
  }

  function buildKtvReportUrl(video) {
    const bvid = String((video && video.bvid) || "").trim();
    const title = String((video && video.title) || "").trim();
    const uploader = String((video && video.uploader) || "").trim();
    const videoUrl = (video && video.url) || (bvid ? `https://www.bilibili.com/video/${encodeURIComponent(bvid)}/` : "");
    const issueTitle = `[KTV纠错] ${bvid ? bvid + " " : ""}${title.slice(0, 60)}`;
    const body = [
      "## 问题视频信息",
      `- **BV 号**：${bvid || "（未填写）"}`,
      `- **视频标题**：${title || "（未填写）"}`,
      uploader ? `- **来源 UP 主**：${uploader}` : "",
      videoUrl ? `- **B 站链接**：${videoUrl}` : "",
      "",
      "## 问题类型",
      "- [ ] 非 KTV 字幕（录播 / 熟肉搬运 / 切片 / 非练歌）",
      "- [ ] 关联曲目或演唱者错误",
      "- [ ] 视频已失效",
      "",
      "## 补充说明",
      "（可选）",
    ]
      .filter((line) => line !== "")
      .join("\n");
    const params = new URLSearchParams({
      template: "ktv-report.md",
      labels: "ktv-review",
      title: issueTitle,
      body,
    });
    return `https://github.com/NH4ZZ/hololive-music-db/issues/new?${params.toString()}`;
  }

  let _ktvVideoMap = null;
  function getKtvVideoMap() {
    if (_ktvVideoMap) return _ktvVideoMap;
    _ktvVideoMap = new Map();
    const videos = getPublishedKtvVideos();
    for (const v of videos) {
      if (v && v.bvid) _ktvVideoMap.set(v.bvid, v);
    }
    return _ktvVideoMap;
  }

  function getSongKtvInfo(songId) {
    const cov = window.__HOLO_KTV_COVERAGE__;
    const entry = cov && cov.bySong && cov.bySong[songId];
    if (!entry) return { status: "missing", exact: [], other: [] };
    const hiddenSet = getHiddenKtvBvidSet();
    const exact = (Array.isArray(entry.exact) ? entry.exact : []).filter((b) => !hiddenSet.has(String(b || "").trim()));
    const other = (Array.isArray(entry.other) ? entry.other : []).filter((b) => !hiddenSet.has(String(b || "").trim()));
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
        const upText = v && v.uploader ? `（UP：${v.uploader}）` : "";
        const tip = v && v.title ? `KTV 字幕：${v.title}${upText}` : "打开 B 站 KTV 字幕";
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
          if (v.uploader) metaParts.push(`UP: ${v.uploader}`);
          if (v.views) metaParts.push(`${formatCompactViews(v.views)}播放`);
          const pubDate = normalizeKtvDate(v.publishDate);
          if (pubDate) metaParts.push(pubDate);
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

  let latestVersionGroupMap = new Map();

  function getSongVersionKind(song) {
    if (!song) return "mv";
    if (song.versionKind && ["mv", "topic", "live", "short"].includes(song.versionKind)) {
      return song.versionKind;
    }
    const ch = String(song.channel || "").trim().toLowerCase();
    const title = String(song.title || "");
    const tl = title.toLowerCase();
    const dur = Number(song.duration) || 0;
    if (ch.includes("- topic") || ch.endsWith(" topic") || tl.includes("provided to youtube")) {
      return "topic";
    }
    if (
      tl.includes("#shorts") ||
      tl.includes("#short") ||
      tl.includes("short ver") ||
      tl.includes("1chorus") ||
      tl.includes("1 chorus") ||
      title.includes("ショート") ||
      (dur > 0 && dur <= 65)
    ) {
      return "short";
    }
    if (
      /\b3d\s*live\b|\blive\s*ver\.?\b|\blive\s*clip\b|\blive\s*at\b|\bband\s*live\b|\bconcert\b|\brehearsal\b|ライブ映像|ソロライブ|生誕祭|誕生祭|リハ映像|固定カメラ|定点カメラ|\bfes\.?\b|performance\s*video|the\s*first\s*take|3d\s*showcase/i.test(
        tl
      )
    ) {
      return "live";
    }
    return "mv";
  }

  function renderVersionBadge(song, showMv = false) {
    const kind = getSongVersionKind(song);
    if (kind === "topic") {
      return `<span class="badge badge-ver-topic" title="YouTube Topic 自动发行音频">Topic</span>`;
    }
    if (kind === "live") {
      return `<span class="badge badge-ver-live" title="Live / 现场演出版本">Live</span>`;
    }
    if (kind === "short") {
      return `<span class="badge badge-ver-short" title="短版 / Shorts">Short</span>`;
    }
    return showMv ? `<span class="badge badge-ver-mv">正式 MV</span>` : "";
  }

  function collapseVersionRows(list) {
    const groupMap = new Map();
    if (!state.collapseVersions) {
      return { items: list, groupMap };
    }
    const buckets = new Map();
    const order = [];
    for (const s of list) {
      const vg = s && s.versionGroup ? String(s.versionGroup) : "";
      if (!vg) {
        order.push({ type: "single", song: s });
      } else {
        if (!buckets.has(vg)) {
          buckets.set(vg, []);
          order.push({ type: "group", vg });
        }
        buckets.get(vg).push(s);
      }
    }
    const items = [];
    for (const entry of order) {
      if (entry.type === "single") {
        items.push(entry.song);
        continue;
      }
      const grp = buckets.get(entry.vg) || [];
      if (grp.length === 0) continue;
      const primary = grp.find((x) => x.isPrimaryVersion) || grp[0];
      items.push(primary);
      if (grp.length > 1) {
        const others = grp.filter((x) => x.id !== primary.id);
        groupMap.set(primary.id, { primary, all: [primary, ...others], others });
      }
    }
    return { items, groupMap };
  }

  function openVersionPopover(songId, anchorEl) {
    if (!els.ktvPopover || !anchorEl) return;
    const bundle = latestVersionGroupMap.get(songId);
    if (!bundle || !bundle.all || bundle.all.length < 2) return;

    const itemsHtml = bundle.all
      .map((v, idx) => {
        const url = `https://www.youtube.com/watch?v=${encodeURIComponent(v.id)}`;
        const metaParts = [];
        if (v.channel) metaParts.push(v.channel);
        metaParts.push(`${formatCompactViews(v.views)}播放`);
        if (v.publishDate) metaParts.push(v.publishDate);
        const dur = formatDuration(v.duration);
        if (dur) metaParts.push(dur);
        const verTag = renderVersionBadge(v, true);
        const primaryTag = idx === 0 ? `<span class="badge badge-ver-primary">主版本</span>` : "";
        return `
          <a class="ktv-pop-item" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">
            <div class="ktv-pop-top">
              ${verTag}
              ${primaryTag}
              <span class="ktv-pop-meta">${escapeHtml(metaParts.join(" · "))}</span>
            </div>
            <div class="ktv-pop-title">${escapeHtml(v.title || v.id)}</div>
          </a>
        `;
      })
      .join("");

    const toggleText = state.collapseVersions ? "切为平铺全部版本" : "切回折叠同曲版本";
    els.ktvPopover.innerHTML = `
      <div class="ktv-pop-head">
        <span>同曲版本（共 ${bundle.all.length} 个）</span>
        <button type="button" class="ktv-pop-close" data-ktv-pop-close="1" aria-label="关闭">×</button>
      </div>
      <div class="ktv-pop-list">${itemsHtml}</div>
      <div class="ver-pop-foot">
        <button type="button" class="ver-pop-toggle-btn" data-toggle-flat-versions="1">${toggleText}</button>
      </div>
    `;
    els.ktvPopover.classList.remove("hidden");

    const rect = anchorEl.getBoundingClientRect();
    const popW = Math.min(390, window.innerWidth - 24);
    els.ktvPopover.style.width = `${popW}px`;
    const left = Math.max(12, Math.min(rect.left, window.innerWidth - popW - 12));
    const spaceBelow = window.innerHeight - rect.bottom - 16;
    const popH = els.ktvPopover.offsetHeight || 200;
    const top = spaceBelow >= Math.min(popH, 240) || rect.top < popH + 16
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
    const fmtPct = (t) => (t && t.total ? ((t.exact / t.total) * 100).toFixed(1) : "0.0");
    const tAll = tiers.all || { total: 0, exact: 0, other: 0, missing: 0 };
    const t30 = tiers["30m"] || { total: 0, exact: 0, other: 0, missing: 0 };
    const t10 = tiers["10m"] || { total: 0, exact: 0, other: 0, missing: 0 };
    const expanded = Boolean(state.ktvCovExpanded);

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

    els.ktvCoverageStrip.classList.toggle("is-collapsed", !expanded);
    els.ktvCoverageStrip.innerHTML = `
      <button type="button" class="ktv-cov-summary-bar" data-ktv-cov-toggle="1" aria-expanded="${expanded}">
        <span class="ktv-cov-summary-left">
          <span class="ktv-cov-title">曲库字幕覆盖</span>
          <span class="ktv-cov-brief">
            <span>全库 <strong>${fmtPct(tAll)}%</strong><em>(${tAll.exact}/${tAll.total})</em></span>
            <span class="ktv-cov-sep">·</span>
            <span>30M+ <strong>${fmtPct(t30)}%</strong></span>
            <span class="ktv-cov-sep">·</span>
            <span>10M+ <strong>${fmtPct(t10)}%</strong></span>
          </span>
        </span>
        <span class="ktv-cov-toggle-hint">
          <span>${expanded ? "收起详情" : "展开 5 档详情"}</span>
          <svg class="ktv-cov-chevron" viewBox="0 0 16 16" width="13" height="13" fill="none" aria-hidden="true">
            <path d="M4 6l4 4 4-4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
        </span>
      </button>
      <div class="ktv-cov-details${expanded ? "" : " hidden"}">
        <div class="ktv-cov-top">
          <div class="ktv-cov-legend">
            <span><i class="dot-exact"></i>同版</span>
            <span><i class="dot-other"></i>他版</span>
          </div>
          <button type="button" class="ktv-gap-jump" data-open-gap-min="10000000">去主榜看 10M+ 缺口</button>
        </div>
        <div class="ktv-tier-grid">${cells.join("")}</div>
      </div>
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
    const versionBadge = renderVersionBadge(song, false);
    const extraVersions = Array.isArray(opts.extraVersions) ? opts.extraVersions : [];
    const versionGroupBtn =
      extraVersions.length > 0
        ? `<button type="button" class="badge badge-ver-group" data-ver-pop="${escapeHtml(song.id)}" title="查看同曲其他 ${extraVersions.length} 个版本">+${extraVersions.length} 版本</button>`
        : "";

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
            ${versionBadge}
            ${versionGroupBtn}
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
    const rawList = getFilteredRankingSongs();
    const { items: list, groupMap } = collapseVersionRows(rawList);
    latestVersionGroupMap = groupMap;
    const total = list.length;
    const slice = list.slice(0, state.visibleCount);

    const isCollabTab = state.tab === "collab";
    els.collabFilter.classList.toggle("hidden", isCollabTab);
    els.collabTypeFilter.classList.toggle("hidden", !isCollabTab);
    if (els.versionModeFilter) {
      els.versionModeFilter.value = state.collapseVersions ? "collapse" : "flat";
    }

    const secondaryFilterCount =
      (state.branch !== "ALL" ? 1 : 0) +
      (!isCollabTab && state.collab !== "ALL" ? 1 : 0) +
      (isCollabTab && state.collabType !== "ALL" ? 1 : 0) +
      (state.ktvStatus !== "ALL" ? 1 : 0) +
      (state.minViews > 0 ? 1 : 0) +
      (!state.collapseVersions ? 1 : 0);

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

    const collapsedExtra = rawList.length - list.length;
    els.rankingSummary.textContent =
      collapsedExtra > 0
        ? `找到 ${total.toLocaleString()} 首（另折叠 ${collapsedExtra.toLocaleString()} 个同曲版本）`
        : `找到 ${total.toLocaleString()} 首`;

    if (slice.length === 0) {
      els.songList.innerHTML = `<div class="empty-state">没找到相关歌曲</div>`;
      els.paginationBar.classList.add("hidden");
      return;
    }

    els.songList.innerHTML = slice
      .map((song, idx) => {
        const bundle = groupMap.get(song.id);
        return renderSongRow(song, idx + 1, { extraVersions: bundle ? bundle.others : [] });
      })
      .join("");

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
      const soloRaw = sortSongList(
        state.data.songs
          .filter((s) => !s.isCollab && s.soloMember === m.id)
          .filter((s) => (state.memberSubtype === "all" ? true : s.type === state.memberSubtype))
          .filter((s) => (state.memberSoloKtv === "ALL" ? true : getSongKtvInfo(s.id).status === state.memberSoloKtv))
          .filter((s) => matchesMultiKeywords(s._searchKey || "", state.memberSongSearch)),
        state.memberSoloSort
      );
      const { items: soloSongs, groupMap: soloGroupMap } = collapseVersionRows(soloRaw);
      latestVersionGroupMap = soloGroupMap;

      const soloCollapsed = soloRaw.length - soloSongs.length;
      els.memberSoloCountHint.textContent =
        soloCollapsed > 0 ? `${soloSongs.length} 首（+${soloCollapsed} 版本）` : `${soloSongs.length} 首`;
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
          .map((song, idx) => {
            const bundle = soloGroupMap.get(song.id);
            return renderSongRow(song, idx + 1, {
              hideSelfMemberId: m.id,
              extraVersions: bundle ? bundle.others : [],
            });
          })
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

      const filteredCollabsRaw = sortSongList(
        allMemberCollabs
          .filter((s) => (state.memberCollabSubtype === "all" ? true : s.type === state.memberCollabSubtype))
          .filter((s) => (state.memberCollabKtv === "ALL" ? true : getSongKtvInfo(s.id).status === state.memberCollabKtv))
          .filter((s) => matchesMultiKeywords(s._searchKey || "", state.memberCollabSearch)),
        state.memberCollabSort
      );
      const { items: filteredCollabs, groupMap: collabGroupMap } = collapseVersionRows(filteredCollabsRaw);
      latestVersionGroupMap = collabGroupMap;

      const collabCollapsed = filteredCollabsRaw.length - filteredCollabs.length;
      els.memberCollabCountHint.textContent =
        collabCollapsed > 0 ? `${filteredCollabs.length} 首（+${collabCollapsed} 版本）` : `${filteredCollabs.length} 首`;

      if (filteredCollabs.length === 0) {
        els.memberCollabList.innerHTML = `<div class="empty-state">暂无匹配合作曲</div>`;
      } else {
        els.memberCollabList.innerHTML = filteredCollabs
          .map((song, idx) => {
            const bundle = collabGroupMap.get(song.id);
            return renderSongRow(song, idx + 1, { extraVersions: bundle ? bundle.others : [] });
          })
          .join("");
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

  let ktvModalEl = null;
  let ktvCoverageReverseCache = null;

  function getKtvCoverageReverseMap() {
    const cov = window.__HOLO_KTV_COVERAGE__;
    if (ktvCoverageReverseCache && ktvCoverageReverseCache.ref === cov) {
      return ktvCoverageReverseCache.map;
    }
    const map = new Map(); // bvid -> { exactSongIds: Set, otherSongIds: Set }
    const bySong = (cov && cov.bySong) || {};
    for (const [songId, entry] of Object.entries(bySong)) {
      if (!entry) continue;
      for (const bvid of (entry.exact || [])) {
        if (!map.has(bvid)) map.set(bvid, { exactSongIds: new Set(), otherSongIds: new Set() });
        map.get(bvid).exactSongIds.add(songId);
      }
      for (const bvid of (entry.other || [])) {
        if (!map.has(bvid)) map.set(bvid, { exactSongIds: new Set(), otherSongIds: new Set() });
        map.get(bvid).otherSongIds.add(songId);
      }
    }
    ktvCoverageReverseCache = { ref: cov, map };
    return map;
  }

  function extractKtvCoreTitle(rawTitle, singerIds = [], groupIds = []) {
    let t = String(rawTitle || "").normalize("NFKC");
    // 去掉所有方括号标签（如 【纯k自用】【ニコカラ】【on vocal】【中日字幕】【カラオケ】）
    t = t.replace(/【[^】]*】|\[[^\]]*\]/g, " ");
    // 去掉圆括号里的 vocal / ktv / 字幕 / 伴奏 / ver 修饰
    t = t.replace(/[（(][^）)]*(?:on\s*vocal|off\s*vocal|vocal|ktv|纯k|純k|伴奏|字幕|假名|罗马音|羅馬音|中日|双语|雙語|ニコカラ|カラオケ|cover|original|live|ver\.?|mv|full|short|练歌|練歌|跟唱|纯享|純享|合集|4k|hd|60fps)[^）)]*[）)]/gi, " ");
    // 去掉常见的 vocal / ktv 裸词
    t = t.replace(/\b(?:on\s*[&/／]\s*off\s*vocal|on\s*vocal|off\s*vocal|ktv|karaoke|offvocal|onvocal|cover|covered\s*by|original|official|mv|pv|live\s*ver\.?|ver\.?|hololive|ホロライブ)\b/gi, " ");
    t = t.replace(/ニコカラ|カラオケ|纯k自用|純k自用|纯k|純k|伴奏|中日双语|中日雙語|中日字幕|中文字幕|双语字幕|雙語字幕|动态歌词|動態歌詞|特效字幕|歌词字幕|歌詞字幕|罗马音|羅馬音|平假名|假名|注音|练歌|練歌|跟唱|纯享|純享|歌ってみた|翻唱|原曲|自用|全曲|高音质|无损/gi, " ");

    // 去掉该条视频已知演唱者与组合名，减少「歌手 - 歌名」与「歌名 / 歌手」差异
    const removeTokens = [];
    for (const mid of (singerIds || [])) {
      const m = state.membersById.get(mid);
      if (m) {
        if (m.name) removeTokens.push(m.name);
        if (m.zhName) removeTokens.push(m.zhName);
      }
    }
    for (const g of (groupIds || [])) {
      if (g) removeTokens.push(g);
    }
    // 补充常见日文成员全名（按长度降序优先移除）
    const jpHints = [
      "星街すいせい", "宝鐘マリン", "さくらみこ", "白上フブキ", "湊あくあ", "兎田ぺこら",
      "常闇トワ", "角巻わため", "天音かなた", "猫又おかゆ", "戌神ころね", "大神ミオ",
      "大空スバル", "百鬼あやめ", "紫咲シオン", "癒月ちょこ", "不知火フレア", "白銀ノエル",
      "雪花ラミィ", "桃鈴ねね", "獅白ぼたん", "尾丸ポルカ", "鷹嶺ルイ", "沙花叉クロヱ",
      "博衣こより", "風真いろは", "ラプラス・ダークネス", "ラプラス", "ときのそら", "ロボ子さん",
      "夏色まつり", "赤井はあと", "アキ・ローゼンタール", "姫森ルーナ", "音乃瀬奏", "一条莉々華",
      "儒烏風亭らでん", "轟はじめ", "火威青", "響咲リオナ", "虎金妃笑虎", "水宮枢",
      "輪堂千速", "綺々羅々ヴィヴィ", "森カリオペ", "小鳥遊キアラ", "がうる・ぐら",
      "こぼ・かなえる", "ムーナ・ホシノヴァ", "ハコス・ベールズ",
      "こぼ", "すいせい", "ぺこら", "あくあ", "わため", "おかゆ", "ころね",
      "フブキ", "クロヱ", "こより", "はあちゃま", "ラミィ", "ぼたん", "ポルカ"
    ];
    for (const jp of jpHints) removeTokens.push(jp);

    removeTokens.sort((a, b) => b.length - a.length);
    for (const tok of removeTokens) {
      if (!tok || tok.length < 2) continue;
      const esc = tok.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      t = t.replace(new RegExp(esc, "gi"), " ");
    }

    const cleanedDisplay = t.replace(/^[\s\-–—_/／|｜·•・:：,，'"「」『』]+|[\s\-–—_/／|｜·•・:：,，'"「」『』]+$/g, "").replace(/\s+/g, " ").trim();
    const normKey = cleanedDisplay
      .toLowerCase()
      .replace(/[\s\-–—_/／|｜·•・!！?？,，。.：:；;'"“”‘’()（）\[\]【】「」『』\\~～♡♥☆★]+/g, "");
    return { display: cleanedDisplay || String(rawTitle || "").trim(), key: normKey };
  }

  function getKtvLangVersionTag(video) {
    const rawTitle = String((video && video.title) || "");
    // 先剥离分部名称，避免将 "hololive English -Advent-" 误判为英文填词/双语
    const titleNoBranch = rawTitle.replace(/hololive\s+english|hololive\s+en\b/gi, " ");

    // 1. 明确标注双语/混合演唱时的轻量例外标优先（避免 "JP/EN ver." 被拆成单语填词；并剔除纯字幕翻译说明）
    const titleNoSubNote = titleNoBranch.replace(
      /(?:中日|中英|日中|英中|逐字|中字)?(?:双语|雙語)(?:字幕|歌词|歌詞|卡拉ok|ktv|lrc|spl)|spl\s*逐字(?:双语|雙語)|(?:双语|雙語)\s*字幕/gi,
      " "
    );
    const isExplicitBilingual =
      /日英(?:双语|雙語|混合|混唱|版|ver\.?)|英日(?:双语|雙語|混合|混唱|版|ver\.?)|中日英|中英日|英日中|日英中|多语种|多語種|多语言版|多語言版|(?:双语|雙語)(?:版|演唱|翻唱|合唱|混合|混唱|ver\.?|version|cover)|\bbilingual\b|(?:jp\s*[\/&+×]\s*en|en\s*[\/&+×]\s*jp)(?:\s*(?:ver\.?|version|mix|cover))?|\b(?:jp|en)\s*mix\b|混语|混語/i.test(
        titleNoSubNote
      );
    if (isExplicitBilingual) {
      return { label: "双语/混合", key: "bilingual", isLyricAdapt: false, cls: "ktv-lang-bilingual" };
    }

    // 2. 仅识别标题中显式写明的填词 / 改词 / 跨语种翻唱版本
    const isEnAdapt =
      /英语填词|英語填詞|英文填词|英文填詞|英词|英詞|英語詞|英文改词|英语改词|英译翻唱|英文版填词|英语版填词|英文翻唱|英语翻唱|英語カバー|英語\s*ver\.?|english\s*(?:ver\.?|version|cover|lyrics|adapt|fandub|dub)|\ben\s*(?:ver\.?|version|cover)\b/i.test(
        titleNoBranch
      );
    const isJaAdapt =
      /日语填词|日語填詞|日文填词|日文填詞|日词|日詞|日本語詞|日文改词|日语改词|日译翻唱|日语版填词|日文版填词|日本語\s*(?:ver\.?|version|カバー|訳)|japanese\s*(?:ver\.?|version|cover|lyrics)|\bjp\s*(?:ver\.?|version|cover)\b/i.test(
        titleNoBranch
      );

    if (isEnAdapt && isJaAdapt) {
      return { label: "双语/混合", key: "bilingual", isLyricAdapt: true, cls: "ktv-lang-bilingual" };
    }
    if (isEnAdapt) {
      return { label: "英语填词", key: "en_adapt", isLyricAdapt: true, cls: "ktv-lang-en-adapt" };
    }
    if (isJaAdapt) {
      return { label: "日语填词", key: "ja_adapt", isLyricAdapt: true, cls: "ktv-lang-ja-adapt" };
    }

    // 标题只写了泛“填词/改词”时，仅当同时有明确英/日语词才归类，否则不显示
    if (/填词|填詞|改词|改詞/.test(titleNoBranch)) {
      const hasEnWord = /英语|英文|英語|english/i.test(titleNoBranch);
      const hasJaWord = /日语|日文|日本語|japanese/i.test(titleNoBranch);
      if (hasEnWord && hasJaWord) {
        return { label: "双语/混合", key: "bilingual", isLyricAdapt: true, cls: "ktv-lang-bilingual" };
      }
      if (hasEnWord) {
        return { label: "英语填词", key: "en_adapt", isLyricAdapt: true, cls: "ktv-lang-en-adapt" };
      }
      if (hasJaWord) {
        return { label: "日语填词", key: "ja_adapt", isLyricAdapt: true, cls: "ktv-lang-ja-adapt" };
      }
      return null;
    }

    // 其余常规曲目不猜测原版语种，默认不显示语种标签
    return null;
  }

  function parseKtvVersionLabel(video, matchedSongs) {
    const title = String(video.title || "");
    const tl = title.toLowerCase();
    if (/the\s*first\s*take/i.test(tl)) return "THE FIRST TAKE";
    if (/生誕祭|誕生祭|birthday\s*live/i.test(title)) return "生诞祭 Live ver.";
    if (/周年.*live|anniversary.*live|\bfes\.?\b/i.test(tl)) return "纪念 / Fes Live ver.";
    if (/\b3d\s*live\b|3dライブ/i.test(tl)) return "3D Live ver.";
    if (/\blive\b|ライブ|现场|現場|演唱会|演唱會|歌切/i.test(tl)) return "Live ver.";
    if (/acoustic|钢琴|鋼琴|piano|弹唱|弾き語り|不插电/i.test(tl)) return "Acoustic / 伴奏改编";
    if (/remix|arrange|アレンジ/i.test(tl)) return "Remix / 改编版";
    if (/short\s*ver|1\s*chorus|shorts|ショート/i.test(tl)) return "Short ver.";

    // 结合主曲库类型或标题关键词区分 原创录音室 / Cover
    const hasCoverSong = (matchedSongs || []).some((s) => s && s.type === "cover");
    const hasOrigSong = (matchedSongs || []).some((s) => s && s.type === "original");
    if (hasCoverSong || /cover|翻唱|歌ってみた|うたってみた|カバー/i.test(tl)) {
      return "录音室 / Cover";
    }
    if (hasOrigSong) {
      return "录音室 / 原创曲";
    }
    return "录音室 / Cover";
  }

  function parseKtvVocalTags(video) {
    const title = String(video.title || "");
    const tl = title.toLowerCase();
    const hasOn = /\bon[\s_-]*vocal\b|有原唱|含原唱|原唱版|跟唱版|导唱/i.test(title);
    const hasOff = /\boff[\s_-]*vocal\b|无原唱|无人声|去人声/i.test(title);
    const hasBoth = /on\s*[&＆/／+＋・]\s*off\s*vocal|off\s*[&＆/／+＋・]\s*on\s*vocal|双轨|雙軌/i.test(title);
    const hasInst = /伴奏|instrumental|\binst\.?\b|カラオケ音源/i.test(title);
    const hasPureK = /纯k|純k|纯享k/i.test(title);

    const tags = [];
    if (hasBoth || (hasOn && hasOff)) {
      tags.push({ label: "on vocal", cls: "ktv-vocal-on" });
      tags.push({ label: "off vocal", cls: "ktv-vocal-off" });
    } else {
      if (hasOn) tags.push({ label: "on vocal", cls: "ktv-vocal-on" });
      if (hasOff) tags.push({ label: "off vocal", cls: "ktv-vocal-off" });
    }
    if (hasInst && !tags.some((x) => x.label === "off vocal")) {
      tags.push({ label: "伴奏", cls: "ktv-vocal-inst" });
    }
    if (hasPureK) {
      tags.push({ label: "纯K", cls: "ktv-vocal-purek" });
    }
    if (tags.length === 0) {
      tags.push({ label: "未注明", cls: "ktv-vocal-unknown" });
    }
    return tags;
  }

  function collectKtvVersionGroup(clickedBvid) {
    const ktv = window.__HOLO_KTV_DATA__ || { uploaders: [], videos: [] };
    const allVideos = getPublishedKtvVideos();
    const clicked = allVideos.find((v) => v.bvid === clickedBvid);
    if (!clicked) return null;

    const cov = window.__HOLO_KTV_COVERAGE__;
    const bySong = (cov && cov.bySong) || {};
    const revMap = getKtvCoverageReverseMap();
    const revInfo = revMap.get(clickedBvid);

    const matchedSongIds = new Set();
    const candidateBvids = new Set([clickedBvid]);

    // 1. 优先汇总 coverage exact 映射的同曲全部 KTV 视频
    if (revInfo && revInfo.exactSongIds.size > 0) {
      for (const sid of revInfo.exactSongIds) {
        matchedSongIds.add(sid);
        const entry = bySong[sid];
        if (entry && Array.isArray(entry.exact)) {
          for (const b of entry.exact) candidateBvids.add(b);
        }
      }
    }

    // 2. 同时按「规范化曲名 + 演唱者/组合」聚合（覆盖库外曲与映射未归并的同曲多版本）
    const clickedCore = extractKtvCoreTitle(clicked.title, clicked.singerIds, clicked.groupIds);
    const clickedPerfKey = [
      ...(clicked.singerIds || []).slice().sort(),
      ...(clicked.groupIds || []).map((g) => `g:${g}`).sort(),
    ].join("|");

    if (clickedCore.key.length >= 2) {
      for (const v of allVideos) {
        if (candidateBvids.has(v.bvid)) continue;
        const vPerfKey = [
          ...(v.singerIds || []).slice().sort(),
          ...(v.groupIds || []).map((g) => `g:${g}`).sort(),
        ].join("|");
        if (clickedPerfKey !== vPerfKey) continue;
        const vCore = extractKtvCoreTitle(v.title, v.singerIds, v.groupIds);
        if (vCore.key && vCore.key === clickedCore.key) {
          candidateBvids.add(v.bvid);
        }
      }
    }

    const byBvid = new Map(allVideos.map((v) => [v.bvid, v]));
    const items = Array.from(candidateBvids)
      .map((b) => byBvid.get(b))
      .filter(Boolean);

    // 默认按播放量降序（同播放量再按发布日期降序），不强制置顶站长
    items.sort((a, b) => {
      const vd = (Number(b.views) || 0) - (Number(a.views) || 0);
      if (vd !== 0) return vd;
      const dd = normalizeKtvDate(b.publishDate).localeCompare(normalizeKtvDate(a.publishDate));
      if (dd !== 0) return dd;
      return String(a.bvid || "").localeCompare(String(b.bvid || ""));
    });

    const songsMap = new Map(((state.data && state.data.songs) || []).map((s) => [s.id, s]));
    const matchedSongs = Array.from(matchedSongIds).map((id) => songsMap.get(id)).filter(Boolean);
    const isOutOfCatalog = matchedSongs.length === 0;

    return {
      clicked,
      items,
      matchedSongs,
      isOutOfCatalog,
      headingTitle: matchedSongs[0] ? matchedSongs[0].title : (clickedCore.display || clicked.title),
      uploaders: ktv.uploaders || [],
    };
  }

  function ensureKtvVersionModal() {
    if (ktvModalEl) return ktvModalEl;
    const el = document.createElement("div");
    el.id = "ktvVersionModal";
    el.className = "ktv-modal hidden";
    el.setAttribute("role", "dialog");
    el.setAttribute("aria-modal", "true");
    el.setAttribute("aria-labelledby", "ktvModalTitle");
    document.body.appendChild(el);
    ktvModalEl = el;
    return el;
  }

  let activeKtvModalBundle = null;
  let activeKtvModalLangFilter = "ALL"; // ALL | plain | en_adapt | ja_adapt | bilingual
  let activeKtvPreviewBvid = "";

  function closeKtvVersionModal() {
    if (!ktvModalEl || ktvModalEl.classList.contains("hidden")) return;
    ktvModalEl.classList.add("hidden");
    ktvModalEl.innerHTML = "";
    activeKtvModalBundle = null;
    activeKtvModalLangFilter = "ALL";
    activeKtvPreviewBvid = "";
    document.body.classList.remove("ktv-modal-open");
  }

  function updateKtvMultiPreview(bvid) {
    if (!activeKtvModalBundle || !ktvModalEl || !bvid) return;
    const { items, matchedSongs, uploaders } = activeKtvModalBundle;
    const v = items.find((item) => item && item.bvid === bvid);
    if (!v) return;
    activeKtvPreviewBvid = bvid;

    const ownerUids = new Set(uploaders.filter((u) => u && u.isOwner).map((u) => String(u.uid)));
    const url = v.url || `https://www.bilibili.com/video/${encodeURIComponent(v.bvid)}/`;
    const cover = String(v.cover || "").replace(/^http:\/\//i, "https://");
    const dur = typeof v.duration === "number" ? formatDuration(v.duration) : (v.duration || "");
    const pubDate = normalizeKtvDate(v.publishDate);
    const upName = v.uploader || `UID ${v.uid}`;
    const isOwner = ownerUids.has(String(v.uid));
    const langTag = getKtvLangVersionTag(v);
    const langTagHtml = langTag ? `<span class="ktv-lang-tag ${langTag.cls}">【${escapeHtml(langTag.label)}】</span>` : "";
    const versionLabel = parseKtvVersionLabel(v, matchedSongs);

    const linkEl = ktvModalEl.querySelector("#ktvPreviewLink");
    const imgEl = ktvModalEl.querySelector("#ktvPreviewImg");
    const durEl = ktvModalEl.querySelector("#ktvPreviewDur");
    const capEl = ktvModalEl.querySelector("#ktvPreviewCaption");
    const reportEl = ktvModalEl.querySelector("#ktvModalReportLink");
    const hideBtnEl = ktvModalEl.querySelector("#ktvModalHideBtn");
    const rejectBtnEl = ktvModalEl.querySelector("#ktvModalRejectBtn");

    if (linkEl) {
      linkEl.href = url;
      linkEl.setAttribute("aria-label", `前往 B 站观看 ${v.title || v.bvid}`);
    }
    if (reportEl) {
      reportEl.href = buildKtvReportUrl(v);
      reportEl.title = `反馈 ${v.bvid} 非 KTV 或信息有误`;
    }
    if (hideBtnEl) {
      hideBtnEl.setAttribute("data-ktv-user-hide", v.bvid);
      hideBtnEl.title = `仅在当前浏览器隐藏 ${v.bvid}`;
    }
    if (rejectBtnEl) {
      rejectBtnEl.setAttribute("data-ktv-admin-reject", v.bvid);
      rejectBtnEl.title = `暂存全站剔除 ${v.bvid} 到 rejected_bvids`;
    }
    if (imgEl && cover) {
      imgEl.src = cover;
      imgEl.alt = v.title || "";
    }
    if (durEl) {
      durEl.textContent = dur;
      durEl.classList.toggle("hidden", !dur);
    }
    if (capEl) {
      capEl.innerHTML = `
        <div class="ktv-preview-badges">
          ${langTagHtml}
          <span class="ktv-preview-ver">${escapeHtml(versionLabel)}</span>
        </div>
        <div class="ktv-preview-title" title="${escapeHtml(v.title)}">${escapeHtml(v.title)}</div>
        <div class="ktv-preview-meta">
          <span>来源：${escapeHtml(upName)}${isOwner ? ' <span class="ktv-owner-tag">站长</span>' : ""}</span>
          <span>${ICONS.play}${formatCompactViews(v.views || 0)}${pubDate ? ` · ${escapeHtml(pubDate)}` : ""}</span>
        </div>
      `;
    }

    ktvModalEl.querySelectorAll(".ktv-modal-item[data-ktv-preview-bvid]").forEach((row) => {
      row.classList.toggle("is-preview-active", row.getAttribute("data-ktv-preview-bvid") === bvid);
    });
    ktvModalEl.querySelectorAll(".ktv-preview-thumb-btn[data-ktv-preview-bvid]").forEach((btn) => {
      const btnCover = btn.getAttribute("data-ktv-preview-cover") || "";
      btn.classList.toggle("active", Boolean(btnCover && btnCover === cover) || btn.getAttribute("data-ktv-preview-bvid") === bvid);
    });
  }

  function renderKtvVersionModalContent() {
    if (!activeKtvModalBundle || !ktvModalEl) return;
    const { clicked, items, matchedSongs, isOutOfCatalog, headingTitle, uploaders } = activeKtvModalBundle;
    const ownerUids = new Set(uploaders.filter((u) => u && u.isOwner).map((u) => String(u.uid)));

    const leadMemberId = (clicked.singerIds && clicked.singerIds[0]) || "";
    const accentColor = leadMemberId ? getMemberColor(leadMemberId) : "";
    const accentStyle = accentColor ? ` style="--ktv-modal-accent:${escapeHtml(accentColor)}"` : "";

    const singerNames = (clicked.singerIds || [])
      .map((id) => state.membersById.get(id))
      .filter(Boolean)
      .map((m) => m.zhName || m.name);
    const groupNames = clicked.groupIds || [];
    const performerLine = [...groupNames, ...singerNames].slice(0, 5).join(" / ");

    const outOfCatalogHtml = isOutOfCatalog
      ? `<div class="ktv-modal-notice" role="status">库外 / 主曲库暂未收录该正式翻唱或原曲，仍可直接前往 B 站观看</div>`
      : "";

    // ===== 情况 A：单曲单来源（1 条）— 垂直大封面海报布局 =====
    if (items.length === 1) {
      const v = items[0];
      const url = v.url || `https://www.bilibili.com/video/${encodeURIComponent(v.bvid)}/`;
      const spaceUrl = `https://space.bilibili.com/${encodeURIComponent(v.uid)}`;
      const cover = String(v.cover || "").replace(/^http:\/\//i, "https://");
      const dur = typeof v.duration === "number" ? formatDuration(v.duration) : (v.duration || "");
      const pubDate = normalizeKtvDate(v.publishDate);
      const upName = v.uploader || `UID ${v.uid}`;
      const isOwner = ownerUids.has(String(v.uid));
      const langTag = getKtvLangVersionTag(v);
      const langTagHtml = langTag ? `<span class="ktv-lang-tag ${langTag.cls}">【${escapeHtml(langTag.label)}】</span>` : "";
      const versionLabel = parseKtvVersionLabel(v, matchedSongs);
      const vocalTags = parseKtvVocalTags(v);
      const vocalHtml = vocalTags
        .map((t) => `<span class="ktv-vocal-tag ${t.cls}">${escapeHtml(t.label)}</span>`)
        .join("");
      const showRawSub = v.title && v.title.trim() !== headingTitle.trim();

      ktvModalEl.innerHTML = `
        <div class="ktv-modal-backdrop" data-ktv-modal-close="1"></div>
        <div class="ktv-modal-card is-single" role="document"${accentStyle}>
          <button type="button" class="ktv-modal-float-close" data-ktv-modal-close="1" title="关闭 (Esc)" aria-label="关闭弹窗">×</button>
          <a class="ktv-single-poster" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer" aria-label="前往 B 站观看 ${escapeHtml(v.title)}">
            ${cover ? `<img src="${escapeHtml(cover)}" alt="${escapeHtml(v.title)}" referrerpolicy="no-referrer" />` : ""}
            ${dur ? `<span class="ktv-poster-dur">${escapeHtml(dur)}</span>` : ""}
            <span class="ktv-poster-jump">${ICONS.play}<span>前往 B 站观看</span></span>
          </a>
          <div class="ktv-single-body">
            ${outOfCatalogHtml}
            <div class="ktv-single-content">
              <div class="ktv-single-head">
                <h3 id="ktvModalTitle" class="ktv-single-title">${escapeHtml(headingTitle)}</h3>
                ${performerLine ? `<div class="ktv-single-performer">${escapeHtml(performerLine)}</div>` : ""}
                ${showRawSub ? `<div class="ktv-single-raw-title" title="${escapeHtml(v.title)}">${escapeHtml(v.title)}</div>` : ""}
              </div>
              <div class="ktv-modal-field-row">
                ${langTagHtml}
                <span class="ktv-modal-ver">version：<strong>${escapeHtml(versionLabel)}</strong></span>
                <div class="ktv-modal-vocals">${vocalHtml}</div>
              </div>
              <div class="ktv-single-foot">
                <div class="ktv-single-meta-stack">
                  <div class="ktv-modal-author-row">
                    <span class="ktv-modal-author-label">来源：</span>
                    <a class="ktv-modal-up-link" href="${escapeHtml(spaceUrl)}" target="_blank" rel="noopener noreferrer">${escapeHtml(upName)}</a>
                    ${isOwner ? '<span class="ktv-owner-tag">站长</span>' : ""}
                  </div>
                  <div class="ktv-modal-stats">
                    <span>${ICONS.play}${formatCompactViews(v.views || 0)} 播放</span>
                    ${pubDate ? `<span>${ICONS.calendar}${escapeHtml(pubDate)}</span>` : ""}
                    ${dur ? `<span>时长 ${escapeHtml(dur)}</span>` : ""}
                  </div>
                </div>
                <a class="ktv-modal-go-btn is-lg" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer" aria-label="前往 B 站观看 ${escapeHtml(v.title)}">
                  <span>去 B 站</span>
                  ${ICONS.external}
                </a>
              </div>
              <div class="ktv-report-row">
                <div class="ktv-modal-foot-actions">
                  <button type="button" class="ktv-foot-act-btn" data-ktv-user-hide="${escapeHtml(v.bvid)}" title="仅在当前浏览器隐藏 ${escapeHtml(v.bvid)}">对我隐藏</button>
                  ${
                    state.ktvAdminMode
                      ? `<button type="button" class="ktv-foot-act-btn is-danger" data-ktv-admin-reject="${escapeHtml(v.bvid)}" title="暂存全站剔除 ${escapeHtml(v.bvid)} 到 rejected_bvids">全站剔除</button>`
                      : ""
                  }
                </div>
                <a class="ktv-report-link" href="${escapeHtml(buildKtvReportUrl(v))}" target="_blank" rel="noopener noreferrer" title="反馈 ${escapeHtml(v.bvid)} 非 KTV 或信息有误">报错 / 非 KTV</a>
              </div>
            </div>
          </div>
        </div>
      `;
      return;
    }

    // ===== 情况 B：多来源 / 多版本（>= 2 条）— 左右分栏布局 =====
    const enriched = items.map((v) => ({
      video: v,
      langTag: getKtvLangVersionTag(v),
      versionLabel: parseKtvVersionLabel(v, matchedSongs),
      vocalTags: parseKtvVocalTags(v),
    }));

    const distinctLangKeys = new Set(enriched.map((x) => (x.langTag ? x.langTag.key : "plain")));
    const plainCount = enriched.filter((x) => !x.langTag).length;
    const enAdaptCount = enriched.filter((x) => x.langTag && x.langTag.key === "en_adapt").length;
    const jaAdaptCount = enriched.filter((x) => x.langTag && x.langTag.key === "ja_adapt").length;
    const bilingualCount = enriched.filter((x) => x.langTag && x.langTag.key === "bilingual").length;
    const showLangPills = distinctLangKeys.size >= 2 && enAdaptCount + jaAdaptCount + bilingualCount > 0;

    const filtered = enriched.filter((x) => {
      if (activeKtvModalLangFilter === "plain") return !x.langTag;
      if (activeKtvModalLangFilter === "en_adapt") return Boolean(x.langTag && x.langTag.key === "en_adapt");
      if (activeKtvModalLangFilter === "ja_adapt") return Boolean(x.langTag && x.langTag.key === "ja_adapt");
      if (activeKtvModalLangFilter === "bilingual") return Boolean(x.langTag && x.langTag.key === "bilingual");
      return true;
    });

    // 确保当前预览项有效（优先当前点击/预览项，其次当前筛选结果第 1 条）
    const activeInFiltered = filtered.find((x) => x.video.bvid === activeKtvPreviewBvid);
    const previewEntry = activeInFiltered || filtered[0] || enriched[0];
    activeKtvPreviewBvid = previewEntry.video.bvid;

    // 统计同组不重复封面（仅 2~3 张时附一排紧凑切换缩略图；超过 3 张或仅 1 张只保留当前大图）
    const distinctCoverEntries = [];
    const seenCoverUrls = new Set();
    for (const entry of enriched) {
      const cu = String(entry.video.cover || "").replace(/^http:\/\//i, "https://");
      if (cu && !seenCoverUrls.has(cu)) {
        seenCoverUrls.add(cu);
        distinctCoverEntries.push({ bvid: entry.video.bvid, cover: cu, uploader: entry.video.uploader || "" });
      }
    }
    const thumbStripHtml =
      distinctCoverEntries.length >= 2 && distinctCoverEntries.length <= 3
        ? `
          <div class="ktv-preview-thumbs" role="group" aria-label="切换预览封面">
            ${distinctCoverEntries
              .map(
                (c, i) => `
                  <button type="button" class="ktv-preview-thumb-btn${c.bvid === activeKtvPreviewBvid ? " active" : ""}" data-ktv-preview-bvid="${escapeHtml(c.bvid)}" data-ktv-preview-cover="${escapeHtml(c.cover)}" title="预览封面 ${i + 1}${c.uploader ? `（${escapeHtml(c.uploader)}）` : ""}">
                    <img src="${escapeHtml(c.cover)}" alt="" referrerpolicy="no-referrer" />
                  </button>
                `
              )
              .join("")}
          </div>
        `
        : "";

    let langFilterHtml = "";
    if (showLangPills) {
      const pills = [
        `<button type="button" class="ktv-lang-pill${activeKtvModalLangFilter === "ALL" ? " active" : ""}" data-ktv-lang-filter="ALL">全部 ${enriched.length}</button>`,
      ];
      if (plainCount > 0) {
        pills.push(
          `<button type="button" class="ktv-lang-pill${activeKtvModalLangFilter === "plain" ? " active" : ""}" data-ktv-lang-filter="plain">常规 ${plainCount}</button>`
        );
      }
      if (enAdaptCount > 0) {
        pills.push(
          `<button type="button" class="ktv-lang-pill${activeKtvModalLangFilter === "en_adapt" ? " active" : ""}" data-ktv-lang-filter="en_adapt">英语填词 ${enAdaptCount}</button>`
        );
      }
      if (jaAdaptCount > 0) {
        pills.push(
          `<button type="button" class="ktv-lang-pill${activeKtvModalLangFilter === "ja_adapt" ? " active" : ""}" data-ktv-lang-filter="ja_adapt">日语填词 ${jaAdaptCount}</button>`
        );
      }
      if (bilingualCount > 0) {
        pills.push(
          `<button type="button" class="ktv-lang-pill${activeKtvModalLangFilter === "bilingual" ? " active" : ""}" data-ktv-lang-filter="bilingual">双语/混合 ${bilingualCount}</button>`
        );
      }
      langFilterHtml = `<div class="ktv-modal-lang-bar" role="group" aria-label="按填词与双语版本筛选">${pills.join("")}</div>`;
    }

    const rowsHtml =
      filtered.length === 0
        ? `<div class="empty-state" style="padding:28px 16px;">当前版本筛选下暂无条目</div>`
        : filtered
            .map(({ video: v, langTag, versionLabel, vocalTags }) => {
              const url = v.url || `https://www.bilibili.com/video/${encodeURIComponent(v.bvid)}/`;
              const spaceUrl = `https://space.bilibili.com/${encodeURIComponent(v.uid)}`;
              const upName = v.uploader || `UID ${v.uid}`;
              const isOwner = ownerUids.has(String(v.uid));
              const pubDate = normalizeKtvDate(v.publishDate);
              const dur = typeof v.duration === "number" ? formatDuration(v.duration) : (v.duration || "");
              const isPreviewActive = v.bvid === activeKtvPreviewBvid;
              const langTagHtml = langTag
                ? `<span class="ktv-lang-tag ${langTag.cls}">【${escapeHtml(langTag.label)}】</span>`
                : "";
              const vocalHtml = vocalTags
                .map((t) => `<span class="ktv-vocal-tag ${t.cls}">${escapeHtml(t.label)}</span>`)
                .join("");

              return `
                <div class="ktv-modal-item${isPreviewActive ? " is-preview-active" : ""}" data-ktv-preview-bvid="${escapeHtml(v.bvid)}">
                  <div class="ktv-modal-item-main">
                    <div class="ktv-modal-field-row">
                      ${langTagHtml}
                      <span class="ktv-modal-ver">version：<strong>${escapeHtml(versionLabel)}</strong></span>
                      <div class="ktv-modal-vocals">${vocalHtml}</div>
                    </div>
                    <div class="ktv-modal-author-row">
                      <span class="ktv-modal-author-label">来源：</span>
                      <a class="ktv-modal-up-link" href="${escapeHtml(spaceUrl)}" target="_blank" rel="noopener noreferrer">${escapeHtml(upName)}</a>
                      ${isOwner ? '<span class="ktv-owner-tag">站长</span>' : ""}
                    </div>
                    <div class="ktv-modal-raw-title" title="${escapeHtml(v.title)}">${escapeHtml(v.title)}</div>
                    <div class="ktv-modal-stats">
                      <span>${ICONS.play}${formatCompactViews(v.views || 0)} 播放</span>
                      ${pubDate ? `<span>${ICONS.calendar}${escapeHtml(pubDate)}</span>` : ""}
                      ${dur ? `<span>时长 ${escapeHtml(dur)}</span>` : ""}
                    </div>
                  </div>
                  <div class="ktv-modal-item-side">
                    <a class="ktv-modal-go-btn" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer" aria-label="前往 B 站观看 ${escapeHtml(v.title)}">
                      <span>去 B 站</span>
                      ${ICONS.external}
                    </a>
                    <div class="ktv-modal-item-mini-acts">
                      <button type="button" class="ktv-foot-act-btn is-xs" data-ktv-user-hide="${escapeHtml(v.bvid)}" title="仅在当前浏览器隐藏 ${escapeHtml(v.bvid)}">对我隐藏</button>
                      ${
                        state.ktvAdminMode
                          ? `<button type="button" class="ktv-foot-act-btn is-xs is-danger" data-ktv-admin-reject="${escapeHtml(v.bvid)}" title="暂存全站剔除 ${escapeHtml(v.bvid)}">全站剔除</button>`
                          : ""
                      }
                    </div>
                  </div>
                </div>
              `;
            })
            .join("");

    const pv = previewEntry.video;
    const pvCover = String(pv.cover || "").replace(/^http:\/\//i, "https://");
    const pvUrl = pv.url || `https://www.bilibili.com/video/${encodeURIComponent(pv.bvid)}/`;
    const pvDur = typeof pv.duration === "number" ? formatDuration(pv.duration) : (pv.duration || "");

    ktvModalEl.innerHTML = `
      <div class="ktv-modal-backdrop" data-ktv-modal-close="1"></div>
      <div class="ktv-modal-card is-multi" role="document"${accentStyle}>
        <div class="ktv-modal-head">
          <div class="ktv-modal-titles">
            <h3 id="ktvModalTitle" class="ktv-modal-title">${escapeHtml(headingTitle)}</h3>
            <div class="ktv-modal-sub">
              ${performerLine ? `<span>${escapeHtml(performerLine)}</span><span>·</span>` : ""}
              <span>共 ${items.length} 个 B 站字幕版本（按播放量排序）</span>
            </div>
          </div>
          <button type="button" class="ktv-modal-close" data-ktv-modal-close="1" title="关闭 (Esc)" aria-label="关闭弹窗">×</button>
        </div>
        ${outOfCatalogHtml}
        <div class="ktv-modal-split">
          <div class="ktv-modal-preview">
            <a id="ktvPreviewLink" class="ktv-preview-stage" href="${escapeHtml(pvUrl)}" target="_blank" rel="noopener noreferrer" aria-label="前往 B 站观看 ${escapeHtml(pv.title)}">
              <img id="ktvPreviewImg" src="${escapeHtml(pvCover)}" alt="${escapeHtml(pv.title)}" referrerpolicy="no-referrer" />
              <span id="ktvPreviewDur" class="ktv-poster-dur${pvDur ? "" : " hidden"}">${escapeHtml(pvDur)}</span>
              <span class="ktv-poster-jump">${ICONS.play}<span>去 B 站</span></span>
            </a>
            ${thumbStripHtml}
            <div id="ktvPreviewCaption" class="ktv-preview-caption"></div>
          </div>
          <div class="ktv-modal-right">
            ${langFilterHtml}
            <div class="ktv-modal-list">${rowsHtml}</div>
            <div class="ktv-report-row is-multi-foot">
              <div class="ktv-modal-foot-actions">
                <button id="ktvModalHideBtn" type="button" class="ktv-foot-act-btn" data-ktv-user-hide="${escapeHtml(pv.bvid)}" title="仅在当前浏览器隐藏 ${escapeHtml(pv.bvid)}">对我隐藏</button>
                ${
                  state.ktvAdminMode
                    ? `<button id="ktvModalRejectBtn" type="button" class="ktv-foot-act-btn is-danger" data-ktv-admin-reject="${escapeHtml(pv.bvid)}" title="暂存全站剔除 ${escapeHtml(pv.bvid)} 到 rejected_bvids">全站剔除</button>`
                    : ""
                }
              </div>
              <a id="ktvModalReportLink" class="ktv-report-link" href="${escapeHtml(buildKtvReportUrl(pv))}" target="_blank" rel="noopener noreferrer" title="反馈当前预览条非 KTV 或信息有误">报错 / 非 KTV</a>
            </div>
          </div>
        </div>
      </div>
    `;

    updateKtvMultiPreview(activeKtvPreviewBvid);
  }

  function openKtvVersionModal(bvid) {
    const bundle = collectKtvVersionGroup(bvid);
    if (!bundle || bundle.items.length === 0) return;

    closeKtvPopover();
    ensureKtvVersionModal();
    activeKtvModalBundle = bundle;
    activeKtvModalLangFilter = "ALL";
    activeKtvPreviewBvid = bvid;
    renderKtvVersionModalContent();
    ktvModalEl.classList.remove("hidden");
    document.body.classList.add("ktv-modal-open");
  }

  function getKtvCountsSnapshot() {
    const ktv = window.__HOLO_KTV_DATA__ || { uploaders: [], videos: [] };
    const uploaders = ktv.uploaders || [];
    const videos = getPublishedKtvVideos();
    const singerCountMap = new Map();
    const unitCountMap = new Map();
    const ownerUids = new Set(uploaders.filter((u) => u && u.isOwner).map((u) => String(u.uid)));
    for (const v of videos) {
      for (const memberId of (v.singerIds || [])) {
        singerCountMap.set(memberId, (singerCountMap.get(memberId) || 0) + 1);
      }
      for (const unit of (v.groupIds || [])) {
        unitCountMap.set(unit, (unitCountMap.get(unit) || 0) + 1);
      }
    }
    return { uploaders, videos, singerCountMap, unitCountMap, ownerUids };
  }

  function renderKtvCardHtml(v, ownerUids) {
    const url = v.url || `https://www.bilibili.com/video/${encodeURIComponent(v.bvid)}/`;
    const cover = String(v.cover || "").replace(/^http:\/\//i, "https://");
    const dur = typeof v.duration === "number" ? formatDuration(v.duration) : (v.duration || "");
    const pubDate = normalizeKtvDate(v.publishDate);
    const spaceUrl = `https://space.bilibili.com/${encodeURIComponent(v.uid)}`;
    const isOwner = ownerUids.has(String(v.uid));
    const langTag = getKtvLangVersionTag(v);
    const cardLangHtml = langTag
      ? `<span class="ktv-card-lang-badge ${langTag.cls}">${escapeHtml(langTag.label)}</span>`
      : "";
    return `
      <article class="ktv-card" data-ktv-bvid="${escapeHtml(v.bvid)}">
        <a class="ktv-thumb-wrap" href="${escapeHtml(url)}" data-ktv-card-open="${escapeHtml(v.bvid)}" target="_blank" rel="noopener noreferrer" aria-label="选择 B 站字幕版本：${escapeHtml(v.title)}">
          ${cover ? `<img src="${escapeHtml(cover)}" alt="${escapeHtml(v.title)}" loading="lazy" referrerpolicy="no-referrer" />` : ""}
          ${cardLangHtml}
          ${dur ? `<span class="duration-tag">${escapeHtml(dur)}</span>` : ""}
        </a>
        <div class="ktv-card-body">
          <a class="ktv-title" href="${escapeHtml(url)}" data-ktv-card-open="${escapeHtml(v.bvid)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(v.title)}">${escapeHtml(v.title)}</a>
          <div class="ktv-meta-row">
            <a class="ktv-up-link" href="${escapeHtml(spaceUrl)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(v.uploader || `UID ${v.uid}`)}">
              <span class="ktv-up-name">${escapeHtml(v.uploader || `UID ${v.uid}`)}</span>
              ${isOwner ? '<span class="ktv-owner-tag">站长</span>' : ""}
            </a>
            <span class="ktv-meta-stat">${v.views ? formatCompactViews(v.views) + " / " : ""}${escapeHtml(pubDate)}</span>
          </div>
          <div class="ktv-card-actions">
            <button type="button" class="ktv-card-act-btn" data-ktv-user-hide="${escapeHtml(v.bvid)}" title="仅在当前浏览器隐藏此条">对我隐藏</button>
            ${
              state.ktvAdminMode
                ? `<button type="button" class="ktv-card-act-btn is-danger" data-ktv-admin-reject="${escapeHtml(v.bvid)}" title="暂存全站剔除到 rejected_bvids">全站剔除</button>`
                : ""
            }
          </div>
        </div>
      </article>
    `;
  }

  function renderKtvControlStrip(videos, singerCountMap, unitCountMap) {
    const activePerformer = state.ktvPerformer || "ALL";
    if (els.ktvArtistPickerSlot) {
      const membersCount = (state.data && Array.isArray(state.data.members)) ? state.data.members.length : 0;
      const unitsCount = unitCountMap.size;
      if (activePerformer === "ALL") {
        els.ktvArtistPickerSlot.innerHTML = `
          <button type="button" class="ktv-picker-trigger" data-ktv-picker-open="1" aria-haspopup="dialog">
            <svg class="ktv-picker-ico" viewBox="0 0 18 18" width="16" height="16" fill="none" aria-hidden="true">
              <rect x="6.5" y="2.2" width="5" height="8.2" rx="2.5" stroke="currentColor" stroke-width="1.6"/>
              <path d="M4 8.6a5 5 0 0 0 10 0M9 13.6v2.2M6.4 15.8h5.2" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>
            </svg>
            <span class="ktv-picker-trigger-label">选择演唱者 / 团体</span>
            <span class="ktv-picker-trigger-meta">${membersCount} 成员 · ${unitsCount} 组合</span>
            <svg class="ktv-picker-arrow" viewBox="0 0 16 16" width="14" height="14" fill="none" aria-hidden="true">
              <path d="M6 4l4 4-4 4" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
          </button>
        `;
      } else {
        const sep = activePerformer.indexOf(":");
        const scope = sep > 0 ? activePerformer.slice(0, sep) : "";
        const key = sep > 0 ? activePerformer.slice(sep + 1) : "";
        let visualHtml = "";
        let label = key;
        let subCount = 0;
        if (scope === "member") {
          const m = state.membersById.get(key);
          label = m ? (m.zhName || m.name || key) : key;
          subCount = singerCountMap.get(key) || 0;
          visualHtml = renderAvatarBadge(getMemberAvatarUrl(key), label, getMemberColor(key), "av-picker-btn");
        } else if (scope === "unit") {
          label = key;
          subCount = unitCountMap.get(key) || 0;
          visualHtml = renderUnitCollage(key, "is-xs");
        }
        els.ktvArtistPickerSlot.innerHTML = `
          <div class="ktv-picker-selected-group">
            <button type="button" class="ktv-picker-trigger is-selected" data-ktv-picker-open="1" aria-haspopup="dialog" title="点击重新选择演唱者或团体">
              ${visualHtml}
              <span class="ktv-picker-trigger-label">${escapeHtml(label)}</span>
              <span class="ktv-picker-trigger-meta">${subCount} 首 KTV</span>
              <span class="ktv-picker-switch-hint">更换</span>
            </button>
            <button type="button" class="ktv-picker-clear" data-ktv-clear-performer="1" title="清除演唱者筛选" aria-label="清除演唱者筛选">×</button>
          </div>
        `;
      }
    }

    if (els.ktvModeSwitch) {
      els.ktvModeSwitch.querySelectorAll("[data-ktv-mode]").forEach((btn) => {
        const isActive = btn.getAttribute("data-ktv-mode") === state.ktvMode;
        btn.classList.toggle("active", isActive);
        btn.setAttribute("aria-selected", String(isActive));
      });
    }

    if (els.ktvSortFilter) {
      els.ktvSortFilter.classList.toggle("hidden", state.ktvMode === "gaps");
    }
  }

  function renderKtvArtistPickerBody() {
    if (!els.ktvArtistPicker) return;
    const bodyEl = els.ktvArtistPicker.querySelector("#ktvPickerBody");
    if (!bodyEl) return;

    const { singerCountMap, unitCountMap } = getKtvCountsSnapshot();
    const members = (state.data && Array.isArray(state.data.members)) ? state.data.members : [];
    const activePerformer = state.ktvPerformer || "ALL";
    const q = (state.ktvPickerSearch || "").trim().toLowerCase();
    const store = getAvatarStore();
    const unitMembersMap = store.unitMembers || {};

    // 1. 过滤与排序个人主播（有收录数降序，同数保持成员原始顺序）
    const filteredMembers = members
      .filter((m) => {
        if (state.ktvPickerBranch !== "ALL" && m.branch !== state.ktvPickerBranch) return false;
        if (state.ktvPickerStatus !== "ALL" && m.status !== state.ktvPickerStatus) return false;
        const cnt = singerCountMap.get(m.id) || 0;
        if (state.ktvPickerOnlyWithKtv && cnt === 0) return false;
        if (q) {
          const hay = `${m.zhName || ""} ${m.name || ""} ${m.id || ""} ${m.gen || ""} ${m.branch || ""}`.toLowerCase();
          if (!matchesMultiKeywords(hay, q)) return false;
        }
        return true;
      })
      .sort((a, b) => {
        const ca = singerCountMap.get(a.id) || 0;
        const cb = singerCountMap.get(b.id) || 0;
        if (cb !== ca) return cb - ca;
        return (a.name || a.id).localeCompare(b.name || b.id, "en");
      });

    // 2. 过滤与排序组合 / 团体
    const allUnits = Array.from(unitCountMap.keys()).sort(
      (a, b) => (unitCountMap.get(b) || 0) - (unitCountMap.get(a) || 0) || a.localeCompare(b, "zh")
    );
    const filteredUnits = allUnits.filter((unit) => {
      if (!q) return true;
      const uMembers = (unitMembersMap[unit] || [])
        .map((mid) => {
          const m = state.membersById.get(mid);
          return m ? `${m.zhName || ""} ${m.name || ""}` : mid;
        })
        .join(" ");
      return matchesMultiKeywords(`${unit} ${uMembers}`.toLowerCase(), q);
    });

    const showMembers = state.ktvPickerSection === "all" || state.ktvPickerSection === "members";
    const showUnits = state.ktvPickerSection === "all" || state.ktvPickerSection === "units";

    let html = "";

    if (showMembers) {
      const memberCards = filteredMembers.length
        ? filteredMembers
            .map((m) => {
              const key = `member:${m.id}`;
              const isSelected = activePerformer === key;
              const cnt = singerCountMap.get(m.id) || 0;
              const zh = m.zhName || m.name || m.id;
              const subName = m.zhName && m.name && m.zhName !== m.name ? m.name : "";
              const color = getMemberColor(m.id);
              const avUrl = getMemberAvatarUrl(m.id);
              const isGrad = m.status === "graduated";
              const styleAttr = color ? ` style="--card-accent:${escapeHtml(color)}"` : "";
              return `
                <button type="button" class="ktv-artist-card${isSelected ? " is-selected" : ""}${cnt === 0 ? " is-empty" : ""}" data-ktv-picker-select="${escapeHtml(key)}"${styleAttr}>
                  <div class="ktv-artist-av-wrap">
                    ${renderAvatarBadge(avUrl, zh, color, "av-karaoke")}
                    ${isGrad ? '<span class="ktv-artist-grad-dot" title="已毕业">毕</span>' : ""}
                  </div>
                  <div class="ktv-artist-name" title="${escapeHtml(zh)}">${escapeHtml(zh)}</div>
                  ${subName ? `<div class="ktv-artist-sub" title="${escapeHtml(subName)}">${escapeHtml(subName)}</div>` : `<div class="ktv-artist-sub">${escapeHtml(m.gen || m.branch || "")}</div>`}
                  <div class="ktv-artist-foot">
                    <span class="ktv-artist-branch">${escapeHtml(m.branch || "")}</span>
                    <span class="ktv-artist-count${cnt > 0 ? " has-songs" : ""}">${cnt > 0 ? `${cnt} 首` : "暂无"}</span>
                  </div>
                </button>
              `;
            })
            .join("")
        : `<div class="empty-state ktv-picker-empty">没有符合当前条件的个人主播</div>`;

      html += `
        <section class="ktv-picker-section" aria-label="个人主播">
          <div class="ktv-picker-sec-head">
            <h3 class="ktv-picker-sec-title">个人主播</h3>
            <span class="ktv-picker-sec-count">${filteredMembers.length} 位</span>
          </div>
          <div class="ktv-picker-member-grid">${memberCards}</div>
        </section>
      `;
    }

    if (showUnits) {
      const unitCards = filteredUnits.length
        ? filteredUnits
            .map((unit) => {
              const key = `unit:${unit}`;
              const isSelected = activePerformer === key;
              const cnt = unitCountMap.get(unit) || 0;
              const uMembers = (unitMembersMap[unit] || [])
                .map((mid) => {
                  const m = state.membersById.get(mid);
                  return m ? m.zhName || m.name : mid;
                })
                .filter(Boolean);
              const memberSummary = uMembers.length
                ? uMembers.slice(0, 5).join(" / ") + (uMembers.length > 5 ? " 等" : "")
                : (getUnitLogoUrl(unit) ? "官方企划 / 组合频道" : "Hololive 组合 / 团体");
              return `
                <button type="button" class="ktv-unit-card${isSelected ? " is-selected" : ""}" data-ktv-picker-select="${escapeHtml(key)}">
                  ${renderUnitCollage(unit, "is-lg")}
                  <div class="ktv-unit-card-info">
                    <div class="ktv-unit-card-name" title="${escapeHtml(unit)}">${escapeHtml(unit)}</div>
                    <div class="ktv-unit-card-members" title="${escapeHtml(memberSummary)}">${escapeHtml(memberSummary)}</div>
                    <div class="ktv-unit-card-meta">
                      <span class="ktv-artist-count has-songs">${cnt} 首 KTV</span>
                    </div>
                  </div>
                </button>
              `;
            })
            .join("")
        : `<div class="empty-state ktv-picker-empty">没有符合当前条件的组合或团体</div>`;

      html += `
        <section class="ktv-picker-section" aria-label="组合与团体">
          <div class="ktv-picker-sec-head">
            <h3 class="ktv-picker-sec-title">组合 / 团体</h3>
            <span class="ktv-picker-sec-count">${filteredUnits.length} 组</span>
          </div>
          <div class="ktv-picker-unit-grid">${unitCards}</div>
        </section>
      `;
    }

    bodyEl.innerHTML = html;

    // 同步筛选按钮状态
    els.ktvArtistPicker.querySelectorAll("[data-ktv-picker-sec]").forEach((btn) => {
      const act = btn.getAttribute("data-ktv-picker-sec") === state.ktvPickerSection;
      btn.classList.toggle("active", act);
      btn.setAttribute("aria-selected", String(act));
    });
    els.ktvArtistPicker.querySelectorAll("[data-ktv-picker-branch]").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-ktv-picker-branch") === state.ktvPickerBranch);
    });
    els.ktvArtistPicker.querySelectorAll("[data-ktv-picker-status]").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-ktv-picker-status") === state.ktvPickerStatus);
    });
    const isUnitsOnly = state.ktvPickerSection === "units";
    const onlyBtn = els.ktvArtistPicker.querySelector("[data-ktv-picker-only-ktv]");
    if (onlyBtn) {
      onlyBtn.classList.toggle("active", state.ktvPickerOnlyWithKtv);
      onlyBtn.classList.toggle("hidden", isUnitsOnly);
      onlyBtn.setAttribute("aria-pressed", String(state.ktvPickerOnlyWithKtv));
    }
    const memberFilterRow = els.ktvArtistPicker.querySelector("#ktvPickerMemberFilters");
    if (memberFilterRow) {
      memberFilterRow.classList.toggle("hidden", isUnitsOnly);
    }
  }

  function renderKtvArtistPicker() {
    if (!els.ktvArtistPicker) return;
    const { singerCountMap, unitCountMap, videos } = getKtvCountsSnapshot();
    const membersCount = (state.data && Array.isArray(state.data.members)) ? state.data.members.length : 0;
    const withKtvMembers = Array.from(singerCountMap.keys()).length;
    const unitsCount = unitCountMap.size;
    const hasActiveSelection = state.ktvPerformer && state.ktvPerformer !== "ALL";

    els.ktvArtistPicker.innerHTML = `
      <div class="ktv-picker-shell">
        <header class="ktv-picker-header">
          <div class="ktv-picker-header-left">
            <button type="button" class="ktv-picker-back-btn" data-ktv-picker-close="1">
              <svg viewBox="0 0 16 16" width="15" height="15" fill="none" aria-hidden="true">
                <path d="M10.5 3.5L5.5 8l5 4.5" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>
              </svg>
              <span>返回 KTV 列表</span>
            </button>
            <div class="ktv-picker-heading">
              <h2>点歌台 · 选择演唱者 / 团体</h2>
              <span class="ktv-picker-heading-sub">${withKtvMembers}/${membersCount} 位成员有收录 · ${unitsCount} 组团体 · 共 ${videos.length} 条字幕</span>
            </div>
          </div>
          <div class="ktv-picker-header-right">
            ${hasActiveSelection ? `<button type="button" class="ktv-picker-all-btn" data-ktv-picker-select="ALL">查看全部曲目</button>` : ""}
            <button type="button" class="ktv-picker-close-btn" data-ktv-picker-close="1" title="关闭 (Esc)" aria-label="关闭艺人选择界面">×</button>
          </div>
        </header>

        <div class="ktv-picker-controls">
          <div class="ktv-picker-controls-top">
            <div class="ktv-picker-sec-tabs" role="tablist" aria-label="艺人分区">
              <button type="button" class="ktv-picker-sec-tab${state.ktvPickerSection === "all" ? " active" : ""}" data-ktv-picker-sec="all" role="tab" aria-selected="${state.ktvPickerSection === "all"}">全部</button>
              <button type="button" class="ktv-picker-sec-tab${state.ktvPickerSection === "members" ? " active" : ""}" data-ktv-picker-sec="members" role="tab" aria-selected="${state.ktvPickerSection === "members"}">个人主播 (${membersCount})</button>
              <button type="button" class="ktv-picker-sec-tab${state.ktvPickerSection === "units" ? " active" : ""}" data-ktv-picker-sec="units" role="tab" aria-selected="${state.ktvPickerSection === "units"}">组合 / 团体 (${unitsCount})</button>
            </div>
            <div class="ktv-picker-top-right">
              <div class="ktv-picker-search-wrap">
                <svg class="search-ico" viewBox="0 0 18 18" width="16" height="16" fill="none" aria-hidden="true">
                  <circle cx="8" cy="8" r="5.5" stroke="currentColor" stroke-width="1.7"/>
                  <path d="M12.2 12.2L15.8 15.8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>
                </svg>
                <input id="ktvPickerSearchInput" type="search" value="${escapeHtml(state.ktvPickerSearch)}" placeholder="搜中文名、日/英文名、期数或组合名（如 星街 / Startend / holoX）" autocomplete="off" />
              </div>
              <button type="button" class="ktv-picker-only-btn${state.ktvPickerOnlyWithKtv ? " active" : ""}${state.ktvPickerSection === "units" ? " hidden" : ""}" data-ktv-picker-only-ktv="1" aria-pressed="${state.ktvPickerOnlyWithKtv}">
                <span class="ktv-picker-only-switch" aria-hidden="true"></span>
                <span>仅看有 KTV (${withKtvMembers})</span>
              </button>
            </div>
          </div>

          <div id="ktvPickerMemberFilters" class="ktv-picker-filter-bar${state.ktvPickerSection === "units" ? " hidden" : ""}">
            <div class="ktv-picker-pill-group" role="group" aria-label="按分部筛选">
              ${["ALL", "JP", "DEV_IS", "ID", "EN"]
                .map(
                  (b) =>
                    `<button type="button" class="ktv-picker-pill${state.ktvPickerBranch === b ? " active" : ""}" data-ktv-picker-branch="${b}">${b === "ALL" ? "全部分部" : b}</button>`
                )
                .join("")}
            </div>
            <span class="ktv-picker-divider" aria-hidden="true"></span>
            <div class="ktv-picker-pill-group" role="group" aria-label="按在籍状态筛选">
              <button type="button" class="ktv-picker-pill${state.ktvPickerStatus === "ALL" ? " active" : ""}" data-ktv-picker-status="ALL">全部状态</button>
              <button type="button" class="ktv-picker-pill${state.ktvPickerStatus === "active" ? " active" : ""}" data-ktv-picker-status="active">在籍</button>
              <button type="button" class="ktv-picker-pill${state.ktvPickerStatus === "graduated" ? " active" : ""}" data-ktv-picker-status="graduated">已毕业</button>
            </div>
          </div>
        </div>

        <div id="ktvPickerBody" class="ktv-picker-body"></div>
      </div>
    `;

    const inputEl = els.ktvArtistPicker.querySelector("#ktvPickerSearchInput");
    if (inputEl) {
      inputEl.addEventListener("input", (e) => {
        state.ktvPickerSearch = e.target.value || "";
        renderKtvArtistPickerBody();
      });
    }

    renderKtvArtistPickerBody();
  }

  function openKtvArtistPicker() {
    if (!els.ktvArtistPicker) return;
    closeKtvPopover();
    closeKtvVersionModal();
    state.ktvPickerOpen = true;
    renderKtvArtistPicker();
    els.ktvArtistPicker.classList.remove("hidden");
    document.body.classList.add("ktv-picker-open");
    if (window.innerWidth >= 768) {
      const inputEl = els.ktvArtistPicker.querySelector("#ktvPickerSearchInput");
      if (inputEl) {
        setTimeout(() => inputEl.focus(), 20);
      }
    }
  }

  function closeKtvArtistPicker() {
    if (!els.ktvArtistPicker || els.ktvArtistPicker.classList.contains("hidden")) return;
    state.ktvPickerOpen = false;
    els.ktvArtistPicker.classList.add("hidden");
    els.ktvArtistPicker.innerHTML = "";
    document.body.classList.remove("ktv-picker-open");
  }

  function renderKtvGapsMode(videos, singerCountMap, unitCountMap) {
    const activePerformer = state.ktvPerformer || "ALL";
    const store = getAvatarStore();
    const unitMembersMap = store.unitMembers || {};
    const songs = (state.data && Array.isArray(state.data.songs)) ? state.data.songs : [];

    // 仅统计主版本，避免同曲多版本重复出现在缺口清单里
    const baseSongs = songs.filter((s) => s && s.isPrimaryVersion !== false);
    const tiers = [
      { min: 30000000, label: "30M+" },
      { min: 10000000, label: "10M+" },
      { min: 5000000, label: "5M+" },
      { min: 1000000, label: "1M+" },
      { min: 0, label: "全部" },
    ];

    if (els.ktvSubBar) {
      els.ktvSubBar.classList.remove("hidden");
      els.ktvSubBar.innerHTML = `
        <div class="ktv-sub-bar-inner">
          <div class="ktv-sub-pills" role="group" aria-label="缺口播放量门槛">
            ${tiers
              .map(
                (t) =>
                  `<button type="button" class="ktv-sub-pill${state.ktvGapMinViews === t.min ? " active" : ""}" data-ktv-gap-min="${t.min}">${t.label}</button>`
              )
              .join("")}
          </div>
          <div class="ktv-sub-actions">
            <button type="button" class="ktv-sub-pill${state.ktvGapIncludeOther ? " active" : ""}" data-ktv-gap-other="1" aria-pressed="${state.ktvGapIncludeOther}">含仅有他版</button>
            <button type="button" class="ktv-gap-jump" data-open-gap-min="${state.ktvGapMinViews}">去主榜查看完整筛选</button>
          </div>
        </div>
      `;
    }

    const filtered = baseSongs
      .filter((song) => {
        const info = getSongKtvInfo(song.id);
        if (info.status === "exact") return false;
        if (!state.ktvGapIncludeOther && info.status !== "missing") return false;
        if ((Number(song.views) || 0) < state.ktvGapMinViews) return false;

        if (activePerformer !== "ALL") {
          const sep = activePerformer.indexOf(":");
          const scope = sep > 0 ? activePerformer.slice(0, sep) : "";
          const key = sep > 0 ? activePerformer.slice(sep + 1) : "";
          const songMembers = song.members || [];
          if (scope === "member") {
            if (!songMembers.includes(key)) return false;
          } else if (scope === "unit") {
            const uMems = unitMembersMap[key] || [];
            if (uMems.length > 0) {
              if (!songMembers.some((mid) => uMems.includes(mid))) return false;
            } else {
              const titleHay = `${song.title || ""} ${song.channel || ""}`.toLowerCase();
              if (!titleHay.includes(key.toLowerCase())) return false;
            }
          }
        }

        if (state.ktvSearch && state.ktvSearch.trim()) {
          const zhTitle = getSongZhTitle(song);
          const mNames = (song.members || [])
            .map((mid) => {
              const m = state.membersById.get(mid);
              return m ? `${m.zhName || ""} ${m.name || ""}` : mid;
            })
            .join(" ");
          const hay = `${song.title || ""} ${song.title_ja || ""} ${song.title_en || ""} ${(song.aliases || []).join(" ")} ${zhTitle || ""} ${song.channel || ""} ${mNames}`.toLowerCase();
          if (!matchesMultiKeywords(hay, state.ktvSearch)) return false;
        }
        return true;
      })
      .sort((a, b) => (Number(b.views) || 0) - (Number(a.views) || 0));

    els.ktvSummary.textContent = `缺口 ${filtered.length.toLocaleString()} 首`;
    els.ktvVideoGrid.className = "ktv-gap-list";

    if (filtered.length === 0) {
      els.ktvVideoGrid.innerHTML = `<div class="empty-state">当前条件下暂无未做 KTV 的缺口曲目。</div>`;
      return;
    }

    const MAX_GAPS = 120;
    const shown = filtered.slice(0, MAX_GAPS);
    const rows = shown
      .map((song, idx) => {
        const info = getSongKtvInfo(song.id);
        const zhTitle = getSongZhTitle(song);
        const ytUrl = song.url || `https://www.youtube.com/watch?v=${encodeURIComponent(song.id)}`;
        const thumb = song.thumbnail || `https://i.ytimg.com/vi/${encodeURIComponent(song.id)}/mqdefault.jpg`;
        const dur = typeof song.duration === "number" && song.duration > 0 ? formatDuration(song.duration) : "";
        const memberPills = (song.members || [])
          .slice(0, 4)
          .map((mid) => {
            const m = state.membersById.get(mid);
            const label = m ? m.zhName || m.name : mid;
            const c = getMemberColor(mid);
            return `<span class="ktv-gap-member">${renderAvatarBadge(getMemberAvatarUrl(mid), label, c, "av-chip")}<span>${escapeHtml(label)}</span></span>`;
          })
          .join("");
        const moreMem = (song.members || []).length > 4 ? `<span class="ktv-gap-member-more">+${song.members.length - 4}</span>` : "";
        const statusBadge =
          info.status === "other"
            ? `<span class="badge badge-ktv-other">仅有他版</span>`
            : `<span class="badge badge-ktv-missing">未做 KTV</span>`;
        const typeBadge = song.type === "original" ? `<span class="badge badge-orig">原创</span>` : `<span class="badge badge-cover">翻唱</span>`;
        return `
          <article class="ktv-gap-row">
            <span class="ktv-gap-rank">${idx + 1}</span>
            <a class="ktv-gap-thumb" href="${escapeHtml(ytUrl)}" target="_blank" rel="noopener noreferrer">
              <img src="${escapeHtml(thumb)}" alt="${escapeHtml(song.title)}" loading="lazy" referrerpolicy="no-referrer" />
              ${dur ? `<span class="duration-tag">${escapeHtml(dur)}</span>` : ""}
            </a>
            <div class="ktv-gap-main">
              <a class="ktv-gap-title" href="${escapeHtml(ytUrl)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(song.title)}">${escapeHtml(song.title)}</a>
              ${zhTitle ? `<div class="ktv-gap-zh">${escapeHtml(zhTitle)}</div>` : ""}
              <div class="ktv-gap-tags">
                ${statusBadge}
                ${typeBadge}
                ${memberPills}${moreMem}
              </div>
            </div>
            <div class="ktv-gap-side">
              <div class="ktv-gap-views">${formatCompactViews(song.views || 0)}</div>
              <div class="ktv-gap-date">${escapeHtml(song.publishedAt || "")}</div>
              <a class="ktv-gap-yt-btn" href="${escapeHtml(ytUrl)}" target="_blank" rel="noopener noreferrer">YouTube ${ICONS.external}</a>
            </div>
          </article>
        `;
      })
      .join("");

    const tailHint =
      filtered.length > MAX_GAPS
        ? `<div class="ktv-gap-tail">已展示前 ${MAX_GAPS} 首热门缺口（共 ${filtered.length} 首），可收窄门槛或点击右上角“去主榜查看完整筛选”。</div>`
        : "";
    els.ktvVideoGrid.innerHTML = rows + tailHint;
  }

  function renderKtvView() {
    renderKtvHiddenBanner();
    renderKtvCoverageStrip();
    renderKtvAdminDock();
    const { uploaders, videos, singerCountMap, unitCountMap, ownerUids } = getKtvCountsSnapshot();

    const totalViews = videos.reduce((acc, v) => acc + (Number(v.views) || 0), 0);
    if (els.ktvStatsMeta) {
      els.ktvStatsMeta.innerHTML = `
        <span>收录 UP 主 <strong>${uploaders.length}</strong></span>
        <span>KTV 字幕作品 <strong>${videos.length.toLocaleString()}</strong></span>
        <span>累计播放 <strong>${formatCompactViews(totalViews)}</strong></span>
      `;
    }

    renderKtvControlStrip(videos, singerCountMap, unitCountMap);

    if (state.ktvMode === "gaps") {
      renderKtvGapsMode(videos, singerCountMap, unitCountMap);
      return;
    }

    if (videos.length === 0) {
      if (els.ktvSubBar) els.ktvSubBar.classList.add("hidden");
      els.ktvSummary.textContent = "尚未导入 B 站 KTV 字幕视频数据";
      els.ktvVideoGrid.className = "ktv-grid";
      els.ktvVideoGrid.innerHTML = `
        <div class="empty-state" style="grid-column: 1 / -1;">
          <p><strong>还没有导入 B 站 KTV 字幕视频数据</strong></p>
          <p>请在项目根目录运行 <code>python fetch_bili_ktv.py</code>，脚本会自动抓取指定 UP 主的 Hololive KTV 字幕视频并写入 <code>assets/ktv_videos.js</code>，完成后刷新本页即可展示！</p>
        </div>
      `;
      return;
    }

    const activePerformer = state.ktvPerformer || "ALL";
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

    // ===== 分段模式：按来源 UP 主 =====
    if (state.ktvMode === "uploader") {
      const groupMap = new Map();
      for (const v of list) {
        const uid = String(v.uid || "unknown");
        if (!groupMap.has(uid)) {
          groupMap.set(uid, {
            uid,
            name: v.uploader || `UID ${uid}`,
            isOwner: ownerUids.has(uid),
            totalViews: 0,
            videos: [],
          });
        }
        const g = groupMap.get(uid);
        g.videos.push(v);
        g.totalViews += Number(v.views) || 0;
      }
      const groups = Array.from(groupMap.values()).sort(
        (a, b) => b.videos.length - a.videos.length || b.totalViews - a.totalViews
      );

      if (state.ktvUploader !== "ALL" && !groupMap.has(String(state.ktvUploader))) {
        state.ktvUploader = "ALL";
      }

      if (els.ktvSubBar) {
        els.ktvSubBar.classList.remove("hidden");
        const upPills = [
          `<button type="button" class="ktv-sub-pill${state.ktvUploader === "ALL" ? " active" : ""}" data-ktv-uploader="ALL">全部 UP 主 (${groups.length})</button>`,
          ...groups.slice(0, 18).map(
            (g) =>
              `<button type="button" class="ktv-sub-pill${String(state.ktvUploader) === g.uid ? " active" : ""}" data-ktv-uploader="${escapeHtml(g.uid)}">${escapeHtml(g.name)}${g.isOwner ? '<span class="ktv-owner-tag">站长</span>' : ""}<em>${g.videos.length}</em></button>`
          ),
        ];
        els.ktvSubBar.innerHTML = `<div class="ktv-sub-bar-inner"><div class="ktv-sub-pills ktv-up-scroll" role="group" aria-label="按来源 UP 主筛选">${upPills.join("")}</div></div>`;
      }

      if (groups.length === 0) {
        els.ktvSummary.textContent = "0 个";
        els.ktvVideoGrid.className = "ktv-grid";
        els.ktvVideoGrid.innerHTML = `<div class="empty-state" style="grid-column: 1 / -1;">当前筛选条件下暂无匹配的 KTV 字幕视频。</div>`;
        return;
      }

      if (state.ktvUploader !== "ALL") {
        const picked = groupMap.get(String(state.ktvUploader));
        els.ktvSummary.textContent = `${picked.videos.length.toLocaleString()} 个 · ${picked.name}`;
        els.ktvVideoGrid.className = "ktv-grid";
        els.ktvVideoGrid.innerHTML = picked.videos.map((v) => renderKtvCardHtml(v, ownerUids)).join("");
        return;
      }

      els.ktvSummary.textContent = `${list.length.toLocaleString()} 个 · ${groups.length} 位 UP`;
      els.ktvVideoGrid.className = "ktv-uploader-groups";
      els.ktvVideoGrid.innerHTML = groups
        .map((g) => {
          const spaceUrl = `https://space.bilibili.com/${encodeURIComponent(g.uid)}`;
          return `
            <section class="ktv-up-section">
              <div class="ktv-up-section-head">
                <div class="ktv-up-section-title">
                  <a class="ktv-up-section-name" href="${escapeHtml(spaceUrl)}" target="_blank" rel="noopener noreferrer">${escapeHtml(g.name)}</a>
                  ${g.isOwner ? '<span class="ktv-owner-tag">站长</span>' : ""}
                  <span class="ktv-up-section-meta">${g.videos.length} 条字幕 · 累计 ${formatCompactViews(g.totalViews)} 播放</span>
                </div>
                <button type="button" class="ktv-up-focus-btn" data-ktv-uploader="${escapeHtml(g.uid)}">只看该 UP</button>
              </div>
              <div class="ktv-grid">
                ${g.videos.map((v) => renderKtvCardHtml(v, ownerUids)).join("")}
              </div>
            </section>
          `;
        })
        .join("");
      return;
    }

    // ===== 默认模式：全部曲目 =====
    if (els.ktvSubBar) {
      els.ktvSubBar.classList.add("hidden");
      els.ktvSubBar.innerHTML = "";
    }
    els.ktvSummary.textContent = `${list.length.toLocaleString()} 个`;
    els.ktvVideoGrid.className = "ktv-grid";

    if (list.length === 0) {
      els.ktvVideoGrid.innerHTML = `<div class="empty-state" style="grid-column: 1 / -1;">当前筛选条件下暂无匹配的 KTV 字幕视频。</div>`;
      return;
    }

    els.ktvVideoGrid.innerHTML = list.map((v) => renderKtvCardHtml(v, ownerUids)).join("");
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
    if (!isKtv && state.ktvPickerOpen) closeKtvArtistPicker();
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
    if (els.versionModeFilter) {
      els.versionModeFilter.addEventListener("change", (e) => {
        state.collapseVersions = e.target.value !== "flat";
        state.visibleCount = PAGE_SIZE;
        closeKtvPopover();
        renderAll({ skipHash: true });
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
      state.collapseVersions = true;
      state.sort = "views_desc";
      state.visibleCount = PAGE_SIZE;
      els.songSearch.value = "";
      els.branchFilter.value = "ALL";
      els.collabFilter.value = "ALL";
      els.collabTypeFilter.value = "ALL";
      if (els.ktvStatusFilter) els.ktvStatusFilter.value = "ALL";
      if (els.minViewsFilter) els.minViewsFilter.value = "0";
      if (els.versionModeFilter) els.versionModeFilter.value = "collapse";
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
      if ((e.ctrlKey || e.metaKey) && e.shiftKey && String(e.key || "").toLowerCase() === "m") {
        e.preventDefault();
        toggleKtvAdminMode();
        return;
      }
      if (e.key === "Escape") {
        if (ktvModalEl && !ktvModalEl.classList.contains("hidden")) {
          closeKtvVersionModal();
          return;
        }
        if (els.ktvArtistPicker && !els.ktvArtistPicker.classList.contains("hidden")) {
          closeKtvArtistPicker();
          return;
        }
        if (els.ktvPopover && !els.ktvPopover.classList.contains("hidden")) {
          closeKtvPopover();
        }
        if (!els.randomSongModal.classList.contains("hidden")) {
          closeRandomSongModal();
        }
      }
    });

    // 多版本弹层内悬停候选项/缩略图实时切换左侧预览大图
    document.addEventListener("mouseover", (e) => {
      if (!ktvModalEl || ktvModalEl.classList.contains("hidden")) return;
      const trigger = e.target.closest("[data-ktv-preview-bvid]");
      if (!trigger || !ktvModalEl.contains(trigger)) return;
      const pvBvid = trigger.getAttribute("data-ktv-preview-bvid");
      if (pvBvid && pvBvid !== activeKtvPreviewBvid) {
        updateKtvMultiPreview(pvBvid);
      }
    });

    // 全局事件委托
    document.addEventListener("click", (e) => {
      if (!e.target.closest(".search-wrap")) {
        closeSearchDropdown();
      }
      if (e.target.closest("[data-ktv-modal-close]")) {
        e.preventDefault();
        closeKtvVersionModal();
        return;
      }
      if (e.target.closest("[data-ktv-picker-open]")) {
        e.preventDefault();
        openKtvArtistPicker();
        return;
      }
      if (e.target.closest("[data-ktv-picker-close]")) {
        e.preventDefault();
        closeKtvArtistPicker();
        return;
      }
      if (e.target.closest("[data-ktv-clear-performer]")) {
        e.preventDefault();
        state.ktvPerformer = "ALL";
        renderAll({ pushHistory: true });
        return;
      }
      const ktvPickerSelect = e.target.closest("[data-ktv-picker-select]");
      if (ktvPickerSelect) {
        e.preventDefault();
        state.tab = "ktv";
        state.ktvPerformer = ktvPickerSelect.getAttribute("data-ktv-picker-select") || "ALL";
        closeKtvArtistPicker();
        renderAll({ pushHistory: true });
        window.scrollTo({ top: 0, behavior: "smooth" });
        return;
      }
      const ktvPickerSecBtn = e.target.closest("[data-ktv-picker-sec]");
      if (ktvPickerSecBtn) {
        e.preventDefault();
        const nextSec = ktvPickerSecBtn.getAttribute("data-ktv-picker-sec") || "all";
        state.ktvPickerSection = nextSec === "members" || nextSec === "units" ? nextSec : "all";
        writeStorage("holo_ktv_picker_section", state.ktvPickerSection);
        renderKtvArtistPickerBody();
        return;
      }
      const ktvPickerBranchBtn = e.target.closest("[data-ktv-picker-branch]");
      if (ktvPickerBranchBtn) {
        e.preventDefault();
        state.ktvPickerBranch = ktvPickerBranchBtn.getAttribute("data-ktv-picker-branch") || "ALL";
        renderKtvArtistPickerBody();
        return;
      }
      const ktvPickerStatusBtn = e.target.closest("[data-ktv-picker-status]");
      if (ktvPickerStatusBtn) {
        e.preventDefault();
        state.ktvPickerStatus = ktvPickerStatusBtn.getAttribute("data-ktv-picker-status") || "ALL";
        renderKtvArtistPickerBody();
        return;
      }
      if (e.target.closest("[data-ktv-picker-only-ktv]")) {
        e.preventDefault();
        state.ktvPickerOnlyWithKtv = !state.ktvPickerOnlyWithKtv;
        writeStorage("holo_ktv_picker_only_ktv", state.ktvPickerOnlyWithKtv ? "1" : "0");
        renderKtvArtistPickerBody();
        return;
      }
      if (e.target.closest("[data-ktv-cov-toggle]")) {
        e.preventDefault();
        state.ktvCovExpanded = !state.ktvCovExpanded;
        renderKtvCoverageStrip();
        return;
      }
      const ktvModeBtn = e.target.closest("[data-ktv-mode]");
      if (ktvModeBtn) {
        e.preventDefault();
        const nextMode = ktvModeBtn.getAttribute("data-ktv-mode") || "all";
        if (state.ktvMode !== nextMode) {
          state.ktvMode = nextMode;
          if (nextMode !== "uploader") state.ktvUploader = "ALL";
          renderKtvView();
        }
        return;
      }
      const ktvUpBtn = e.target.closest("[data-ktv-uploader]");
      if (ktvUpBtn) {
        e.preventDefault();
        state.ktvMode = "uploader";
        state.ktvUploader = ktvUpBtn.getAttribute("data-ktv-uploader") || "ALL";
        renderKtvView();
        return;
      }
      const ktvGapMinBtn = e.target.closest("[data-ktv-gap-min]");
      if (ktvGapMinBtn) {
        e.preventDefault();
        state.ktvGapMinViews = Number(ktvGapMinBtn.getAttribute("data-ktv-gap-min")) || 0;
        renderKtvView();
        return;
      }
      if (e.target.closest("[data-ktv-gap-other]")) {
        e.preventDefault();
        state.ktvGapIncludeOther = !state.ktvGapIncludeOther;
        renderKtvView();
        return;
      }
      const ktvUserHideBtn = e.target.closest("[data-ktv-user-hide]");
      if (ktvUserHideBtn) {
        e.preventDefault();
        e.stopPropagation();
        hideKtvForUser(ktvUserHideBtn.getAttribute("data-ktv-user-hide"));
        return;
      }
      if (e.target.closest("[data-ktv-restore-hidden]")) {
        e.preventDefault();
        restoreAllUserHiddenKtv();
        return;
      }
      const ktvAdminRejectBtn = e.target.closest("[data-ktv-admin-reject]");
      if (ktvAdminRejectBtn) {
        e.preventDefault();
        e.stopPropagation();
        stageAdminRejectKtv(ktvAdminRejectBtn.getAttribute("data-ktv-admin-reject"));
        return;
      }
      if (e.target.closest("[data-ktv-admin-undo]")) {
        e.preventDefault();
        undoLastAdminRejectKtv();
        return;
      }
      if (e.target.closest("[data-ktv-admin-export]")) {
        e.preventDefault();
        exportKtvOverridesJson();
        return;
      }
      if (e.target.closest("[data-ktv-admin-copy]")) {
        e.preventDefault();
        copyRejectedBvidsJson();
        return;
      }
      const ktvAdminToggleBtn = e.target.closest("[data-ktv-admin-toggle]");
      if (ktvAdminToggleBtn) {
        e.preventDefault();
        toggleKtvAdminMode(ktvAdminToggleBtn.getAttribute("data-ktv-admin-toggle") === "1");
        return;
      }
      const ktvLangBtn = e.target.closest("[data-ktv-lang-filter]");
      if (ktvLangBtn) {
        e.preventDefault();
        activeKtvModalLangFilter = ktvLangBtn.getAttribute("data-ktv-lang-filter") || "ALL";
        renderKtvVersionModalContent();
        return;
      }
      const ktvPreviewTrigger = e.target.closest("[data-ktv-preview-bvid]");
      if (
        ktvPreviewTrigger &&
        ktvModalEl &&
        ktvModalEl.contains(ktvPreviewTrigger) &&
        !e.target.closest("a") &&
        !e.target.closest("button[data-ktv-user-hide], button[data-ktv-admin-reject]")
      ) {
        const pvBvid = ktvPreviewTrigger.getAttribute("data-ktv-preview-bvid");
        if (pvBvid && pvBvid !== activeKtvPreviewBvid) {
          updateKtvMultiPreview(pvBvid);
        }
        return;
      }
      const ktvCardTrigger = e.target.closest("[data-ktv-card-open]");
      if (ktvCardTrigger && !e.metaKey && !e.ctrlKey && !e.shiftKey && !e.altKey) {
        e.preventDefault();
        openKtvVersionModal(ktvCardTrigger.getAttribute("data-ktv-card-open"));
        return;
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
      const verPopTrigger = e.target.closest("[data-ver-pop]");
      if (verPopTrigger) {
        e.preventDefault();
        openVersionPopover(verPopTrigger.getAttribute("data-ver-pop"), verPopTrigger);
        return;
      }
      if (e.target.closest("[data-toggle-flat-versions]")) {
        e.preventDefault();
        state.collapseVersions = !state.collapseVersions;
        if (els.versionModeFilter) {
          els.versionModeFilter.value = state.collapseVersions ? "collapse" : "flat";
        }
        closeKtvPopover();
        renderAll({ skipHash: true });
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
        const ktvTotal = getPublishedKtvVideos().length;
        els.tabCountKtv.textContent = ktvTotal.toLocaleString();
      }
      if (els.tabCountAkatsuki) {
        const akTotal = data.akatsuki && data.akatsuki.stats ? data.akatsuki.stats.totalSongs : 0;
        els.tabCountAkatsuki.textContent = akTotal.toLocaleString();
      }

      if (els.updatedBadge) {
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
      }
      els.footerMeta.textContent = `${st.totalSongs.toLocaleString()} 首`;

      populateQuickMemberSelect();
      restoreFromHash();
      renderAll({ skipHash: false, pushHistory: false, instantIndicator: true });
      renderKtvAdminDock();
      loadKtvOverrides();
    } catch (err) {
      els.rankingSummary.textContent = `数据加载失败：${err.message}`;
      els.songList.innerHTML = `<div class="empty-state">无法加载 <code>data/songs.json</code>。如果你是在本地直接双击打开 HTML，请使用本地 HTTP 服务器预览（例如在项目根目录运行 <code>python -m http.server 8000</code> 后访问 <code>http://localhost:8000</code>）。</div>`;
    }
  }

  init();
})();
