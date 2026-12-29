#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""KTV 视频的 Hololive 演唱者 / 组合标注。

抓取脚本和界面共用这份名单：只根据标题中明确出现的成员、组合或企划名标注，
不把翻唱歌曲的原唱误当成 Hololive 演唱者。
"""

from pathlib import Path
import json
import re
import unicodedata


_ROOT = Path(__file__).resolve().parent
_ROSTER = json.loads((_ROOT / "data" / "songs.json").read_text(encoding="utf-8"))["members"]
ROSTER_IDS = [m["id"] for m in _ROSTER]

# 成员艺名：中文 / 日文 / 英文，以及标题里实际出现过的简称。
ALIASES = {
    "Nekomata Okayu": ["猫又おかゆ", "猫又小粥", "Nekomata Okayu"],
    "Shirakami Fubuki": ["白上フブキ", "白上吹雪", "Shirakami Fubuki"],
    "Ookami Mio": ["大神ミオ", "大神澪", "Ookami Mio"],
    "Inugami Korone": ["戌神ころね", "戌神沁音", "Inugami Korone"],
    "Hoshimachi Suisei": ["星街すいせい", "星街彗星", "Hoshimachi Suisei"],
    "Tokino Sora": ["ときのそら", "时乃空", "Tokino Sora"],
    "Sakura Miko": ["さくらみこ", "樱巫女", "Sakura Miko"],
    "AZKi": ["AZKi"],
    "Roboco": ["ロボ子さん", "萝卜子", "Roboco", "Robocosan"],
    "Natsuiro Matsuri": ["夏色まつり", "夏色祭", "Natsuiro Matsuri"],
    "Akai Haato": ["赤井はあと", "赤井心", "Akai Haato"],
    "Aki Rosenthal": ["アキ・ローゼンタール", "亚绮·罗森塔尔", "Aki Rosenthal"],
    "Yozora Mel": ["夜空メル", "Yozora Mel"],
    "Minato Aqua": ["湊あくあ", "凑あくあ", "湊阿库娅", "Minato Aqua"],
    "Murasaki Shion": ["紫咲シオン", "紫咲诗音", "Murasaki Shion"],
    "Nakiri Ayame": ["百鬼あやめ", "百鬼绫目", "Nakiri Ayame"],
    "Oozora Subaru": ["大空スバル", "大空昴", "Oozora Subaru"],
    "Yuzuki Choco": ["癒月ちょこ", "愈月巧可", "Yuzuki Choco"],
    "Houshou Marine": ["宝鐘マリン", "宝鍾マリン", "宝钟玛琳", "Houshou Marine"],
    "Usada Pekora": ["兎田ぺこら", "兔田佩克拉", "Usada Pekora"],
    "Shiranui Flare": ["不知火フレア", "不知火芙蕾雅", "Shiranui Flare"],
    "Shirogane Noel": ["白銀ノエル", "白银诺艾尔", "Shirogane Noel"],
    "Uruha Rushia": ["潤羽るしあ", "润羽露西娅", "Uruha Rushia"],
    "Amane Kanata": ["天音かなた", "天音彼方", "Amane Kanata", "Kanata"],
    "Tokoyami Towa": ["常闇トワ", "常暗永远", "Tokoyami Towa"],
    "Tsunomaki Watame": ["角巻わため", "角卷绵芽", "Tsunomaki Watame"],
    "Kiryu Coco": ["桐生ココ", "Kiryu Coco"],
    "Himemori Luna": ["姫森ルーナ", "姬森璐娜", "Himemori Luna"],
    "Omaru Polka": ["尾丸ポルカ", "尾丸波尔卡", "Omaru Polka"],
    "Momosuzu Nene": ["桃鈴ねね", "桃铃音音", "Momosuzu Nene"],
    "Shishiro Botan": ["獅白ぼたん", "狮白牡丹", "Shishiro Botan"],
    "Yukihana Lamy": ["雪花ラミィ", "雪花菈米", "Yukihana Lamy"],
    "Takane Lui": ["鷹嶺ルイ", "鹰岭琉依", "Takane Lui"],
    "Sakamata Chloe": ["沙花叉クロヱ", "沙花叉克洛伊", "Sakamata Chloe"],
    "Hakui Koyori": ["博衣こより", "博衣小夜璃", "Hakui Koyori"],
    "La+ Darknesss": ["ラプラス・ダークネス", "ラプラス", "拉普拉斯", "La+ Darknesss"],
    "Kazama Iroha": ["風真いろは", "风真伊吕波", "Kazama Iroha"],
    "Achichi Mela": ["熱千めら", "热千めら", "Achichi Mela"],
    "Sorashina Sopia": ["宙科そぴあ", "Sorashina Sopia"],
    "Suzuna Tsuzuri": ["鈴鳴つづり", "铃鸣つづり", "Suzuna Tsuzuri"],
    "Hyakuto Kyoko": ["百灯キョーコ", "Hyakuto Kyoko"],
    "Kikirara Vivi": ["綺々羅々ヴィヴィ", "绮绮罗罗薇薇", "Kikirara Vivi"],
    "Koganei Niko": ["虎金妃笑虎", "Koganei Niko"],
    "Rindo Chihaya": ["輪堂千速", "轮堂千速", "Rindo Chihaya"],
    "Isaki Riona": ["響咲リオナ", "响咲莉欧娜", "Isaki Riona"],
    "Mizumiya Su": ["水宮枢", "水宫枢", "Mizumiya Su"],
    "Otonose Kanade": ["音乃瀬奏", "音乃濑奏", "Otonose Kanade"],
    "Todoroki Hajime": ["轟はじめ", "轰一", "Todoroki Hajime"],
    "Juufuutei Raden": ["儒烏風亭らでん", "儒乌风亭螺钿", "Juufuutei Raden"],
    "Ichijou Ririka": ["一条莉々華", "一条莉莉华", "Ichijou Ririka"],
    "Hiodoshi Ao": ["火威青", "Hiodoshi Ao"],
    "Moona Hoshinova": ["ムーナ・ホシノヴァ", "Moona Hoshinova", "Moona"],
    "Ayunda Risu": ["Ayunda Risu", "アユンダ・リス", "Risu"],
    "Airani Iofifteen": ["アイラニ・イオフィフティーン", "Airani Iofifteen"],
    "Pavolia Reine": ["Pavolia Reine", "パヴォリア・レイネ"],
    "Anya Melfissa": ["Anya Melfissa", "アーニャ・メルフィッサ", "阿妮娅·梅尔菲莎"],
    "Kureiji Ollie": ["Kureiji Ollie", "クレイジー・オリー"],
    "Kobo Kanaeru": ["Kobo Kanaeru", "コボ・カナエル", "こぼ・かなえる", "こぼかなえる"],
    "Vestia Zeta": ["Vestia Zeta", "ベスティア・ゼータ"],
    "Kaela Kovalskia": ["Kaela Kovalskia"],
    "Nerissa Ravencroft": ["Nerissa Ravencroft"],
    "FUWAMOCO": ["FUWAMOCO"],
    "Koseki Bijou": ["Koseki Bijou"],
    "Shiori Novella": ["Shiori Novella"],
    "Gigi Murin": ["Gigi Murin"],
    "Elizabeth Rose Bloodflame": ["Elizabeth Rose Bloodflame", "Elizabeth"],
    "Cecilia Immergreen": ["Cecilia Immergreen"],
    "Raora Panthera": ["Raora Panthera"],
    "Mori Calliope": ["Mori Calliope", "森カリオペ", "森美声", "Calliope"],
    "Gawr Gura": ["Gawr Gura", "がうる・ぐら", "噶呜·古拉"],
    "Takanashi Kiara": ["Takanashi Kiara", "小鳥遊キアラ"],
    "Ninomae Ina'nis": ["Ninomae Ina'nis", "一伊那尔栖"],
    "Watson Amelia": ["Watson Amelia"],
    "Hakos Baelz": ["Hakos Baelz", "ハコス・ベールズ", "Baelz"],
    "IRyS": ["IRyS"],
    "Nanashi Mumei": ["Nanashi Mumei", "ナナシ・ムメイ"],
    "Ouro Kronii": ["Ouro Kronii"],
    "Ceres Fauna": ["Ceres Fauna"],
    "Tsukumo Sana": ["Tsukumo Sana", "九十九佐命"],
}

# 组合 / 企划：标题只署名组合时，把作品归到每一位参演成员（也保留组合筛选）。
GROUPS = [
    ("miComet", ["micomet"], ["Sakura Miko", "Hoshimachi Suisei"]),
    ("SorAZ", ["soraz"], ["Tokino Sora", "AZKi"]),
    ("ホロライブ1期生", ["ホロライブ1期生", "hololive1期生"], ["Yozora Mel", "Shirakami Fubuki", "Natsuiro Matsuri", "Aki Rosenthal", "Akai Haato"]),
    ("魔法少女ホロウィッチ！", ["魔法少女ホロウィッチ"], []),
    ("かなけん", ["かなけん", "彼方建", "彼方建设"], ["Amane Kanata", "Sakamata Chloe", "AZKi"]),
    ("あくあマリン", ["あくあマリン"], ["Minato Aqua", "Houshou Marine"]),
    ("FLOW GLOW", ["flowglow"], ["Kikirara Vivi", "Koganei Niko", "Rindo Chihaya", "Isaki Riona", "Mizumiya Su"]),
    ("ReGLOSS", ["regloss"], ["Otonose Kanade", "Todoroki Hajime", "Juufuutei Raden", "Ichijou Ririka", "Hiodoshi Ao"]),
    ("秘密結社holoX", ["秘密結社holox", "holox"], ["Takane Lui", "Sakamata Chloe", "Hakui Koyori", "La+ Darknesss", "Kazama Iroha"]),
    ("ASOBI★MAWARI-TAI!", ["asobi★mawari-tai!", "asobimawaritai", "asobitai", "アソビ★まわり隊", "アソビまわり隊", "玩乐巡游队"], ["Achichi Mela", "Sorashina Sopia", "Suzuna Tsuzuri", "Hyakuto Kyoko"]),
    ("ねぽらぼ", ["ねぽらぼ"], ["Momosuzu Nene", "Shishiro Botan", "Omaru Polka", "Yukihana Lamy"]),
    ("ホロライブゲーマーズ", ["ホロライブゲーマーズ"], ["Shirakami Fubuki", "Ookami Mio", "Nekomata Okayu", "Inugami Korone"]),
    ("hololive Promise", ["hololivepromise"], ["Hakos Baelz", "IRyS", "Nanashi Mumei", "Ouro Kronii", "Ceres Fauna"]),
    ("hololive English -Advent-", ["hololiveenglish-advent-", "holoen-advent-", "hololiveenglishadvent"], ["Nerissa Ravencroft", "FUWAMOCO", "Koseki Bijou", "Shiori Novella"]),
    ("Startend", ["startend"], ["Tokoyami Towa", "Minato Aqua", "Hoshimachi Suisei"]),
    # 官方商店确认「GET THE CROWN」由以下九人演唱（不含 Sakamata Chloe）。
    ("Hoshimatic Project", ["hoshimaticproject"], ["Hoshimachi Suisei", "Tokino Sora", "Natsuiro Matsuri", "Aki Rosenthal", "Momosuzu Nene", "Hakui Koyori", "Oozora Subaru", "Tokoyami Towa", "Kazama Iroha"]),
    ("不知火建設", ["不知火建設"], ["Shiranui Flare", "Omaru Polka", "Sakura Miko", "Hoshimachi Suisei", "Shirogane Noel"]),
    ("HoLOGSS", ["hologss"], ["Inugami Korone", "Ookami Mio", "Nekomata Okayu", "Houshou Marine", "Hoshimachi Suisei"]),
    # Blue Journey 23 名 JP 成员；1st Live「水たまり」Encore 为全员合唱。
    ("Blue Journey", ["bluejourney"], ["Sakura Miko", "Aki Rosenthal", "Shirakami Fubuki", "Minato Aqua", "Yuzuki Choco", "Oozora Subaru", "Ookami Mio", "Nekomata Okayu", "Inugami Korone", "Usada Pekora", "Shiranui Flare", "Shirogane Noel", "Houshou Marine", "Amane Kanata", "Tsunomaki Watame", "Tokoyami Towa", "Himemori Luna", "Yukihana Lamy", "Shishiro Botan", "Omaru Polka", "Takane Lui", "Hakui Koyori", "Sakamata Chloe"]),
    # 仅署名企划、没有逐个成员署名的作品：保留组合标签，不强行归属个人。
    ("hololive IDOL PROJECT", ["hololiveidolproject"], []),
    # 晓组织（毕业成员独立活动账号）：仅打组合标签，不混入 Hololive 77 人名单与主榜覆盖率。
    (
        "晓组织",
        [
            "結城さくな", "结城昨奈", "yukisakuna", "yuukisakuna",
            "雨海ルカ", "雨海露卡", "amagairuka", "rukaamagai",
            "海月雲ろあ", "海月云露娅", "kurageuroa", "roakurageu",
            "花宮莉歌", "花宫莉歌", "hanamiyarica", "ricahanamiya",
            "みけねこ", "mikeneko", "mikenekoko",
            "ksononair", "kson総長", "kson总长",
            "samekosaba",
            "niminightmare",
            "dooby3d",
            "delutaya",
        ],
        [],
    ),
]

# 需按独立英文词边界匹配的晓组织简称，避免误伤无关词（如 jackson）。
_AKATSUKI_WORD_RE = re.compile(r"(?<![a-z0-9])(?:kson|dooby)(?![a-z0-9])", flags=re.I)

# 标题没有写演出者的两首：BV1Bjnr6NEEi 的封面/简介指向 Sakamata Chloe；
# BV1fzvUBXEpo 的 YouTube 原标题为「III ... / LYRA (Kanata × Niko × Calliope × Risu × Elizabeth)」。
MANUAL = {
    "BV1Bjnr6NEEi": ["Sakamata Chloe"],
    "BV1fzvUBXEpo": ["Amane Kanata", "Koganei Niko", "Mori Calliope", "Ayunda Risu", "Elizabeth Rose Bloodflame"],
}
MANUAL_GROUPS = {"BV1fzvUBXEpo": ["LYRA"]}


def _norm(value: str) -> str:
    value = unicodedata.normalize("NFKC", value or "").lower()
    value = value.replace("’", "'").replace("‘", "'").replace("`", "'")
    return re.sub(r"\s+", "", value)


_SHORT_ASCII_ALIAS_MAX_LEN = 6
_ASCII_WORD_ALIAS_RE = re.compile(r"^[a-z0-9]+$")


def _compile_alias(raw: str) -> tuple[str, re.Pattern[str] | None]:
    norm = _norm(raw)
    if norm and len(norm) <= _SHORT_ASCII_ALIAS_MAX_LEN and _ASCII_WORD_ALIAS_RE.fullmatch(norm):
        return norm, re.compile(rf"(?<![a-z0-9]){re.escape(norm)}(?![a-z0-9])", flags=re.I)
    return norm, None


_ALIASES = sorted(
    [(member_id, [_compile_alias(a) for a in names]) for member_id, names in ALIASES.items()],
    key=lambda item: -max(len(norm) for norm, _ in item[1]),
)
_GROUPS = [(name, [_norm(k) for k in keys], members) for name, keys, members in GROUPS]
_TITLE_DECORATION = re.compile(r"^\s*(?:【[^】]*】|\[[^\]]*\])+\s*")
_TITLE_NOISE = re.compile(r"[\s_\-–—·•・!！?？,，。.。:：;；'\"“”‘’()（）\[\]【】/\\|~～♡♥]+")


def _match_text(text: str) -> tuple[list[str], list[str]]:
    normalized = _norm(text)
    if not normalized:
        return [], []
    raw_nfkc = unicodedata.normalize("NFKC", text or "")
    singers: list[str] = []
    groups: list[str] = []
    for name, keys, members in _GROUPS:
        hit = any(key and key in normalized for key in keys)
        if not hit and name == "晓组织" and _AKATSUKI_WORD_RE.search(raw_nfkc):
            hit = True
        if hit:
            groups.append(name)
            for member_id in members:
                if member_id not in singers:
                    singers.append(member_id)
    for member_id, aliases in _ALIASES:
        if any(
            (pat.search(raw_nfkc) if pat is not None else (alias and alias in normalized))
            for alias, pat in aliases
        ):
            if member_id not in singers:
                singers.append(member_id)
    return singers, groups


def classify(title: str, bvid: str = "", context_text: str = "") -> tuple[list[str], list[str]]:
    """返回 (singerIds, groupIds)，均按固定顺序去重。标题未命中时可选用合集名等 context_text 兜底。"""
    singers, groups = _match_text(title)
    if not singers and not groups and context_text:
        singers, groups = _match_text(context_text)
    if bvid in MANUAL:
        singers = list(MANUAL[bvid])
        groups = list(MANUAL_GROUPS.get(bvid, []))
    order = {member_id: index for index, member_id in enumerate(ROSTER_IDS)}
    singers = sorted(set(singers), key=lambda member_id: order.get(member_id, len(order)))
    return singers, groups


def song_dedupe_key(title: str, singer_ids: list[str]) -> tuple[tuple[str, ...], str]:
    """同一组演唱者的同一首歌返回相同 key。

    去掉标题开头的筛选标签（【纯k自用】/【カラオケ/中字】/【ニコカラ】等），
    再统一大小写、全半角、空白与标点；不拿掉标题正文（歌词版本/副标题会保留）。
    """
    title = unicodedata.normalize("NFKC", title or "")
    title = _TITLE_DECORATION.sub("", title).strip().lower()
    title = _TITLE_NOISE.sub("", title)
    return tuple(sorted(set(singer_ids))), title


if __name__ == "__main__":
    # 自检：模块内的名单必须都能在资料库成员表中找到。
    for member_id in ALIASES:
        assert member_id in ROSTER_IDS, f"未知成员：{member_id}"
    for _, _, members in GROUPS:
        for member_id in members:
            assert member_id in ROSTER_IDS, f"未知成员：{member_id}"
    for members in MANUAL.values():
        for member_id in members:
            assert member_id in ROSTER_IDS, f"未知成员：{member_id}"
    print(f"KTV 演唱者标注模块就绪：{len(ALIASES)} 位成员，{len(GROUPS)} 个组合 / 企划")
