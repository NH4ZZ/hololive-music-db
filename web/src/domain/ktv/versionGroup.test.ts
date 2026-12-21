import { describe, expect, it } from "vitest";
import {
  collectKtvVersionGroup,
  extractKtvCoreTitle,
  getKtvLangVersionTag,
  parseKtvVersionLabel,
  parseKtvVocalTags,
} from "./versionGroup";
import type { KtvVideo, Member, Song } from "@/types";

const SAMPLE_MEMBERS = new Map<string, Member>([
  [
    "Sakura Miko",
    {
      id: "Sakura Miko",
      name: "Sakura Miko",
      zhName: "樱巫女",
      branch: "JP",
      status: "active",
      soloCount: 51,
      soloOriginalCount: 30,
      soloCoverCount: 21,
      soloViews: 100,
      collabCount: 38,
    },
  ],
  [
    "Hoshimachi Suisei",
    {
      id: "Hoshimachi Suisei",
      name: "Hoshimachi Suisei",
      zhName: "星街彗星",
      branch: "JP",
      status: "active",
      soloCount: 110,
      soloOriginalCount: 60,
      soloCoverCount: 50,
      soloViews: 1000,
      collabCount: 62,
    },
  ],
]);

describe("domain/ktv/versionGroup 正则与分组快照", () => {
  it("extractKtvCoreTitle 准确剥离方括号、圆括号修饰词与歌手名", () => {
    expect(
      extractKtvCoreTitle(
        "【KTV字幕/纯k自用】flower rhapsody  さくらみこ",
        ["Sakura Miko"],
        [],
        SAMPLE_MEMBERS
      )
    ).toEqual({ display: "flower rhapsody", key: "flowerrhapsody" });

    expect(
      extractKtvCoreTitle(
        "【ニコカラ】ビビデバ (on vocal / 中日双语字幕) - 星街彗星",
        ["Hoshimachi Suisei"],
        [],
        SAMPLE_MEMBERS
      )
    ).toEqual({ display: "ビビデバ", key: "ビビデバ" });
  });

  it("getKtvLangVersionTag 严格避免误判分部名和纯字幕说明，仅识别显式填词/双语", () => {
    // 常规曲目与分部名不误判
    expect(getKtvLangVersionTag({ title: "【KTV字幕】hololive English -Advent- Rebellion" })).toBeNull();
    expect(getKtvLangVersionTag({ title: "【中日双语字幕】ビビデバ / 星街すいせい" })).toBeNull();
    expect(getKtvLangVersionTag({ title: "【SPL逐字双语】flower rhapsody" })).toBeNull();
    expect(getKtvLangVersionTag({ title: "【KTV】测试改词未写语种" })).toBeNull();

    // 显式双语/混合
    expect(getKtvLangVersionTag({ title: "【KTV】Stellar Stellar (JP/EN ver.)" })).toMatchObject({
      key: "bilingual",
      label: "双语/混合",
      cls: "ktv-lang-bilingual",
    });
    expect(getKtvLangVersionTag({ title: "【KTV】日英混唱版测试" })).toMatchObject({
      key: "bilingual",
    });

    // 显式英语填词 / 日语填词
    expect(getKtvLangVersionTag({ title: "【KTV】IDOL (English ver.)" })).toMatchObject({
      key: "en_adapt",
      label: "英语填词",
      isLyricAdapt: true,
    });
    expect(getKtvLangVersionTag({ title: "【KTV】日语填词翻唱版" })).toMatchObject({
      key: "ja_adapt",
      label: "日语填词",
      isLyricAdapt: true,
    });
  });

  it("parseKtvVersionLabel 按优先级判定现场/改编/录音室类型", () => {
    expect(parseKtvVersionLabel({ title: "Stellar Stellar / THE FIRST TAKE" })).toBe(
      "THE FIRST TAKE"
    );
    expect(parseKtvVersionLabel({ title: "星街すいせい 生誕祭 2025" })).toBe("生诞祭 Live ver.");
    expect(parseKtvVersionLabel({ title: "hololive 5th fes. Live" })).toBe("纪念 / Fes Live ver.");
    expect(parseKtvVersionLabel({ title: "3D Live 演出切片" })).toBe("3D Live ver.");
    expect(parseKtvVersionLabel({ title: "钢琴弹唱版" })).toBe("Acoustic / 伴奏改编");
    expect(parseKtvVersionLabel({ title: "ビビデバ" }, [{ type: "original" }])).toBe(
      "录音室 / 原创曲"
    );
    expect(parseKtvVersionLabel({ title: "ビビデバ" }, [{ type: "cover" }])).toBe("录音室 / Cover");
  });

  it("parseKtvVocalTags 准确解析 on/off vocal、伴奏、纯K与未注明", () => {
    expect(parseKtvVocalTags({ title: "【on/off vocal】测试" }).map((t) => t.label)).toEqual([
      "on vocal",
      "off vocal",
    ]);
    expect(parseKtvVocalTags({ title: "【纯k自用】伴奏版" }).map((t) => t.label)).toEqual([
      "伴奏",
      "纯K",
    ]);
    expect(parseKtvVocalTags({ title: "【off vocal】伴奏" }).map((t) => t.label)).toEqual([
      "off vocal",
    ]);
    expect(parseKtvVocalTags({ title: "普通标题" }).map((t) => t.label)).toEqual(["未注明"]);
  });

  it("collectKtvVersionGroup 合并 coverage 映射与同曲同演唱者视频并按播放量降序排列", () => {
    const v1: KtvVideo = {
      bvid: "BV_LOW",
      uid: "1",
      title: "【KTV字幕】flower rhapsody さくらみこ (on vocal)",
      views: 100,
      publishDate: "2026-01-01",
      singerIds: ["Sakura Miko"],
      groupIds: [],
    };
    const v2: KtvVideo = {
      bvid: "BV_HIGH",
      uid: "2",
      title: "【纯K】flower rhapsody - 樱巫女 (off vocal)",
      views: 5000,
      publishDate: "2025-12-01",
      singerIds: ["Sakura Miko"],
      groupIds: [],
    };
    const vOtherSinger: KtvVideo = {
      bvid: "BV_OTHER",
      uid: "3",
      title: "【KTV】flower rhapsody 星街彗星",
      views: 9999,
      publishDate: "2026-02-01",
      singerIds: ["Hoshimachi Suisei"],
      groupIds: [],
    };

    const song: Song = {
      id: "SONG_FR",
      title: "flower rhapsody",
      type: "original",
      isCollab: false,
      members: ["Sakura Miko"],
      views: 1000000,
    };

    const bundle = collectKtvVersionGroup("BV_LOW", {
      visibleVideos: [v1, v2, vOtherSinger],
      uploaders: [],
      coverage: {
        summary: {
          totalKtv: 3,
          matchedExactKtv: 1,
          matchedOtherKtv: 0,
          unmatchedKtv: 2,
          ignoredKtv: 0,
          tiers: { all: { total: 1, exact: 1, other: 0, missing: 0 } },
        },
        bySong: { SONG_FR: { exact: ["BV_LOW"], other: [] } },
      },
      songsById: new Map([[song.id, song]]),
      membersById: SAMPLE_MEMBERS,
    });

    expect(bundle).not.toBeNull();
    expect(bundle!.items.map((x) => x.bvid)).toEqual(["BV_HIGH", "BV_LOW"]);
    expect(bundle!.matchedSongs.map((s) => s.id)).toEqual(["SONG_FR"]);
    expect(bundle!.headingTitle).toBe("flower rhapsody");
  });
});
