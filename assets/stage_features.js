(() => {
  "use strict";

  const profiles = window.__HOLO_MEMBER_PROFILES__ || {};
  const avatars = window.__HOLO_AVATARS__ || {};
  const data = window.__HOLO_MUSIC_DATA__ || null;
  if (!data) return;

  const songsById = new Map((data.songs || []).map((s) => [s.id, s]));
  const membersById = new Map((data.members || []).map((m) => [m.id, m]));

  let currentQueue = [];
  let currentIndex = -1;
  let playingSongId = "";
  let dockMinimized = false;

  // Member Collab Partner Filter state
  let activePartnerMemberId = null;
  let activePartnerId = null;
  let annivDismissed = false;

  const MILESTONES = [
    { min: 1e8, code: "100M+", label: "破亿再生", tier: "is-100m" },
    { min: 5e7, code: "50M+", label: "5,000 万再生", tier: "is-50m" },
    { min: 1e7, code: "10M+", label: "1,000 万再生", tier: "is-10m" },
    { min: 5e6, code: "5M+", label: "500 万再生", tier: "is-5m" },
    { min: 1e6, code: "1M+", label: "100 万再生", tier: "is-1m" },
  ];

  function getColor(mid) {
    return (profiles[mid] && profiles[mid].color) || "";
  }

  function getAvatar(mid) {
    return (avatars.members && avatars.members[mid]) || "";
  }

  function formatCompactViews(num) {
    const n = Number(num) || 0;
    if (n >= 1e8) return (n / 1e8).toFixed(2) + " 亿";
    if (n >= 1e4) return (n / 1e4).toFixed(1) + " 万";
    return n.toLocaleString("en-US");
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function shouldShowZh(song) {
    const zh = song && song._zhTitle;
    if (!zh) return false;
    const pureTitle = (song.title || "").replace(/\s+/g, "");
    const pureZh = zh.replace(/\s+/g, "");
    return !pureTitle.includes(pureZh);
  }

  function extractVideoId(el) {
    const a = el.querySelector("a.thumb-link");
    if (!a) return "";
    const m = a.href.match(/[?&]v=([^&]+)/);
    return m ? decodeURIComponent(m[1]) : "";
  }

  function renderSingerChips(song, limit = 2) {
    return (song.members || [])
      .slice(0, limit)
      .map((mid) => {
        const m = membersById.get(mid);
        const name = m ? m.zhName || m.name : mid;
        const av = getAvatar(mid);
        const mc = getColor(mid);
        const mono = escapeHtml(Array.from(name)[0] || "H");
        const img = av
          ? `<img src="${escapeHtml(av)}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()" />`
          : "";
        return `<button type="button" class="member-chip" data-open-member="${escapeHtml(mid)}" style="--chip-color:${escapeHtml(mc || "var(--accent)")}"><span class="av-frame av-chip" style="--av-color:${escapeHtml(mc || "var(--accent)")}"><span class="av-fallback">${mono}</span>${img}</span><span>${escapeHtml(name)}</span></button>`;
      })
      .join("");
  }

  // 1. Honest On-This-Day Anniversary Strip (exact debuts + non-synthetic exact song releases)
  function renderAnniversaryStrip() {
    const rankingView = document.getElementById("rankingView");
    if (!rankingView || annivDismissed || document.getElementById("vbAnnivStrip")) return;

    const now = new Date();
    const mm = String(now.getMonth() + 1).padStart(2, "0");
    const dd = String(now.getDate()).padStart(2, "0");
    const todayYear = String(now.getFullYear());
    const mmdd = `${mm}-${dd}`;

    // 1a. Exact member debut anniversaries
    const debutHits = (data.members || []).filter((m) => {
      const match = String(m.debut || "").match(/(\d{4})-(\d{2}-\d{2})/);
      return match && match[2] === mmdd && match[1] < todayYear;
    });

    // 1b. Exact song release anniversaries — guard against bulk fuzzy YouTube scrape dates (>25 hits on one MM-DD)
    const allOnDate = (data.songs || []).filter((s) => (s.publishDate || "").slice(5, 10) === mmdd);
    const exactSongHits =
      allOnDate.length <= 25
        ? allOnDate
            .filter((s) => (s.publishDate || "").slice(0, 4) < todayYear)
            .sort((a, b) => b.views - a.views)
            .slice(0, 3)
        : [];

    if (debutHits.length === 0 && exactSongHits.length === 0) return;

    const strip = document.createElement("div");
    strip.id = "vbAnnivStrip";
    strip.className = "vb-anniv-strip";

    const items = [];
    debutHits.slice(0, 3).forEach((m) => {
      const y = String(m.debut).slice(0, 4);
      const yrs = now.getFullYear() - Number(y);
      const name = m.zhName || m.name;
      const av = getAvatar(m.id);
      const mc = getColor(m.id);
      const mono = escapeHtml(Array.from(name)[0] || "H");
      const img = av ? `<img src="${escapeHtml(av)}" alt="" referrerpolicy="no-referrer" onerror="this.remove()" />` : "";
      items.push(
        `<button type="button" class="vb-anniv-chip" data-open-member="${escapeHtml(m.id)}"><span class="av-frame av-chip" style="--av-color:${escapeHtml(mc || "var(--accent)")}"><span class="av-fallback">${mono}</span>${img}</span><span>${escapeHtml(name)} 出道 ${yrs} 周年</span></button>`
      );
    });

    exactSongHits.forEach((s) => {
      const y = s.publishDate.slice(0, 4);
      const ytUrl = `https://www.youtube.com/watch?v=${encodeURIComponent(s.id)}`;
      items.push(
        `<a class="vb-anniv-chip" href="${ytUrl}" target="_blank" rel="noopener noreferrer"><span class="vb-anniv-year">${y}</span><span class="vb-anniv-title">${escapeHtml(s.title)}</span></a>`
      );
    });

    strip.innerHTML = `
      <div class="vb-anniv-left">
        <span class="vb-anniv-date">${Number(mm)}月${Number(dd)}日</span>
        <div class="vb-anniv-items">${items.join("")}</div>
      </div>
      <button type="button" class="vb-anniv-close" aria-label="关闭纪念条" title="关闭">
        <svg viewBox="0 0 16 16" width="13" height="13" fill="none"><path d="M4 4l8 8M12 4l-8 8" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>
      </button>
    `;

    strip.querySelector(".vb-anniv-close").addEventListener("click", () => {
      annivDismissed = true;
      strip.remove();
    });

    const toolbar = rankingView.querySelector(".toolbar");
    if (toolbar) rankingView.insertBefore(strip, toolbar);
  }

  function renderSpotlightKtvBadge(song) {
    const cov = window.__HOLO_KTV_COVERAGE__;
    const entry = cov && cov.bySong && cov.bySong[song.id];
    if (!entry) return "";
    const exact = Array.isArray(entry.exact) ? entry.exact : [];
    const other = Array.isArray(entry.other) ? entry.other : [];
    if (exact.length > 0) {
      if (exact.length === 1 && other.length === 0) {
        const ktvList = (window.__HOLO_KTV_DATA__ && window.__HOLO_KTV_DATA__.videos) || [];
        const v = ktvList.find((item) => item && item.bvid === exact[0]);
        const url = (v && v.url) || `https://www.bilibili.com/video/${encodeURIComponent(exact[0])}/`;
        return `<a class="badge badge-ktv-exact" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer" title="打开 B 站 KTV 字幕">KTV</a>`;
      }
      return `<button type="button" class="badge badge-ktv-exact" data-ktv-pop="${escapeHtml(song.id)}" title="查看关联的 KTV 字幕视频">KTV ${exact.length}</button>`;
    }
    if (other.length > 0) {
      return `<button type="button" class="badge badge-ktv-other" data-ktv-pop="${escapeHtml(song.id)}" title="暂无同演唱者版本，点击查看同曲其他版本">他版 KTV</button>`;
    }
    return "";
  }

  // 2. Rebuilt Top-3 Stage Spotlight: Exact 1 Left + 2 Stacked Right Bento Rectangle (Zero White Void, Zero Overlay Text)
  function renderSpotlight() {
    const rankingView = document.getElementById("rankingView");
    const songList = document.getElementById("songList");
    const statusStrip = document.getElementById("rankingStatusBar");
    if (!rankingView || !songList) return;

    const isGrid = songList.classList.contains("view-grid");
    const isFiltered = statusStrip && !statusStrip.classList.contains("hidden");
    const rows = Array.from(songList.querySelectorAll(".song-row"));

    let spotEl = document.getElementById("vbSpotlight");
    if (isGrid || isFiltered || rows.length < 3) {
      if (spotEl) spotEl.remove();
      songList.classList.remove("vb-has-spotlight");
      return;
    }

    const top3Pairs = rows
      .slice(0, 3)
      .map((r) => ({ row: r, song: songsById.get(extractVideoId(r)) }))
      .filter((x) => Boolean(x.song));

    if (top3Pairs.length < 3) {
      if (spotEl) spotEl.remove();
      songList.classList.remove("vb-has-spotlight");
      return;
    }

    if (!spotEl) {
      spotEl = document.createElement("div");
      spotEl.id = "vbSpotlight";
      spotEl.className = "vb-spotlight";
      songList.parentNode.insertBefore(spotEl, songList);
    }

    songList.classList.add("vb-has-spotlight");

    const buildCard = (pair, rank, isPrimary) => {
      const song = pair.song;
      const ytUrl = `https://www.youtube.com/watch?v=${encodeURIComponent(song.id)}`;
      const thumbUrl = isPrimary
        ? `https://i.ytimg.com/vi/${encodeURIComponent(song.id)}/hqdefault.jpg`
        : `https://i.ytimg.com/vi/${encodeURIComponent(song.id)}/mqdefault.jpg`;
      const primaryId = song.soloMember || (song.members && song.members[0]);
      const c = primaryId ? getColor(primaryId) : "";
      const styleAttr = c ? ` style="--spot-color:${escapeHtml(c)}"` : "";
      const typeBadge =
        song.type === "original"
          ? `<span class="badge badge-original">原创</span>`
          : `<span class="badge badge-cover">翻唱</span>`;
      const verBadgeEl = pair.row ? pair.row.querySelector(".badge-ver-topic, .badge-ver-live, .badge-ver-short") : null;
      const verBadge = verBadgeEl ? verBadgeEl.outerHTML : "";
      const verGroupEl = pair.row ? pair.row.querySelector("[data-ver-pop]") : null;
      const verGroupBtn = verGroupEl ? verGroupEl.outerHTML : "";
      const ktvBadge = renderSpotlightKtvBadge(song);
      const zhHtml = shouldShowZh(song) ? `<div class="vb-spot-zh">${escapeHtml(song._zhTitle)}</div>` : "";
      const singers = renderSingerChips(song, 2);
      const isPlaying = playingSongId === song.id;
      const playIcon = isPlaying
        ? '<span class="vb-eq"><i></i><i></i><i></i></span>'
        : '<svg viewBox="0 0 14 14" width="12" height="12" fill="currentColor"><polygon points="3,2 12,7 3,12"/></svg>';

      if (isPrimary) {
        return `
          <article class="vb-spot-lead ${isPlaying ? "vb-is-playing" : ""}" data-vb-song="${escapeHtml(song.id)}"${styleAttr}>
            <div class="vb-lead-sleeve">
              <div class="vb-vinyl-disc" aria-hidden="true">
                <span class="vb-vinyl-label"></span>
              </div>
              <div class="vb-spot-cover">
                <a href="${ytUrl}" target="_blank" rel="noopener noreferrer" aria-label="在 YouTube 打开 ${escapeHtml(song.title)}">
                  <img src="${thumbUrl}" alt="${escapeHtml(song.title)}" loading="eager" />
                </a>
                <button type="button" class="vb-dock-trigger" data-vb-play="${escapeHtml(song.id)}" title="迷你舞台连播" aria-label="迷你舞台连播">${playIcon}</button>
              </div>
            </div>
            <div class="vb-lead-foot">
              <div class="vb-lead-head">
                <span class="vb-editorial-rank is-1">01</span>
                <div class="vb-lead-titles">
                  <a class="vb-spot-title is-lead" href="${ytUrl}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(song.title)}">${escapeHtml(song.title)}</a>
                  ${zhHtml}
                </div>
                <div class="vb-spot-views" title="${Number(song.views).toLocaleString("en-US")} 次播放">
                  <strong>${formatCompactViews(song.views)}</strong>
                  ${song.publishDate ? `<span>${escapeHtml(song.publishDate)}</span>` : ""}
                </div>
              </div>
              <div class="meta-tags">
                ${typeBadge}
                ${verBadge}
                ${verGroupBtn}
                ${ktvBadge}
                ${singers}
              </div>
            </div>
          </article>
        `;
      }

      return `
        <article class="vb-spot-side ${isPlaying ? "vb-is-playing" : ""}" data-vb-song="${escapeHtml(song.id)}"${styleAttr}>
          <div class="vb-spot-cover vb-side-cover">
            <a href="${ytUrl}" target="_blank" rel="noopener noreferrer" aria-label="在 YouTube 打开 ${escapeHtml(song.title)}">
              <img src="${thumbUrl}" alt="${escapeHtml(song.title)}" loading="eager" />
            </a>
            <button type="button" class="vb-dock-trigger" data-vb-play="${escapeHtml(song.id)}" title="迷你舞台连播" aria-label="迷你舞台连播">${playIcon}</button>
          </div>
          <div class="vb-side-body">
            <div class="vb-side-top">
              <span class="vb-editorial-rank">0${rank}</span>
              <span class="vb-side-views" title="${Number(song.views).toLocaleString("en-US")} 次播放">${formatCompactViews(song.views)}</span>
            </div>
            <a class="vb-spot-title" href="${ytUrl}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(song.title)}">${escapeHtml(song.title)}</a>
            ${zhHtml}
            <div class="meta-tags">
              ${typeBadge}
              ${verBadge}
              ${verGroupBtn}
              ${ktvBadge}
              ${singers}
            </div>
          </div>
        </article>
      `;
    };

    spotEl.innerHTML = `
      ${buildCard(top3Pairs[0], 1, true)}
      <div class="vb-spot-stack">
        ${buildCard(top3Pairs[1], 2, false)}
        ${buildCard(top3Pairs[2], 3, false)}
      </div>
    `;
  }

  // 3. Playback Milestone Threshold Dividers (1亿 / 5,000万 / 1,000万 / 500万 / 100万)
  function renderMilestones() {
    const songList = document.getElementById("songList");
    const sortFilter = document.getElementById("sortFilter");
    if (!songList) return;

    songList.querySelectorAll(".vb-milestone").forEach((el) => el.remove());

    if (songList.classList.contains("view-grid")) return;
    if (sortFilter && sortFilter.value !== "views_desc") return;

    const hasSpot = songList.classList.contains("vb-has-spotlight");
    const rows = Array.from(songList.querySelectorAll(".song-row"));
    let lastTierLabel = "";

    rows.forEach((row, idx) => {
      if (hasSpot && idx < 3) return;
      const vid = extractVideoId(row);
      const song = songsById.get(vid);
      if (!song) return;
      const tier = MILESTONES.find((t) => (song.views || 0) >= t.min);
      const label = tier ? tier.label : "";
      if (label && label !== lastTierLabel) {
        const div = document.createElement("div");
        div.className = `vb-milestone ${tier.tier}`;
        div.innerHTML = `<span class="vb-milestone-tick" aria-hidden="true"></span><span class="vb-milestone-code">${tier.code}</span><span class="vb-milestone-label">${label}</span><span class="vb-milestone-line" aria-hidden="true"></span>`;
        songList.insertBefore(div, row);
        lastTierLabel = label;
      } else if (!label && lastTierLabel) {
        lastTierLabel = "";
      }
    });
  }

  // 4. Member Collab Page — Auto-Computed Best Collab Partners (最佳搭档筛选)
  function applyPartnerFilterToCollabList() {
    const list = document.getElementById("memberCollabList");
    if (!list) return;
    let visible = 0;
    list.querySelectorAll(".song-row").forEach((row) => {
      if (!activePartnerId) {
        row.classList.remove("hidden");
        visible++;
        return;
      }
      const vid = extractVideoId(row);
      const song = songsById.get(vid);
      const match = song && (song.members || []).includes(activePartnerId);
      row.classList.toggle("hidden", !match);
      if (match) visible++;
    });
    const hint = document.getElementById("memberCollabCountHint");
    if (hint) {
      if (!activePartnerId) {
        if (hint.dataset.origHint) {
          hint.textContent = hint.dataset.origHint;
          delete hint.dataset.origHint;
        }
      } else {
        if (!hint.dataset.origHint && !hint.textContent.startsWith("与 ")) {
          hint.dataset.origHint = hint.textContent;
        }
        const pm = membersById.get(activePartnerId);
        const pName = pm ? pm.zhName || pm.name : activePartnerId;
        hint.textContent = `与 ${pName} 合作 ${visible} 首`;
      }
    }
  }

  function renderCollabPartners() {
    const collabPage = document.getElementById("memberCollabPage");
    const select = document.getElementById("quickMemberSelect");
    if (!collabPage || collabPage.classList.contains("hidden") || !select) return;

    const mid = select.value;
    if (!mid || !membersById.has(mid)) return;

    if (mid !== activePartnerMemberId) {
      activePartnerMemberId = mid;
      activePartnerId = null;
    }

    const counts = new Map();
    for (const s of data.songs || []) {
      if (!s.isCollab) continue;
      const ms = s.members || [];
      if (!ms.includes(mid)) continue;
      for (const other of ms) {
        if (other !== mid && membersById.has(other)) {
          counts.set(other, (counts.get(other) || 0) + 1);
        }
      }
    }

    const topPartners = Array.from(counts.entries())
      .sort((a, b) => b[1] - a[1])
      .slice(0, 6);

    let bar = document.getElementById("vbPartnerBar");
    if (topPartners.length === 0) {
      if (bar) bar.remove();
      return;
    }

    if (!bar) {
      bar = document.createElement("div");
      bar.id = "vbPartnerBar";
      bar.className = "vb-partner-bar";
      const controls = collabPage.querySelector(".detail-controls");
      if (controls) collabPage.insertBefore(bar, controls);
      else collabPage.prepend(bar);
    }

    const chipsHtml = topPartners
      .map(([pid, cnt]) => {
        const pm = membersById.get(pid);
        const name = pm ? pm.zhName || pm.name : pid;
        const av = getAvatar(pid);
        const mc = getColor(pid);
        const mono = escapeHtml(Array.from(name)[0] || "H");
        const img = av ? `<img src="${escapeHtml(av)}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()" />` : "";
        const isActive = activePartnerId === pid;
        return `<button type="button" class="vb-partner-chip ${isActive ? "active" : ""}" data-vb-partner="${escapeHtml(pid)}" style="--p-color:${escapeHtml(mc || "var(--accent)")}"><span class="av-frame av-pill" style="--av-color:${escapeHtml(mc || "var(--accent)")}"><span class="av-fallback">${mono}</span>${img}</span><span>${escapeHtml(name)}</span><span class="vb-partner-cnt">${cnt}</span></button>`;
      })
      .join("");

    bar.innerHTML = `<span class="vb-partner-label">常驻搭档</span><div class="vb-partner-chips">${chipsHtml}</div>`;

    bar.querySelectorAll("[data-vb-partner]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const pid = btn.dataset.vbPartner;
        activePartnerId = activePartnerId === pid ? null : pid;
        renderCollabPartners();
        applyPartnerFilterToCollabList();
      });
    });

    applyPartnerFilterToCollabList();
  }

  // 5. Inject Dock Play Triggers on Song Rows
  function injectDockTriggers(container) {
    if (!container) return;
    container.querySelectorAll(".song-row").forEach((row) => {
      const vid = extractVideoId(row);
      if (!vid) return;
      row.dataset.vbSong = vid;
      const isPlaying = playingSongId === vid;
      row.classList.toggle("vb-is-playing", isPlaying);

      const thumb = row.querySelector(".thumb-link");
      if (!thumb) return;
      let btn = thumb.querySelector(".vb-dock-trigger");
      if (!btn) {
        btn = document.createElement("button");
        btn.type = "button";
        btn.className = "vb-dock-trigger";
        btn.title = "迷你舞台连播";
        btn.setAttribute("aria-label", "迷你舞台连播");
        thumb.appendChild(btn);
      }
      btn.dataset.vbPlay = vid;
      btn.innerHTML = isPlaying
        ? '<span class="vb-eq"><i></i><i></i><i></i></span>'
        : '<svg viewBox="0 0 14 14" width="12" height="12" fill="currentColor"><polygon points="3,2 12,7 3,12"/></svg>';
    });
  }

  // 6. Docked Mini Stage Player (with Minimize-to-Slim-Bar so it never obstructs views)
  const dock = document.createElement("aside");
  dock.id = "vbMiniDock";
  dock.className = "vb-mini-dock";
  dock.setAttribute("aria-label", "迷你舞台连播");
  dock.innerHTML = `
    <div id="vbDockMedia" class="vb-dock-media"></div>
    <div class="vb-dock-bar">
      <div id="vbDockDisc" class="vb-dock-disc" aria-hidden="true">
        <img id="vbDockDiscImg" src="" alt="" />
        <span class="vb-dock-spindle"></span>
      </div>
      <div class="vb-dock-info">
        <div id="vbDockTitle" class="vb-dock-title"></div>
        <div id="vbDockSub" class="vb-dock-sub"></div>
      </div>
      <div class="vb-dock-controls">
        <button id="vbDockPrev" class="vb-dock-btn" type="button" title="上一首" aria-label="上一首">
          <svg viewBox="0 0 16 16" width="14" height="14" fill="currentColor"><path d="M4 3.5h1.5v9H4v-9Zm8.5.4L6.2 8l6.3 4.1V3.9Z"/></svg>
        </button>
        <button id="vbDockNext" class="vb-dock-btn" type="button" title="下一首" aria-label="下一首">
          <svg viewBox="0 0 16 16" width="14" height="14" fill="currentColor"><path d="M10.5 3.5H12v9h-1.5v-9ZM3.5 3.9 9.8 8l-6.3 4.1V3.9Z"/></svg>
        </button>
        <button id="vbDockMin" class="vb-dock-btn" type="button" title="收起 / 展开画面" aria-label="收起或展开画面">
          <svg viewBox="0 0 16 16" width="14" height="14" fill="none"><path d="M3.5 10.5h9" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg>
        </button>
        <a id="vbDockExt" class="vb-dock-btn" href="#" target="_blank" rel="noopener noreferrer" title="在 YouTube 打开" aria-label="在 YouTube 打开">
          <svg viewBox="0 0 14 14" width="13" height="13" fill="none"><path d="M5.5 3H3a1 1 0 0 0-1 1v7a1 1 0 0 0 1 1h7a1 1 0 0 0 1-1V8.5M8 2h4v4M12 2L6.5 7.5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
        </a>
        <button id="vbDockClose" class="vb-dock-btn" type="button" title="关闭" aria-label="关闭播放器">
          <svg viewBox="0 0 16 16" width="14" height="14" fill="none"><path d="M4 4l8 8M12 4l-8 8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg>
        </button>
      </div>
    </div>
  `;
  document.body.appendChild(dock);

  function collectActiveQueue(songId) {
    const visibleLists = ["memberSoloList", "memberCollabList", "songList"];
    for (const id of visibleLists) {
      const el = document.getElementById(id);
      if (!el || el.offsetParent === null) continue;
      const ids = Array.from(el.querySelectorAll(".song-row:not(.hidden)"))
        .map((r) => extractVideoId(r))
        .filter(Boolean);
      if (ids.includes(songId)) return ids;
    }
    return [songId];
  }

  function playInDock(songId) {
    const song = songsById.get(songId);
    if (!song) return;
    currentQueue = collectActiveQueue(songId);
    currentIndex = currentQueue.indexOf(songId);
    playingSongId = songId;

    const primaryId = song.soloMember || (song.members && song.members[0]);
    const c = primaryId ? getColor(primaryId) : "";
    if (c) dock.style.setProperty("--dock-accent", c);
    else dock.style.removeProperty("--dock-accent");

    const ytUrl = `https://www.youtube.com/watch?v=${encodeURIComponent(song.id)}`;
    const mediaEl = document.getElementById("vbDockMedia");
    const isFileProtocol = window.location.protocol === "file:";

    if (isFileProtocol) {
      const hq = `https://i.ytimg.com/vi/${encodeURIComponent(song.id)}/hqdefault.jpg`;
      mediaEl.innerHTML = `
        <a class="vb-dock-offline-cover" href="${ytUrl}" target="_blank" rel="noopener noreferrer">
          <img src="${hq}" alt="${escapeHtml(song.title)}" />
          <span class="vb-dock-yt-pill">
            <svg viewBox="0 0 14 14" width="12" height="12" fill="currentColor"><polygon points="3,2 12,7 3,12"/></svg>
            <span>去 YouTube 播放</span>
          </span>
        </a>
      `;
    } else {
      const embedUrl = `https://www.youtube-nocookie.com/embed/${encodeURIComponent(song.id)}?autoplay=1&rel=0`;
      mediaEl.innerHTML = `<iframe src="${embedUrl}" title="${escapeHtml(song.title)}" allow="autoplay; encrypted-media; picture-in-picture" allowfullscreen></iframe>`;
    }

    const discImg = document.getElementById("vbDockDiscImg");
    if (discImg) {
      discImg.src = `https://i.ytimg.com/vi/${encodeURIComponent(song.id)}/default.jpg`;
    }
    document.getElementById("vbDockTitle").textContent = song.title;
    const singerNames = (song.members || [])
      .slice(0, 3)
      .map((mid) => {
        const m = membersById.get(mid);
        return m ? m.zhName || m.name : mid;
      })
      .join(" / ");
    document.getElementById("vbDockSub").textContent = `${singerNames || song.channel || ""}  ${formatCompactViews(song.views)}`;
    document.getElementById("vbDockExt").href = ytUrl;

    dock.classList.add("is-open");
    document.body.classList.add("vb-dock-open");
    refreshAll();
  }

  function closeDock() {
    playingSongId = "";
    dockMinimized = false;
    dock.classList.remove("is-open", "is-minimized");
    document.body.classList.remove("vb-dock-open");
    document.getElementById("vbDockMedia").innerHTML = "";
    refreshAll();
  }

  document.getElementById("vbDockClose").addEventListener("click", closeDock);
  document.getElementById("vbDockMin").addEventListener("click", () => {
    dockMinimized = !dockMinimized;
    dock.classList.toggle("is-minimized", dockMinimized);
  });
  document.getElementById("vbDockPrev").addEventListener("click", () => {
    if (!currentQueue.length) return;
    const prev = (currentIndex - 1 + currentQueue.length) % currentQueue.length;
    playInDock(currentQueue[prev]);
  });
  document.getElementById("vbDockNext").addEventListener("click", () => {
    if (!currentQueue.length) return;
    const next = (currentIndex + 1) % currentQueue.length;
    playInDock(currentQueue[next]);
  });

  document.addEventListener("click", (e) => {
    const trigger = e.target.closest("[data-vb-play]");
    if (!trigger) return;
    e.preventDefault();
    e.stopPropagation();
    playInDock(trigger.dataset.vbPlay);
  });

  // Safe non-reentrant observer
  let isRefreshing = false;

  function refreshAll() {
    if (isRefreshing) return;
    isRefreshing = true;
    mo.disconnect();
    try {
      renderAnniversaryStrip();
      renderSpotlight();
      renderMilestones();
      renderCollabPartners();
      injectDockTriggers(document.getElementById("songList"));
      injectDockTriggers(document.getElementById("memberSoloList"));
      injectDockTriggers(document.getElementById("memberCollabList"));
    } finally {
      observeLists();
      isRefreshing = false;
    }
  }

  const mo = new MutationObserver(refreshAll);

  function observeLists() {
    ["songList", "memberSoloList", "memberCollabList", "memberCollabPage"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) mo.observe(el, { childList: true, attributes: true, attributeFilter: ["class"] });
    });
  }

  const viewToggleList = document.getElementById("viewToggleList");
  const viewToggleGrid = document.getElementById("viewToggleGrid");
  if (viewToggleList) viewToggleList.addEventListener("click", () => setTimeout(refreshAll, 0));
  if (viewToggleGrid) viewToggleGrid.addEventListener("click", () => setTimeout(refreshAll, 0));

  refreshAll();
})();
