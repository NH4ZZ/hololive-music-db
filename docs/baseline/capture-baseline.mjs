#!/usr/bin/env node
/**
 * 旧版前端（index.html + assets/app.js）行为基线采集脚本。
 *
 * 用途：在 Vue 3 重构前，用无头 Chrome 真实运行旧版页面，按若干 hash 状态
 * 抓取渲染后的 DOM，提取计数 / 列表顺序等关键结果，写入
 * docs/baseline/legacy-snapshot.json，供后续阶段做一致性对比。
 *
 * 仅读取仓库文件，不修改任何数据或管线文件。零 npm 依赖。
 *
 * 用法（在仓库根目录）：
 *   node docs/baseline/capture-baseline.mjs
 *   CHROME_PATH="C:/Program Files/Google/Chrome/Application/chrome.exe" node docs/baseline/capture-baseline.mjs
 */
import http from "node:http";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import vm from "node:vm";
import { gzipSync } from "node:zlib";
import { spawn, execSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const OUT_FILE = path.join(ROOT, "docs", "baseline", "legacy-snapshot.json");
const INPUT_FILE = path.join(ROOT, "docs", "baseline", "legacy-inputs.json.gz");
const LIST_SAMPLE = 30; // 每个列表记录前 N 项顺序

// ---------- 工具 ----------
function findChrome() {
  const candidates = [
    process.env.CHROME_PATH,
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  ].filter(Boolean);
  const hit = candidates.find((p) => fs.existsSync(p));
  if (!hit) throw new Error("未找到 Chrome/Edge，请设置 CHROME_PATH");
  return hit;
}

function loadWindowGlobal(relPath, varName) {
  const code = fs.readFileSync(path.join(ROOT, relPath), "utf8");
  const sandbox = { window: {} };
  vm.runInNewContext(code, sandbox, { filename: relPath });
  return sandbox.window[varName];
}

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".jpg": "image/jpeg",
  ".png": "image/png",
  ".svg": "image/svg+xml",
};

function startStaticServer() {
  const server = http.createServer((req, res) => {
    const urlPath = decodeURIComponent(new URL(req.url, "http://x").pathname);
    const filePath = path.join(ROOT, urlPath === "/" ? "index.html" : urlPath);
    if (!filePath.startsWith(ROOT) || !fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
      res.writeHead(404);
      res.end("not found");
      return;
    }
    res.writeHead(200, { "Content-Type": MIME[path.extname(filePath)] || "application/octet-stream" });
    fs.createReadStream(filePath).pipe(res);
  });
  return new Promise((resolve) => server.listen(0, "127.0.0.1", () => resolve(server)));
}

// 注意：必须异步 spawn，否则会阻塞本进程内的静态服务器导致 Chrome 请求无响应
function dumpDom(chrome, url, profileDir) {
  return new Promise((resolve, reject) => {
  const child = spawn(
    chrome,
    [
      "--headless=new",
      "--disable-gpu",
      "--no-first-run",
      "--no-default-browser-check",
      "--blink-settings=imagesEnabled=false",
      `--user-data-dir=${profileDir}`,
      "--virtual-time-budget=15000",
      "--window-size=1440,2000",
      "--dump-dom",
      url,
    ],
    { stdio: ["ignore", "pipe", "pipe"] }
  );
  const out = [];
  let err = "";
  const timer = setTimeout(() => child.kill(), 120000);
  child.stdout.on("data", (d) => out.push(d));
  child.stderr.on("data", (d) => (err += d));
  child.on("close", (code) => {
    clearTimeout(timer);
    const html = Buffer.concat(out).toString("utf8");
    if (code !== 0 || !html) reject(new Error(`Chrome dump 失败 (${url}): code=${code} ${err.slice(-500)}`));
    else resolve(html);
  });
  });
}

function decodeEntities(s) {
  return String(s || "")
    .replace(/&nbsp;/g, " ")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&amp;/g, "&");
}

function stripTags(s) {
  return decodeEntities(String(s || "").replace(/<[^>]*>/g, " ")).replace(/\s+/g, " ").trim();
}

/** 取 id=startId 元素起、到 endMarker 之前的 HTML 片段（旧版 DOM 结构固定，足够稳定） */
function sliceBetween(html, startId, endMarker) {
  const start = html.indexOf(`id="${startId}"`);
  if (start < 0) return "";
  const end = endMarker ? html.indexOf(endMarker, start + 1) : -1;
  return html.slice(start, end > start ? end : undefined);
}

function textById(html, id) {
  const m = html.match(new RegExp(`id="${id}"[^>]*>([\\s\\S]*?)</(span|div|strong|button|h2|h3)>`));
  return m ? stripTags(m[1]) : null;
}

function classOf(html, id) {
  const m = html.match(new RegExp(`<[a-z]+[^>]*id="${id}"[^>]*>`));
  if (!m) return null;
  const c = m[0].match(/class="([^"]*)"/);
  return c ? c[1] : "";
}

function songIdsIn(fragment) {
  return [...fragment.matchAll(/class="thumb-link" href="https:\/\/www\.youtube\.com\/watch\?v=([^"&]+)"/g)].map((m) =>
    decodeURIComponent(m[1])
  );
}

function rankingRowExtras(fragment) {
  const rows = fragment.split('<article class="song-row').slice(1);
  return rows.map((row) => {
    const id = (row.match(/watch\?v=([^"&]+)"/) || [])[1] || "";
    const rank = stripTags((row.match(/class="rank-num[^"]*">([\s\S]*?)<\/span>/) || [])[1] || "");
    const ver = (row.match(/data-ver-pop="[^"]*"[^>]*>\+(\d+)/) || [])[1];
    const ktv = (row.match(/class="badge[^"]*ktv[^"]*"[^>]*>([\s\S]*?)<\/(span|button)>/) || [])[1];
    return { id: decodeURIComponent(id), rank, extraVersions: ver ? Number(ver) : 0, ktvBadge: ktv ? stripTags(ktv) : "" };
  });
}

function ktvBvidsIn(fragment) {
  return [...fragment.matchAll(/<article class="ktv-card" data-ktv-bvid="([^"]+)"/g)].map((m) => m[1]);
}

function extractPage(html) {
  const tabIds = ["tabCountAll", "tabCountOrig", "tabCountCover", "tabCountCollab", "tabCountMembers", "tabCountKtv", "tabCountAkatsuki"];
  const tabCounts = Object.fromEntries(tabIds.map((id) => [id, textById(html, id)]));
  const activeTab = (html.match(/class="tab-btn[^"]*\bactive\b[^"]*"[^>]*data-tab="([^"]+)"/) || [])[1] || null;

  const songList = sliceBetween(html, "songList", 'id="paginationBar"');
  const rankingRows = rankingRowExtras(songList);
  const memberGrid = sliceBetween(html, "memberGrid", 'id="memberDetail"');
  const soloList = sliceBetween(html, "memberSoloList", 'id="memberArchiveSection"');
  const collabList = sliceBetween(html, "memberCollabList", "</section>");
  const ktvGrid = sliceBetween(html, "ktvVideoGrid", "</section>");
  const akList = sliceBetween(html, "akatsukiSongList", "</section>");
  const ktvBvids = ktvBvidsIn(ktvGrid);

  return {
    activeTab,
    tabCounts,
    statViews: textById(html, "statViews"),
    ranking: {
      viewHidden: (classOf(html, "rankingView") || "").includes("hidden"),
      summary: textById(html, "rankingSummary"),
      renderedRows: rankingRows.length,
      paginationHidden: (classOf(html, "paginationBar") || "").includes("hidden"),
      loadMoreText: textById(html, "loadMoreBtn"),
      top: rankingRows.slice(0, LIST_SAMPLE),
    },
    members: {
      directoryCards: (memberGrid.match(/data-open-member="/g) || []).length,
      directoryOrder: [...memberGrid.matchAll(/data-open-member="([^"]+)"/g)].map((m) => decodeEntities(m[1])).slice(0, LIST_SAMPLE),
      soloCountHint: textById(html, "memberSoloCountHint"),
      soloModeCount: textById(html, "memberSoloModeCount"),
      collabEntryMeta: textById(html, "memberCollabEntryMeta"),
      collabCountHint: textById(html, "memberCollabCountHint"),
      soloTop: songIdsIn(soloList).slice(0, LIST_SAMPLE),
      soloRendered: songIdsIn(soloList).length,
      collabTop: songIdsIn(collabList).slice(0, LIST_SAMPLE),
      collabRendered: songIdsIn(collabList).length,
      archiveCount: textById(html, "memberArchiveCount"),
    },
    ktv: {
      summary: textById(html, "ktvSummary"),
      statsMeta: stripTags(sliceBetween(html, "ktvStatsMeta", 'id="ktvSortFilter"').replace(/^[^>]*>/, "").replace(/<select[\s\S]*$/, "")),
      cards: ktvBvids.length,
      top: ktvBvids.slice(0, LIST_SAMPLE),
      hiddenBannerHidden: (classOf(html, "ktvHiddenBanner") || "").includes("hidden"),
    },
    akatsuki: {
      summary: textById(html, "akatsukiSummary"),
      rendered: songIdsIn(akList).length,
      top: songIdsIn(akList).slice(0, LIST_SAMPLE),
    },
  };
}

// ---------- 数据层统计（直接读取管线产物，不经旧版逻辑） ----------
function readInputs() {
  return {
    songsJson: JSON.parse(fs.readFileSync(path.join(ROOT, "data/songs.json"), "utf8")),
    ktvData: loadWindowGlobal("assets/ktv_videos.js", "__HOLO_KTV_DATA__"),
    coverage: loadWindowGlobal("assets/ktv_coverage.js", "__HOLO_KTV_COVERAGE__"),
    profiles: loadWindowGlobal("assets/member_profiles.js", "__HOLO_MEMBER_PROFILES__"),
    translations: loadWindowGlobal("assets/song_translations.js", "__HOLO_SONG_ZH__"),
    overrides: JSON.parse(fs.readFileSync(path.join(ROOT, "data/ktv_overrides.json"), "utf8")),
  };
}

function dataStats({ songsJson, ktvData: ktv, coverage: cov, overrides }) {
  const songsJs = loadWindowGlobal("data/songs.js", "__HOLO_MUSIC_DATA__");

  const byStatusTier = {};
  const pendingByUploader = {};
  for (const v of ktv.videos) {
    const k = `${v.reviewStatus}/${v.reviewTier}`;
    byStatusTier[k] = (byStatusTier[k] || 0) + 1;
    if (v.reviewStatus === "pending") {
      const key = `${v.uid} ${v.uploader}`;
      pendingByUploader[key] = (pendingByUploader[key] || 0) + 1;
    }
  }
  const groupIdCounts = {};
  for (const v of ktv.videos) for (const g of v.groupIds || []) groupIdCounts[g] = (groupIdCounts[g] || 0) + 1;

  const covStatus = { exact: 0, other: 0, none: 0 };
  for (const s of songsJson.songs) {
    const e = cov.bySong[s.id];
    if (e && (e.exact || []).length) covStatus.exact++;
    else if (e && (e.other || []).length) covStatus.other++;
    else covStatus.none++;
  }

  return {
    songs: {
      updatedAt: songsJson.updatedAt,
      count: songsJson.songs.length,
      members: songsJson.members.length,
      stats: songsJson.stats,
      songsJsEqualsJson: JSON.stringify(songsJs) === JSON.stringify(songsJson),
      akatsuki: songsJson.akatsuki ? songsJson.akatsuki.stats : null,
      versionKinds: songsJson.songs.reduce((acc, s) => {
        const k = s.versionKind || "(none)";
        acc[k] = (acc[k] || 0) + 1;
        return acc;
      }, {}),
      nonPrimaryVersions: songsJson.songs.filter((s) => s.isPrimaryVersion === false).length,
    },
    ktv: {
      updatedAt: ktv.updatedAt,
      total: ktv.videos.length,
      uploaders: ktv.uploaders.length,
      ownerUids: ktv.uploaders.filter((u) => u.isOwner).map((u) => `${u.uid} ${u.name}`),
      byStatusTier,
      pendingByUploader,
      topGroupIds: Object.entries(groupIdCounts).sort((a, b) => b[1] - a[1]).slice(0, 10),
      auditSummary: ktv.auditSummary || null,
    },
    coverage: {
      updatedAt: cov.updatedAt,
      bySongEntries: Object.keys(cov.bySong).length,
      songStatusRaw: covStatus,
      summaryTiersAll: cov.summary && cov.summary.tiers ? cov.summary.tiers.all : null,
    },
    overrides,
  };
}

// ---------- 主流程 ----------
const SCENARIOS = [
  ["default_no_hash", ""],
  ["tab_all", "#tab=all"],
  ["tab_original", "#tab=original"],
  ["tab_cover", "#tab=cover"],
  ["tab_collab", "#tab=collab"],
  ["all_ktv_missing", "#tab=all&ktv=missing"],
  ["all_ktv_other", "#tab=all&ktv=other"],
  ["all_ktv_exact", "#tab=all&ktv=exact"],
  ["all_minViews_10M", "#tab=all&minViews=10000000"],
  ["all_ktv_missing_minViews_10M", "#tab=all&ktv=missing&minViews=10000000"],
  ["cover_ktv_exact", "#tab=cover&ktv=exact"],
  ["members_directory", "#tab=members"],
  ["member_sakura_miko_solo", "#tab=members&member=Sakura+Miko"],
  ["member_sakura_miko_collab", "#tab=members&member=Sakura+Miko&memberView=collab"],
  ["member_hoshimachi_suisei_solo", "#tab=members&member=Hoshimachi+Suisei"],
  ["legacy_member_without_tab", "#member=Usada+Pekora"],
  ["tab_ktv", "#tab=ktv"],
  ["ktv_performer_sakura_miko", "#tab=ktv&ktvPerformer=member%3ASakura+Miko"],
  ["tab_akatsuki", "#tab=akatsuki"],
  ["invalid_tab_fallback", "#tab=doesnotexist"],
];

async function main() {
  const inputs = readInputs();
  const chrome = findChrome();
  const server = await startStaticServer();
  const port = server.address().port;
  const results = {};
  try {
    for (const [name, hash] of SCENARIOS) {
      const profileDir = fs.mkdtempSync(path.join(os.tmpdir(), "holo-baseline-"));
      try {
        const html = await dumpDom(chrome, `http://127.0.0.1:${port}/index.html${hash}`, profileDir);
        results[name] = { hash, ...extractPage(html) };
        process.stdout.write(`✓ ${name}\n`);
      } finally {
        fs.rmSync(profileDir, { recursive: true, force: true });
      }
    }
  } finally {
    server.close();
  }

  let commit = "";
  try {
    commit = execSync("git rev-parse HEAD", { cwd: ROOT, encoding: "utf8" }).trim();
  } catch {}

  if (JSON.stringify(readInputs()) !== JSON.stringify(inputs)) {
    throw new Error("抓取期间数据发生变化，请在更新结束后重新采集");
  }
  const snapshot = {
    capturedAt: new Date().toISOString(),
    sourceCommit: commit,
    browser: path.basename(chrome),
    note: "旧版前端在默认 localStorage（全新浏览器配置）下的渲染结果；数据随管线更新而变化，对比时须使用同一数据快照。",
    data: dataStats(inputs),
    scenarios: results,
  };
  if (!snapshot.data.songs.songsJsEqualsJson) throw new Error("songs.js 与 songs.json 不一致");
  fs.writeFileSync(INPUT_FILE, gzipSync(JSON.stringify(inputs), { level: 9 }));
  fs.writeFileSync(OUT_FILE, JSON.stringify(snapshot, null, 2) + "\n", "utf8");
  process.stdout.write(`\n已写入 ${path.relative(ROOT, OUT_FILE)}\n`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
