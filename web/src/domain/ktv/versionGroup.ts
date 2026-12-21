import type { KtvCoverageData, KtvUploader, KtvVideo, Member, Song } from "@/types";
import { normalizeKtvDate } from "@/domain/format";
import { buildKtvCoverageReverseMap, type KtvCoverageReverseEntry } from "./coverage";

export interface KtvCoreTitle {
  display: string;
  key: string;
}

export type KtvLangVersionKey = "bilingual" | "en_adapt" | "ja_adapt";

export interface KtvLangVersionTag {
  label: string;
  key: KtvLangVersionKey;
  isLyricAdapt: boolean;
  cls: string;
}

export interface KtvVocalTag {
  label: string;
  cls: string;
}

export interface KtvVersionGroupBundle {
  clicked: KtvVideo;
  items: KtvVideo[];
  matchedSongs: Song[];
  isOutOfCatalog: boolean;
  headingTitle: string;
  uploaders: KtvUploader[];
}

export interface CollectKtvVersionGroupContext {
  visibleVideos: readonly KtvVideo[];
  uploaders: readonly KtvUploader[];
  coverage: KtvCoverageData | null | undefined;
  reverseMap?: ReadonlyMap<string, KtvCoverageReverseEntry>;
  songsById: ReadonlyMap<string, Song>;
  membersById: ReadonlyMap<string, Member>;
}

const JP_MEMBER_HINTS: readonly string[] = [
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
  "フブキ", "クロヱ", "こより", "はあちゃま", "ラミィ", "ぼたん", "ポルカ",
];

/**
 * 逐字移植自 assets/app.js `extractKtvCoreTitle`（L2073–2123）。
 * 严禁随意改动任何正则字符，任何调整须同步更新正则快照测试。
 */
export function extractKtvCoreTitle(
  rawTitle: string | null | undefined,
  singerIds: readonly string[] = [],
  groupIds: readonly string[] = [],
  membersById: ReadonlyMap<string, Member> = new Map()
): KtvCoreTitle {
  let t = String(rawTitle || "").normalize("NFKC");
  // 去掉所有方括号标签（如 【纯k自用】【ニコカラ】【on vocal】【中日字幕】【カラオケ】）
  t = t.replace(/【[^】]*】|\[[^\]]*\]/g, " ");
  // 去掉圆括号里的 vocal / ktv / 字幕 / 伴奏 / ver 修饰
  t = t.replace(
    /[（(][^）)]*(?:on\s*vocal|off\s*vocal|vocal|ktv|纯k|純k|伴奏|字幕|假名|罗马音|羅馬音|中日|双语|雙語|ニコカラ|カラオケ|cover|original|live|ver\.?|mv|full|short|练歌|練歌|跟唱|纯享|純享|合集|4k|hd|60fps)[^）)]*[）)]/gi,
    " "
  );
  // 去掉常见的 vocal / ktv 裸词
  t = t.replace(
    /\b(?:on\s*[&/／]\s*off\s*vocal|on\s*vocal|off\s*vocal|ktv|karaoke|offvocal|onvocal|cover|covered\s*by|original|official|mv|pv|live\s*ver\.?|ver\.?|hololive|ホロライブ)\b/gi,
    " "
  );
  t = t.replace(
    /ニコカラ|カラオケ|纯k自用|純k自用|纯k|純k|伴奏|中日双语|中日雙語|中日字幕|中文字幕|双语字幕|雙語字幕|动态歌词|動態歌詞|特效字幕|歌词字幕|歌詞字幕|罗马音|羅馬音|平假名|假名|注音|练歌|練歌|跟唱|纯享|純享|歌ってみた|翻唱|原曲|自用|全曲|高音质|无损/gi,
    " "
  );

  // 去掉该条视频已知演唱者与组合名，减少「歌手 - 歌名」与「歌名 / 歌手」差异
  const removeTokens: string[] = [];
  for (const mid of singerIds || []) {
    const m = membersById.get(mid);
    if (m) {
      if (m.name) removeTokens.push(m.name);
      if (m.zhName) removeTokens.push(m.zhName);
    }
  }
  for (const g of groupIds || []) {
    if (g) removeTokens.push(g);
  }
  for (const jp of JP_MEMBER_HINTS) removeTokens.push(jp);

  removeTokens.sort((a, b) => b.length - a.length);
  for (const tok of removeTokens) {
    if (!tok || tok.length < 2) continue;
    const esc = tok.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    t = t.replace(new RegExp(esc, "gi"), " ");
  }

  const cleanedDisplay = t
    .replace(/^[\s\-–—_/／|｜·•・:：,，'"「」『』]+|[\s\-–—_/／|｜·•・:：,，'"「」『』]+$/g, "")
    .replace(/\s+/g, " ")
    .trim();
  const normKey = cleanedDisplay
    .toLowerCase()
    .replace(/[\s\-–—_/／|｜·•・!！?？,，。.：:；;'"“”‘’()（）\[\]【】「」『』\\~～♡♥☆★]+/g, "");
  return { display: cleanedDisplay || String(rawTitle || "").trim(), key: normKey };
}

/**
 * 逐字移植自 assets/app.js `getKtvLangVersionTag`（L2125–2181）。
 */
export function getKtvLangVersionTag(
  video: Pick<KtvVideo, "title"> | null | undefined
): KtvLangVersionTag | null {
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

/**
 * 逐字移植自 assets/app.js `parseKtvVersionLabel`（L2183–2205）。
 */
export function parseKtvVersionLabel(
  video: Pick<KtvVideo, "title">,
  matchedSongs: readonly Pick<Song, "type">[] = []
): string {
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

/**
 * 逐字移植自 assets/app.js `parseKtvVocalTags`（L2207–2234）。
 */
export function parseKtvVocalTags(video: Pick<KtvVideo, "title">): KtvVocalTag[] {
  const title = String(video.title || "");
  const hasOn = /\bon[\s_-]*vocal\b|有原唱|含原唱|原唱版|跟唱版|导唱/i.test(title);
  const hasOff = /\boff[\s_-]*vocal\b|无原唱|无人声|去人声/i.test(title);
  const hasBoth =
    /on\s*[&＆/／+＋・]\s*off\s*vocal|off\s*[&＆/／+＋・]\s*on\s*vocal|双轨|雙軌/i.test(title);
  const hasInst = /伴奏|instrumental|\binst\.?\b|カラオケ音源/i.test(title);
  const hasPureK = /纯k|純k|纯享k/i.test(title);

  const tags: KtvVocalTag[] = [];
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

/**
 * 逐字移植自 assets/app.js `collectKtvVersionGroup`（L2236–2309）。
 */
export function collectKtvVersionGroup(
  clickedBvid: string,
  ctx: CollectKtvVersionGroupContext
): KtvVersionGroupBundle | null {
  const allVideos = ctx.visibleVideos;
  const clicked = allVideos.find((v) => v.bvid === clickedBvid);
  if (!clicked) return null;

  const bySong = ctx.coverage?.bySong ?? {};
  const revMap = ctx.reverseMap ?? buildKtvCoverageReverseMap(ctx.coverage);
  const revInfo = revMap.get(clickedBvid);

  const matchedSongIds = new Set<string>();
  const candidateBvids = new Set<string>([clickedBvid]);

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
  const clickedCore = extractKtvCoreTitle(
    clicked.title,
    clicked.singerIds,
    clicked.groupIds,
    ctx.membersById
  );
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
      const vCore = extractKtvCoreTitle(v.title, v.singerIds, v.groupIds, ctx.membersById);
      if (vCore.key && vCore.key === clickedCore.key) {
        candidateBvids.add(v.bvid);
      }
    }
  }

  const byBvid = new Map(allVideos.map((v) => [v.bvid, v]));
  const items: KtvVideo[] = [];
  for (const b of candidateBvids) {
    const found = byBvid.get(b);
    if (found) items.push(found);
  }

  // 默认按播放量降序（同播放量再按发布日期降序），不强制置顶站长
  items.sort((a, b) => {
    const vd = (Number(b.views) || 0) - (Number(a.views) || 0);
    if (vd !== 0) return vd;
    const dd = normalizeKtvDate(b.publishDate).localeCompare(normalizeKtvDate(a.publishDate));
    if (dd !== 0) return dd;
    return String(a.bvid || "").localeCompare(String(b.bvid || ""));
  });

  const matchedSongs: Song[] = [];
  for (const id of matchedSongIds) {
    const song = ctx.songsById.get(id);
    if (song) matchedSongs.push(song);
  }
  const isOutOfCatalog = matchedSongs.length === 0;

  return {
    clicked,
    items,
    matchedSongs,
    isOutOfCatalog,
    headingTitle: matchedSongs[0] ? matchedSongs[0].title : clickedCore.display || clicked.title,
    uploaders: [...ctx.uploaders],
  };
}
