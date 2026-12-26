"""主榜音乐类型、演唱者与误贴视频的判定。"""
from __future__ import annotations

import re
from collections import Counter
from typing import Any, NamedTuple

from . import members as names

OFFICIAL_GROUP_CHANNELS = {
    "hololive ホロライブ - VTuber Group",
    "hololive English",
    "hololive Indonesia",
    "hololive DEV_IS",
    "hololive DEV_IS ReGLOSS",
    "hololive DEV_IS FLOW GLOW",
    "hololive IDOL PROJECT",
    "Blue Journey",
    "Midnight Grand Orchestra",
    "THE FIRST TAKE",
    "hololive Records",
}

# 已人工确认的非 hololive 或非歌曲杂项视频 ID（防止外部频道检索或历史缓存再次拉入）
CONFIRMED_NON_HOLO_VIDEO_IDS: set[str] = {
    "EaA6NlH80wg",  # YOASOBI - Yasashii Suisei / THE FIRST TAKE（仅因歌名含 Suisei 子串误入）
    "7oE8YnXumMk",  # HIMEHINA『V』MV（非 hololive 曲目，仅客串误标为尾丸波尔卡独唱）
    "J7w9taY7sGw",  # 椎名唯華 / にじさんじ HoneyWorks medley（外社翻唱误归猫又小粥）
    # 以下 20 条均为官方频道动画小剧场、新语音宣传、活动 PV、NG 集、公告等非歌曲视频
    "ChEu7qkztNg",  # 【アニメ】先輩の〇〇を隠蔽したい！
    "TheM-kB2fXE",  # 【アニメ】脳筋体操はっじまっるよ〜！
    "NnDILRX1fss",  # 【NG集】うろ覚えで歌の収録にきた人
    "tkZqlRTj8ko",  # 【アニメ】「あの空の下で待ち合わせ」パイロットフィルム
    "YmATu5Q6_30",  # 【お披露目】ホロライブ4期生のアイドル衣装公開！まとめ
    "enwCaCWit8I",  # 『Shiny Smily Story』コール練習動画
    "-CYSz5lu3g0",  # Big Announcements from Motoaki Tanigo | COVER
    "UtvVBgO6ypE",  # チャンネル登録者200万人突破記念PV
    "VJ-8Oh4-anU",  # 《hololive SUPER EXPO 2024》PV
    "aUE0AzIndRA",  # 【特報】ヤマトファンタジア開演
    "jPMjww95Cxs",  # 【新ボイス発表】ようこそ！ホロライブ学園へ！
    "wQSQQN0L57Q",  # 【新ボイス発表】生活感のある風景
    "IVPOe3WoXyQ",  # Time To Cover Your Ears #holoEN3DRepeat
    "gTVQaxrYSdw",  # 【新ボイス発表】一緒にホラー体験
    "qiRI3bGHzuM",  # 【新ボイス】夏だ！水着だ！サマーキャンプだ！！
    "2rONX18ejxo",  # 【振付レクチャー】"Twinkle 4 You"一緒に踊ろう！
    "N18_x2ycLZc",  # 【新ボイス】今日は何して遊ぶ？
    "iEre5NmI014",  # 【#ホロアース】ねぽらぼライブ 開催決定！
    "SeguHb_dwhs",  # 【3Dアーカイブ開催中！】ねぽらぼライブ
    "aRh_8aUymCI",  # 【新ボイス】開拓の軌跡、未来へのリフレイン
    "V21gyEuwdzQ",  # 【 AR LIVE 】 ＃ニコしぃアコースティックライブ（整场直播回放/无时长无发布日）
}

# 只去掉公司署名和固定短语，保留同一标题里独立的翻唱标记，例如
# 「Fallen Angel Cover (Live from COVER Corp. Studio)」。裸写的「歌名 | COVER」仍可表示翻唱。
_NON_VOCAL_COVER = re.compile(
    r"\bcover\s+(?:your\s+ears|corp(?:oration)?)\b|"
    r"\bMotoaki\s+Tanigo\s*[|｜]\s*cover\b|株式会社\s*cover\b|\bcover\s*株式会社",
    re.I,
)


def is_verified_short_mv(video_id: str, title: str) -> bool:
    # 这支官方短版 MV 的日文标题以「ショートMV」结尾，普通短视频仍按原规则处理。
    return video_id == "vQOPE6kHeoU" and "Shiny Smily Story" in title and title.rstrip().endswith("ショートMV")


def classify_holo_yt_music(
    video_id: str, title: str, duration: int, is_official_group: bool = False
) -> str | None:
    """
    识别从 Hololive 成员/官方 YouTube 频道 Videos 标签页直接扫出的音乐视频（补齐 Wiki 漏收录的新旧曲目）。
    返回 "original" | "cover" | None。
    """
    if not title or (duration and (duration < 55 or duration > 660)):
        return None
    if is_verified_short_mv(video_id, title):
        return "original"
    tl = _NON_VOCAL_COVER.sub(" ", title.strip()).lower()

    # 严格排除非音乐视频（HoloGra、小剧场、公告、预告、混剪、歌枠切片、游戏等）
    exclude_kws = (
        "ホロぐら", "hologra", "holo graffiti", "アニメ】", "short anime",
        "teaser", "trailer", "preview", "ティザー", "予告", "クロスフェード", "crossfade", "xfd",
        "digest", "ダイジェスト", "お知らせ", "告知", "お披露目", "初配信", "debut",
        "asmr", "切り抜き", "clip", "making", "メイキング", "behind the scenes",
        "unboxing", "vlog", "歌枠", "karaoke", "watchalong", "reaction", "解説", "紹介",
        "グッズ", "merch", "countdown", "カウントダウン", "ラジオ", "radio", "talk", "雑談",
        "gameplay", "minecraft", "apex", "valorant", "holocure", "live archive",
        "dance practice", "踊ってみた", "choreography", "shorts", "cm】", "【cm", "webcm",
        "pv】", "【pv", "プロモーション", "promotion", "interview", "インタビュー",
        "message", "メッセージ", "thank you", "ありがとう", "birthday", "anniversary",
        "tribute", "episode", "ep.", "part ", "vol.", "まとめ", "総集編", "振り返り",
    )
    # 注意：很多歌会在生日/周年纪念发，只要明确含 MV/歌ってみた/Cover/Original Song 就不因 birthday/anniversary 被误杀
    strong_music_cover = any(
        k in tl
        for k in (
            "歌ってみた", "歌ってみ", "うたってみた", "歌って踊ってみた", "covered by",
            "(cover", "（cover", "cover)", "cover）", "/cover", "／cover",
            "【cover", "[cover", " cover", "cover】", "cover/", "cover ver", "翻唱",
            "合唱", "singing cover", "english cover", "japanese cover", "indonesian cover",
            "piano ver", "acoustic cover", "rock cover", "metal cover", "1chorus",
        )
    )
    strong_music_orig = any(
        k in tl
        for k in (
            "オリジナル曲", "オリジナルソング", "オリジナル楽曲", "オリジナルmv", "original song", "original mv",
            "original anime mv", "official music video", "official mv", "【mv】", "[mv]",
            "(mv)", "】mv", "）mv", "【original", "[original", "(original)", "（original）", "music video",
            "1st single", "2nd single", "3rd single", "theme song", "テーマソング",
            "イメージソング", "主題歌", "(official)", "（official）", "【official】", "[official]",
            "【オリジナル】", "【オリジナル曲】", " full mv", "【full mv】", "[full mv]",
            "3d mv", "anime mv", "animated mv", "ライブ映像", "band live ver", "アカペラ",
        )
    )
    if not (strong_music_cover or strong_music_orig):
        # 检查次级音乐特征（如 "歌 / 成员" + 音频/曲目词）
        if is_official_group:
            return None
        if any(k in tl for k in exclude_kws):
            return None
        if any(k in tl for k in (" mv", "mv】", "mv)", "single", "song", "ソング", "メドレー", "medley", "full ver")):
            return "original"
        return None

    # 即使命中强关键词，仍排除明确预告/交叉试听/小剧场（注意不误杀「歌って踊ってみた」）
    hard_exclude = (
        "teaser", "trailer", "preview", "ティザー", "予告", "クロスフェード", "crossfade",
        "xfd", "digest", "ダイジェスト", "ホロぐら", "hologra", "short ver", "making",
        "メイキング", "behind the scenes", "dance practice", "歌枠", "karaoke",
        "reaction", "切り抜き", "clip",
    )
    if any(k in tl for k in hard_exclude):
        return None
    if "踊ってみた" in tl and "歌って踊ってみた" not in tl:
        return None

    if strong_music_cover:
        return "cover"
    return "original"


_RELEASE_EXCLUSIONS = re.compile(
    r"instrumental|off\s*vocal|オフボーカル|inst\.|カラオケ|karaoke|remix|short\s*ver|tv\s*size|sped\s*up|slowed|8bit|piano\s*ver|acoustic\s*ver|live\s*ver|commentary|トーク|ドラマ|voice\s*drama|bgm|ost\b",
    flags=re.I,
)


def is_release_track(title: str, duration: int) -> bool:
    return bool(title and not _RELEASE_EXCLUSIONS.search(title) and (not duration or 75 <= duration <= 600))


def label_credits(video_id: str, title: str, members: dict[str, dict[str, Any]]) -> list[str] | None:
    """外部频道需命中成员全名或企划名。仅企划命中时返回空署名，未命中返回 None。"""
    if video_id in CONFIRMED_NON_HOLO_VIDEO_IDS or not title:
        return None
    mentioned = names.extract_strict_holo_members(title, members)
    lower = title.lower()
    if mentioned or any(k in lower for k in ("hololive", "ホロライブ", "holo*27", "blue journey", "midnight grand orchestra")):
        return mentioned
    return None


_LISTING_EXCLUSIONS = (
    "teaser", "trailer", "preview", "ティザー", "予告", "クロスフェード", "crossfade",
    "xfd", "digest", "ダイジェスト", "making", "メイキング", "歌枠", "karaoke",
    "お知らせ", "告知", "short ver", "cm】", "【cm", "宝くじ", "コラボ配信",
    "ホロぐら", "hologra", "切り抜き", "clip", "asmr", "雑談", "talk",
    "メン限", "メンバー限定", "members only", "member only", "instrumental",
    "off vocal", "オフボーカル", "コール練習", "call practice", "舞台裏",
    "#holoenomen", "#holoenprelude", "#holocouncil", "デビューpv", "debut pv",
    "enreco", "enigmatic recollection", "original soundtrack", "【ost】",
    "bars & beatdowns", "30分耐久", "耐久", "celebration video",
)


def _allows_listing(title: str, duration: int) -> bool:
    if duration and not 50 <= duration <= 660:
        return False
    lower = title.lower()
    return not any(k in lower for k in _LISTING_EXCLUSIONS)


_OTHER_FORMAT = re.compile(
    r"^【(?:アニメ|NG集|特報|新ボイス(?:発表)?|振付レクチャー|(?:3D)?アーカイブ開催中[!！]?)】", re.I,
)


class ChannelSource(NamedTuple):
    """歌单和音乐徽章可放宽标题要求。普通上传仍需音乐特征，团体频道要求更严格。"""
    playlist_hints: set[str]
    music_badge: bool
    official_group: bool

    @property
    def trusted(self) -> bool:
        return bool(self.playlist_hints or self.music_badge)

    def accepts_listing(self, video_id: str, title: str, duration: int) -> bool:
        # 预筛一律检查列表标题。可信来源即使暂缺标题，也可继续请求视频详情。
        if not _allows_listing(title or "", duration):
            return False
        return self.trusted or classify_holo_yt_music(video_id, title, duration, self.official_group) is not None

    def song_type(self, video_id: str, title: str, duration: int) -> str | None:
        if video_id in CONFIRMED_NON_HOLO_VIDEO_IDS:
            return None
        if not self.trusted:
            return classify_holo_yt_music(video_id, title, duration, self.official_group)
        if not _allows_listing(title, duration):
            return None

        # 详情标题优先于歌单标签。标签冲突或不明确时，用普通频道规则兜底。
        music_title, ambiguous = _NON_VOCAL_COVER.subn(" ", title)
        lower = music_title.lower()
        if any(k in lower for k in ("歌ってみた", "うたってみた", "cover", "カバー", "合唱")):
            return "cover"
        if any(k in lower for k in ("オリジナル", "original", "official music video", "official mv", "(official)", "（official）")):
            return "original"
        # 公司公告和普通短语也可能带音乐徽章，不能把失去唯一音乐特征的标题兜底成原创。
        if ambiguous:
            return classify_holo_yt_music(video_id, music_title, duration, self.official_group)
        # 企划频道的动画、语音商品和活动预告也会进入音乐歌单。保留带独立音乐标记的作品。
        if self.official_group and _OTHER_FORMAT.match(title.strip()):
            if not classify_holo_yt_music(video_id, title, duration, is_official_group=True):
                return None
        types = self.playlist_hints & {"cover", "original"}
        if len(types) == 1:
            return next(iter(types))
        return classify_holo_yt_music(video_id, title, duration) or "original"


def is_true_multi_vocal_collab(
    song: dict[str, Any],
    yt_title: str,
    channel: str,
    members: dict[str, dict[str, Any]],
) -> bool:
    """
    严格按「多人演唱才是合作作品；单 Vocal（无论制作人是谁、是否被官方歌单收录）均算个人作品」规则判定：
    1. 关联到 >= 2 位 Hololive 成员 -> True（多人合作）
    2. 无单一 Hololive 成员归属（如官方大合唱、全体企划） -> True
    3. 标题明确标注多人团体/多人合唱（如 全員、X人で、合唱、UMISEA、Startend、ReGLOSS、FLOW GLOW 等） -> True
    4. 仅 1 位 Hololive 成员且非上述多人团体/多人合唱 -> False（严格归为个人作品！）
    """
    m_list = [m for m in song.get("members", []) if m in members]
    if len(m_list) >= 2:
        return True
    if len(m_list) == 0:
        return True

    # 仅剩 len(m_list) == 1 的情况：默认是单人作品！
    # 只有在明确属于“多人团体/全员大合唱/多歌手双人合唱”时，才保留为合作作品
    t = f"{song.get('title', '')} {yt_title}".strip()
    # 先剥离所有 #hashtag（如 #holoMyth、#holoX）及括号内制作人/企划/分部尾缀（如 (Prod. TeddyLoid x MATZ)、（hololive × HoneyWorks）、【ホロライブ x DECO*27】）
    t_no_tags = re.sub(r"#[^\s#【】\[\]\(\)（）]+", "", t)
    t_no_tags = re.sub(
        r"[\[【\(（]\s*(?:hololive|ホロライブ|regloss|flow\s*glow|holox|gamers|hololive\s*en|hololive\s*id|holo\*?27|prod\.?|produced\s*by)[^\]】\)）]*[\]】\)）]",
        "",
        t_no_tags,
        flags=re.I,
    )
    t_no_tags = re.sub(r"\bR\s*x\s*R\s*x\s*R\b|Gimme\s*[×x]\s*Gimme|W/X/Y|SPY\s*[×x]\s*FAMILY|HUNTER\s*[×x]\s*HUNTER", "", t_no_tags, flags=re.I)
    tl = t_no_tags.lower()

    # 1. 明确的多人团体 / 全员大合唱标识（只对去除 hashtag 与分部尾缀后的正文生效）
    # 注意：不硬判「おちゃめ機能」「ホロライブ言えるかな」——单人翻唱/原唱归个人，多人版自然会命中 >=2 成员或「全員」「合唱」
    multi_group_pat = re.compile(
        r"全員|(?<!\d)[2-9]\d*人で|合唱|hoshimatic\s*project|umisea|micomet|startend|soraz|"
        r"blue\s*journey|negi☆u|shiranui\s*kensetsu|しらけん|いろはにほへっと|あやふぶみ|"
        r"hololive\s*idol\s*project|hololive\s*summer|can\s*you\s*do\s*the\s*hololive|"
        r"shiny\s*smily\s*story|our\s*bright\s*parade|dreaming\s*days|prism\s*melody|"
        r"ほろふぁいぶ|weatherplanet|beyond\s*the\s*stage\s*ver",
        flags=re.I,
    )
    if multi_group_pat.search(t_no_tags):
        return True

    # 2. 与外社歌手的明确双人/多人合唱（如「星街すいせい×葛葉」「戌亥とこ × 星街すいせい」「96猫＆百鬼あやめ」）
    #    严格排除纯制作人/编曲人/Remix/品牌联名及歌名自带 ×（如 Gimme×Gimme），单 Vocal 一律归个人！
    producer_kws = (
        "taku inoue", "maisondes", "deco*27", "syudou", "sasakure", "giga", "teddyloid",
        "midnight grand orchestra", "natori", "なとり", "ayase", "kanaria", "pinocchiop",
        "ピノキオピー", "ツミキ", "なきそ", "すりぃ", "じん", "jin", "kemu", "horie", "堀江晶太",
        "hachioji", "八王子p", "ナユタン星人", "キノシタ", "iosys", "まふまふ", "honeyworks",
        "夏代孝明", "camellia", "かめりあ", "ナナヲアカリ", "zutomayo", "ずっと真夜中でいいのに",
        "boogey voxx", "エンターグラム", "るるどらいおん",
        "casey edwards", "redshift", "kira", "fake type", "takuya yamanaka", "assc",
        "collaboration", "remix", "prod.", "arranged by", "feat. 初音ミク", "feat. miku",
    )
    ch_low = (channel or "").lower()
    if any(p in tl or p in ch_low for p in producer_kws):
        return False
    if song.get("type") == "cover":
        no_song_x = re.sub(r"gimme\s*[×x]\s*gimme|w/x/y|spy\s*[×x]\s*family", "", tl, flags=re.I)
        # 仅当标题中明确有「人名 × 人名」或「人名 ＆ 人名」（如 星街すいせい×葛葉、96猫＆百鬼あやめ）才视为跨社双人合唱
        if re.search(r"[^\s/]\s*[×＆]\s*[^\s/]", no_song_x):
            return True

    return False


def refine_collab_by_yt_meta(
    song: dict[str, Any], yt: dict[str, Any], members: dict[str, dict[str, Any]]
) -> None:
    title = yt.get("ytTitle", "") or ""
    if title:
        for mid in names.extract_strict_holo_members(title, members):
            if mid not in song["members"]:
                song["members"].append(mid)

    song["isCollab"] = is_true_multi_vocal_collab(song, title, yt.get("channel") or "", members)
    song["collabNote"] = ("合作原创" if song["type"] == "original" else "合作翻唱") if song["isCollab"] else ""


# 所有来源都走最终筛选。先排除伴奏、应援练习等，即使标题里有 MV 也不放行。
_RANK_EXCLUSIONS = re.compile(
    r"コール練習|call\s*practice|デビュー\s*pv|debut\s*pv|#holoenomen|#holoenprelude|#holocouncil|"
    r"bars\s*&\s*beatdowns|original\s*soundtrack|【ost】|\[ost\]|舞台裏|30分耐久|耐久動画|"
    r"enigmatic\s*recollection|#enreco|celebration\s*video|fes\.[^\n]*pv\b|クロスフェード|crossfade|\bxfd\b|"
    r"instrumental|off\s*vocal|オフボーカル|album\s*-\s*「[^」]+」[^\n]*release\s*\(",
    flags=re.I,
)
# 其他可疑标题允许歌曲标记或已核实的短版 MV 例外。
_RANK_MUSIC_MARKERS = re.compile(
    r"\bmv\b|【mv|\[mv|\(mv|music video|lyric video|performance video|歌ってみた|うたってみた|歌ってみ|"
    r"cover|カバー|オリジナル曲|オリジナルソング|オリジナル楽曲|original song|original mv|original anime|"
    r"1st single|2nd single|3rd single|theme song|テーマソング|主題歌|\(official\)|（official）|"
    r"【official】|\[official\]|\(original\)|（original）|【オリジナル|\[original|full mv|full ver|"
    r"合唱|アカペラ|1chorus|band live|ライブ映像|歌って(?:mmdで)?踊ってみた|cooking song|ソング|song♪|acoustic version|"
    r"the\s*first\s*take",
    flags=re.I,
)
_RANK_OTHER_CONTENT = re.compile(
    r"costume|衣装|お披露目|新衣装|初配信|debut\s*pv|unit\s*debut|告知|お知らせ|予告|ティザー|teaser|trailer|"
    r"クロスフェード|crossfade|\bxfd\b|digest|ダイジェスト|切り抜き|\bclip\b|\bclips\b|asmr|雑談|\btalk\b|"
    r"ラジオ|radio|実況|playthrough|gameplay|minecraft|apex|valorant|holocure|mario|pokemon|ポケモン|"
    r"まとめ|総集編|振り返り|企画|チャレンジ|検証|対決|unboxing|開封|グッズ|merch|"
    r"making|メイキング|behind the scenes|interview|インタビュー|ご報告|報告|謝罪|i'm so sorry|"
    r"質問|q&a|マシュマロ|スパチャ|誕生日配信|生誕祭|ホロぐら|hologra|漫画動画|vlog|旅行|凸待ち|"
    r"歌枠|karaoke|watchalong|reaction|解説|紹介|cm】|【cm|webcm|踊ってみた|dance practice|fubukidance|"
    r"dance ver|ショート|#shorts|キター|やってみた(?!.*歌)|飲んでみた|食べてみた|描いてみた(?!.*歌)|"
    r"はあちゃまは変|乳首の話|ノンクレジット|推しカメラ|montage",
    flags=re.I,
)


def exclude_from_ranking(video_id: str, title: str) -> bool:
    if video_id in CONFIRMED_NON_HOLO_VIDEO_IDS:
        return True
    if _RANK_EXCLUSIONS.search(title):
        return True
    return bool(
        _RANK_OTHER_CONTENT.search(title)
        and not _RANK_MUSIC_MARKERS.search(_NON_VOCAL_COVER.sub(" ", title))
        and not is_verified_short_mv(video_id, title)
    )


def recurring_channels(video_ids: list[str], cache: dict[str, dict[str, Any]]) -> set[str]:
    """同批出现两次的频道在核对翻唱链接时视为已知频道。此处沿用有元数据即计数的口径。"""
    counts = Counter(
        yt["channel"].strip() for vid in video_ids
        if (yt := cache.get(vid)) and yt.get("ok") and yt.get("channel")
    )
    return {channel for channel, count in counts.items() if count >= 2}


def is_likely_mislinked_original_mv(
    song: dict[str, Any],
    yt: dict[str, Any],
    known_holo_channels: set[str],
    members: dict[str, dict[str, Any]],
) -> bool:
    """
    过滤极少数 Wiki 编辑在 Cover box 的 Main Link 中误贴了“原曲作者官方 MV”的脏条目。
    仅检查翻唱曲（type == 'cover'）：若频道不属于 Hololive 体系且标题不含翻唱/Hololive/成员特征，则判定为误贴原曲。
    """
    if song["videoId"] in CONFIRMED_NON_HOLO_VIDEO_IDS:
        return True
    if song["type"] != "cover":
        return False
    ch = (yt.get("channel") or "").strip()
    # YouTube 临时未返回频道名时不做误贴原曲误杀（避免把正常合作/Remix 曲误删）
    if not ch:
        return False
    ch_low = ch.lower()
    yt_title = (yt.get("ytTitle") or "").strip()
    t_low = _NON_VOCAL_COVER.sub(" ", yt_title).lower()

    if ch in known_holo_channels or ch in OFFICIAL_GROUP_CHANNELS:
        return False
    if any(kw in ch_low for kw in ("hololive", "ホロライブ", "dev_is", "regloss", "flow glow")):
        return False
    # 频道名包含已知成员严格全名/日文全名时放行
    if names.extract_strict_holo_members(ch, members):
        return False
    # 标题带明显翻唱 / 合唱 / hololive 官方标识且同时出现严格成员全名或 hololive 字样才放行
    has_cover_kw = any(kw in t_low for kw in ("cover", "歌ってみた", "歌ってみ", "合唱", "covered", "翻唱", "コラボ"))
    has_holo_kw = any(kw in t_low for kw in ("hololive", "ホロライブ")) or bool(names.extract_strict_holo_members(yt_title, members))
    if has_holo_kw and (has_cover_kw or "hololive" in t_low or "ホロライブ" in t_low):
        return False
    return True
