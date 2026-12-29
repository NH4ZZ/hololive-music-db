"""成员的多语名称、Wiki 署名与外部频道的严格匹配。"""
from __future__ import annotations

import re
from typing import Any

# 常用中文名映射（用于中文检索与双语展示；未命中则自动显示英文/日文原名）
ZH_NAME_MAP: dict[str, str] = {
    "Tokino Sora": "时乃空",
    "Roboco": "萝卜子",
    "Robocosan": "萝卜子",
    "Sakura Miko": "樱巫女",
    "Hoshimachi Suisei": "星街彗星",
    "AZKi": "AZKi",
    "Yozora Mel": "夜空梅露",
    "Shirakami Fubuki": "白上吹雪",
    "Natsuiro Matsuri": "夏色祭",
    "Aki Rosenthal": "亚绮·罗森塔尔",
    "Akai Haato": "赤井心",
    "Hitomi Chris": "人见克里斯",
    "Minato Aqua": "凑阿库娅",
    "Murasaki Shion": "紫咲诗音",
    "Nakiri Ayame": "百鬼绫目",
    "Yuzuki Choco": "愈月巧可",
    "Oozora Subaru": "大空昴",
    "Ookami Mio": "大神澪",
    "Nekomata Okayu": "猫又小粥",
    "Inugami Korone": "戌神沁音",
    "Usada Pekora": "兔田佩克拉",
    "Uruha Rushia": "润羽露西娅",
    "Shiranui Flare": "不知火芙蕾雅",
    "Shirogane Noel": "白银诺艾尔",
    "Houshou Marine": "宝钟玛琳",
    "Amane Kanata": "天音彼方",
    "Kiryu Coco": "桐生可可",
    "Tsunomaki Watame": "角卷绵芽",
    "Tokoyami Towa": "常暗永远",
    "Himemori Luna": "姬森璐娜",
    "Yukihana Lamy": "雪花菈米",
    "Momosuzu Nene": "桃铃音音",
    "Shishiro Botan": "狮白牡丹",
    "Mano Aloe": "魔乃阿萝耶",
    "Omaru Polka": "尾丸波尔卡",
    "La+ Darknesss": "拉普拉斯·达克尼斯",
    "Takane Lui": "鹰岭琉依",
    "Hakui Koyori": "博衣小夜璃",
    "Sakamata Chloe": "沙花叉克洛伊",
    "Kazama Iroha": "风真伊吕波",
    "Achichi Mela": "熱千めら",
    "Sorashina Sopia": "宙科そぴあ",
    "Suzuna Tsuzuri": "鈴鳴つづり",
    "Hyakuto Kyoko": "百灯キョーコ",
    "Hiodoshi Ao": "火威青",
    "Otonose Kanade": "音乃濑奏",
    "Ichijou Ririka": "一条莉莉华",
    "Juufuutei Raden": "儒乌风亭螺钿",
    "Todoroki Hajime": "轰一",
    "Isaki Riona": "响咲莉欧娜",
    "Koganei Niko": "虎金妃笑虎",
    "Mizumiya Su": "水宫枢",
    "Rindo Chihaya": "轮堂千速",
    "Kikirara Vivi": "绮绮罗罗薇薇",
    "Ayunda Risu": "阿芸达·莉丝",
    "Moona Hoshinova": "暮娜·星之瓦",
    "Airani Iofifteen": "艾拉妮·伊欧菲芙婷",
    "Kureiji Ollie": "克蕾西·奥莉",
    "Anya Melfissa": "阿妮娅·梅尔菲莎",
    "Pavolia Reine": "帕沃莉亚·蕾内",
    "Vestia Zeta": "维斯蒂亚·泽塔",
    "Kaela Kovalskia": "卡埃拉·科瓦尔斯基亚",
    "Kobo Kanaeru": "可波·卡娜埃露",
    "Mori Calliope": "森美声",
    "Takanashi Kiara": "小鸟游琪亚拉",
    "Ninomae Ina'nis": "一伊那尔栖",
    "Gawr Gura": "噶呜·古拉",
    "Watson Amelia": "华生·阿米莉亚",
    "IRyS": "IRyS",
    "Tsukumo Sana": "九十九佐命",
    "Ceres Fauna": "塞蕾丝·法乌娜",
    "Ouro Kronii": "奥罗·克洛尼",
    "Nanashi Mumei": "七诗无名",
    "Hakos Baelz": "哈科斯·贝尔兹",
    "Shiori Novella": "诗织·诺维拉",
    "Koseki Bijou": "古石碧珠",
    "Nerissa Ravencroft": "内丽莎·雷文克罗夫特",
    "Fuwawa Abyssgard": "芙瓦瓦·阿比斯加德",
    "Mococo Abyssgard": "莫可可·阿比斯加德",
    "FUWAMOCO": "FUWAMOCO",
    "Elizabeth Rose Bloodflame": "伊丽莎白·罗丝·布拉德弗雷姆",
    "Gigi Murin": "吉吉·穆林",
    "Cecilia Immergreen": "塞西莉亚·伊默格林",
    "Raora Panthera": "拉奥拉·潘瑟拉",
}

# 常见的成员别名（含全员日文名）-> 规范页面名（用于合作曲与日文标题精准归属）
MEMBER_ALIASES: dict[str, str] = {
    "Robocosan": "Roboco",
    "Roboco-san": "Roboco",
    "Haachama": "Akai Haato",
    "Laplus Darknesss": "La+ Darknesss",
    "La+ Darkness": "La+ Darknesss",
    "Fuwawa Abyssgard": "FUWAMOCO",
    "Mococo Abyssgard": "FUWAMOCO",
    "@FUWAMOCOch": "FUWAMOCO",
    "@AZKi_VDiVA": "AZKi",
    "Fuwawa": "FUWAMOCO",
    "Mococo": "FUWAMOCO",
    "Ina": "Ninomae Ina'nis",
    "Calli": "Mori Calliope",
    "Suisei": "Hoshimachi Suisei",
    "Marine": "Houshou Marine",
    "Pekora": "Usada Pekora",
    "Miko": "Sakura Miko",
    "Fubuki": "Shirakami Fubuki",
    "Aqua": "Minato Aqua",
    "Towa": "Tokoyami Towa",
    "Watame": "Tsunomaki Watame",
    "Kanata": "Amane Kanata",
    "Sora": "Tokino Sora",
    "Chloe": "Sakamata Chloe",
    "Koyori": "Hakui Koyori",
    "Iroha": "Kazama Iroha",
    "Lui": "Takane Lui",
    "Subaru": "Oozora Subaru",
    "Okayu": "Nekomata Okayu",
    "Korone": "Inugami Korone",
    "Mio": "Ookami Mio",
    "Shion": "Murasaki Shion",
    "Ayame": "Nakiri Ayame",
    "Choco": "Yuzuki Choco",
    "Flare": "Shiranui Flare",
    "Noel": "Shirogane Noel",
    "Lamy": "Yukihana Lamy",
    "Nene": "Momosuzu Nene",
    "Botan": "Shishiro Botan",
    "Polka": "Omaru Polka",
    "Matsuri": "Natsuiro Matsuri",
    "Akirose": "Aki Rosenthal",
    "Mel": "Yozora Mel",
    "Luna": "Himemori Luna",
    "Coco": "Kiryu Coco",
    "Rushia": "Uruha Rushia",
    "Gura": "Gawr Gura",
    "Kiara": "Takanashi Kiara",
    "Ame": "Watson Amelia",
    "Amelia Watson": "Watson Amelia",
    "Baelz": "Hakos Baelz",
    "Bae": "Hakos Baelz",
    "Kronii": "Ouro Kronii",
    "Fauna": "Ceres Fauna",
    "Mumei": "Nanashi Mumei",
    "Sana": "Tsukumo Sana",
    "Moona": "Moona Hoshinova",
    "Risu": "Ayunda Risu",
    "Iofi": "Airani Iofifteen",
    "Ollie": "Kureiji Ollie",
    "Anya": "Anya Melfissa",
    "Reine": "Pavolia Reine",
    "Zeta": "Vestia Zeta",
    "Kaela": "Kaela Kovalskia",
    "Kobo": "Kobo Kanaeru",
    # 日文官方名（精准识别纯日文标题的合作作品）
    "ときのそら": "Tokino Sora",
    "ロボ子さん": "Roboco",
    "さくらみこ": "Sakura Miko",
    "星街すいせい": "Hoshimachi Suisei",
    "夜空メル": "Yozora Mel",
    "白上フブキ": "Shirakami Fubuki",
    "夏色まつり": "Natsuiro Matsuri",
    "アキ・ローゼンタール": "Aki Rosenthal",
    "赤井はあと": "Akai Haato",
    "はあちゃま": "Akai Haato",
    "湊あくあ": "Minato Aqua",
    "紫咲シオン": "Murasaki Shion",
    "百鬼あやめ": "Nakiri Ayame",
    "癒月ちょこ": "Yuzuki Choco",
    "大空スバル": "Oozora Subaru",
    "大神ミオ": "Ookami Mio",
    "猫又おかゆ": "Nekomata Okayu",
    "戌神ころね": "Inugami Korone",
    "兎田ぺこら": "Usada Pekora",
    "潤羽るしあ": "Uruha Rushia",
    "不知火フレア": "Shiranui Flare",
    "白銀ノエル": "Shirogane Noel",
    "宝鐘マリン": "Houshou Marine",
    "天音かなた": "Amane Kanata",
    "桐生ココ": "Kiryu Coco",
    "角巻わため": "Tsunomaki Watame",
    "常闇トワ": "Tokoyami Towa",
    "姫森ルーナ": "Himemori Luna",
    "雪花ラミィ": "Yukihana Lamy",
    "桃鈴ねね": "Momosuzu Nene",
    "獅白ぼたん": "Shishiro Botan",
    "魔乃アロエ": "Mano Aloe",
    "尾丸ポルカ": "Omaru Polka",
    "ラプラス・ダークネス": "La+ Darknesss",
    "鷹嶺ルイ": "Takane Lui",
    "博衣こより": "Hakui Koyori",
    "沙花叉クロヱ": "Sakamata Chloe",
    "風真いろは": "Kazama Iroha",
    "熱千めら": "Achichi Mela",
    "热千めら": "Achichi Mela",
    "@AchichiMela": "Achichi Mela",
    "宙科そぴあ": "Sorashina Sopia",
    "@SorashinaSopia": "Sorashina Sopia",
    "鈴鳴つづり": "Suzuna Tsuzuri",
    "铃鸣つづり": "Suzuna Tsuzuri",
    "@SuzunaTsuzuri": "Suzuna Tsuzuri",
    "百灯キョーコ": "Hyakuto Kyoko",
    "@HyakutoKyoko": "Hyakuto Kyoko",
    "火威青": "Hiodoshi Ao",
    "音乃瀬奏": "Otonose Kanade",
    "一条莉々華": "Ichijou Ririka",
    "儒烏風亭らでん": "Juufuutei Raden",
    "轟はじめ": "Todoroki Hajime",
    "響咲リオナ": "Isaki Riona",
    "虎金妃笑虎": "Koganei Niko",
    "水宮枢": "Mizumiya Su",
    "輪堂千速": "Rindo Chihaya",
    "綺々羅々ヴィヴィ": "Kikirara Vivi",
    "森カリオペ": "Mori Calliope",
    "小鳥遊キアラ": "Takanashi Kiara",
    "一伊那尓栖": "Ninomae Ina'nis",
    "がうる・ぐら": "Gawr Gura",
    "ワトソン・アメリア": "Watson Amelia",
    "こぼ・かなえる": "Kobo Kanaeru",
    "ムーナ・ホシノヴァ": "Moona Hoshinova",
    "アユンダ・リス": "Ayunda Risu",
    "アイラニ・イオフィフティーン": "Airani Iofifteen",
    "クレイジー・オリー": "Kureiji Ollie",
    "アーニャ・メルフィッサ": "Anya Melfissa",
    "パヴォリア・レイネ": "Pavolia Reine",
    "ベスティア・ゼータ": "Vestia Zeta",
    "カエラ・コヴァルスキア": "Kaela Kovalskia",
    "フワワ": "FUWAMOCO",
    "モココ": "FUWAMOCO",
    "フワモコ": "FUWAMOCO",
    "ネリッサ": "Nerissa Ravencroft",
    "古石ビジュー": "Koseki Bijou",
    "シオリ・ノヴェラ": "Shiori Novella",
    "ハコス・ベールズ": "Hakos Baelz",
    "オーロ・クロニー": "Ouro Kronii",
    "七詩ムメイ": "Nanashi Mumei",
    "セレス・ファウナ": "Ceres Fauna",
    "九十九佐命": "Tsukumo Sana",
}

# 外部频道严格准入时的无歧义独立艺名白名单（严禁加入 Suisei/Sora/Aqua/Marine/Luna/Flare/Noel 等常用单名！）
STRICT_UNIQUE_STAGE_NAMES: set[str] = {
    "azki",
    "irys",
    "fuwamoco",
    "haachama",
    "akirose",
    "roboco",
    "robocosan",
    "roboco-san",
}


def build_member_lookup(members: dict[str, dict[str, Any]]) -> dict[str, str]:
    """构建各种名字写法到规范成员 ID 的小写映射表。"""
    lookup: dict[str, str] = {}
    for mid, m in members.items():
        lookup[mid.lower()] = mid
        lookup[m["name"].lower()] = mid
        if m["zhName"]:
            lookup[m["zhName"].lower()] = mid
    for alias, target in MEMBER_ALIASES.items():
        if target in members:
            lookup[alias.lower()] = target
    return lookup


_WORD = "[a-z0-9_Ａ-Ｚａ-ｚ０-９]"
_HANDLE = re.compile(f"@{_WORD}+(?:[.-]{_WORD}+)*", re.I | re.ASCII)


def contains_latin_name(text: str, name: str) -> bool:
    """普通艺名可紧邻中日文。账号内的点和连字符也算账号的一部分。"""
    if not name:
        return False
    pattern = f"(?<!{_WORD}){re.escape(name)}(?!{_WORD})"
    for match in re.finditer(pattern, text, flags=re.I | re.ASCII):
        if "@" not in text:
            return True
        handle = next((h for h in _HANDLE.finditer(text) if h.start() <= match.start() < h.end()), None)
        if not handle or handle[0][1:].lower() == name.lstrip("@").lower():
            return True
    return False


def _is_cjk_name(name: str) -> bool:
    return any("\u3040" <= ch <= "\u9fff" for ch in name)


def extract_mentioned_members(
    text: str, lookup: dict[str, str], *, is_credit: bool = False
) -> list[str]:
    """从 wikitext 片段中识别所有提及到的 Hololive 女生组成员。"""
    found: list[str] = []
    seen: set[str] = set()
    # 1. 优先解析 [[Wiki Link]]
    for m in re.finditer(r"\[\[([^|\]]+)(?:\|([^\]]+))?\]\]", text):
        for cand in (m.group(1), m.group(2) or ""):
            c = cand.strip().lower()
            if c in lookup and lookup[c] not in seen:
                seen.add(lookup[c])
                found.append(lookup[c])
    # 2. 匹配英文全名与日文/中文名字（日文名无空格边界，直接子串匹配）
    low = text.lower()
    for name_low, mid in lookup.items():
        if mid in seen:
            continue
        is_cjk = _is_cjk_name(name_low)
        if is_cjk and len(name_low) >= 3:
            if name_low in low:
                seen.add(mid)
                found.append(mid)
        elif not is_cjk and (len(name_low) >= 5 or (is_credit and name_low in STRICT_UNIQUE_STAGE_NAMES)):
            if contains_latin_name(low, name_low):
                seen.add(mid)
                found.append(mid)
    return found


def _matches_strict_name(text: str, name: str) -> bool:
    if not name or name not in text:
        return False
    if _is_cjk_name(name):
        return len(name) >= 3
    if " " in name or name in STRICT_UNIQUE_STAGE_NAMES or name.startswith("@"):
        return contains_latin_name(text, name)
    return False


def extract_strict_holo_members(text: str, members: dict[str, dict[str, Any]]) -> list[str]:
    """按成员表顺序识别全名和独立艺名，再补充别名和已知账号。"""
    if not text or not members:
        return []
    low = text.lower()
    found: list[str] = []
    for mid, m in members.items():
        name = str(m.get("name") or mid).strip().lower()
        zh = str(m.get("zhName") or "").strip().lower()
        parts = name.split()
        if (
            _matches_strict_name(low, name)
            or _matches_strict_name(low, zh)
            or (len(parts) == 2 and _matches_strict_name(low, f"{parts[1]} {parts[0]}"))
        ):
            found.append(mid)

    for alias, target in MEMBER_ALIASES.items():
        if target in members and target not in found and _matches_strict_name(low, alias.strip().lower()):
            found.append(target)
    return found
