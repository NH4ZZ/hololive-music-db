"""KTV 成员、组合和曲名的归一化规则，供自动绑定和人工候选共用。"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

import ktv_singers

# 77 位 Hololive 成员内部统一 member_id（slug）映射表：杜绝多语种名/简称子串碰运气
MEMBER_CANONICAL_TO_ID: dict[str, str] = {
    "Nekomata Okayu": "okayu",
    "Shirakami Fubuki": "fubuki",
    "Ookami Mio": "mio",
    "Inugami Korone": "korone",
    "Hoshimachi Suisei": "suisei",
    "Tokino Sora": "sora",
    "Sakura Miko": "miko",
    "AZKi": "azki",
    "Roboco": "roboco",
    "Natsuiro Matsuri": "matsuri",
    "Akai Haato": "haato",
    "Aki Rosenthal": "aki",
    "Hitomi Chris": "chris",
    "Yozora Mel": "mel",
    "Minato Aqua": "aqua",
    "Murasaki Shion": "shion",
    "Nakiri Ayame": "ayame",
    "Oozora Subaru": "subaru",
    "Yuzuki Choco": "choco",
    "Houshou Marine": "marine",
    "Usada Pekora": "pekora",
    "Shiranui Flare": "flare",
    "Shirogane Noel": "noel",
    "Uruha Rushia": "rushia",
    "Amane Kanata": "kanata",
    "Tokoyami Towa": "towa",
    "Tsunomaki Watame": "watame",
    "Himemori Luna": "luna",
    "Kiryu Coco": "coco",
    "Omaru Polka": "polka",
    "Momosuzu Nene": "nene",
    "Shishiro Botan": "botan",
    "Yukihana Lamy": "lamy",
    "Mano Aloe": "aloe",
    "Takane Lui": "lui",
    "La+ Darknesss": "laplus",
    "Sakamata Chloe": "chloe",
    "Hakui Koyori": "koyori",
    "Kazama Iroha": "iroha",
    "Kikirara Vivi": "vivi",
    "Koganei Niko": "niko",
    "Rindo Chihaya": "chihaya",
    "Isaki Riona": "riona",
    "Mizumiya Su": "su",
    "Otonose Kanade": "kanade",
    "Todoroki Hajime": "hajime",
    "Juufuutei Raden": "raden",
    "Hiodoshi Ao": "ao",
    "Ichijou Ririka": "ririka",
    "Moona Hoshinova": "moona",
    "Ayunda Risu": "risu",
    "Airani Iofifteen": "iofi",
    "Kureiji Ollie": "ollie",
    "Pavolia Reine": "reine",
    "Anya Melfissa": "anya",
    "Kobo Kanaeru": "kobo",
    "Vestia Zeta": "zeta",
    "Kaela Kovalskia": "kaela",
    "Nerissa Ravencroft": "nerissa",
    "FUWAMOCO": "fuwamoco",
    "Koseki Bijou": "bijou",
    "Shiori Novella": "shiori",
    "Gigi Murin": "gigi",
    "Elizabeth Rose Bloodflame": "elizabeth",
    "Cecilia Immergreen": "cecilia",
    "Raora Panthera": "raora",
    "Mori Calliope": "calliope",
    "Gawr Gura": "gura",
    "Takanashi Kiara": "kiara",
    "Ninomae Ina'nis": "ina",
    "Watson Amelia": "amelia",
    "Hakos Baelz": "baelz",
    "IRyS": "irys",
    "Nanashi Mumei": "mumei",
    "Ouro Kronii": "kronii",
    "Ceres Fauna": "fauna",
    "Tsukumo Sana": "sana",
}
MEMBER_ID_TO_CANONICAL: dict[str, str] = {v: k for k, v in MEMBER_CANONICAL_TO_ID.items()}

# 额外常见别名（含中文/日文/英文简称/常见拼写变体）-> 内部 member_id
_EXTRA_MEMBER_ALIASES: dict[str, list[str]] = {
    "okayu": ["猫又おかゆ", "猫又小粥", "おかゆ", "okayu"],
    "fubuki": ["白上フブキ", "白上吹雪", "フブキ", "fubuki"],
    "mio": ["大神ミオ", "大神澪", "ミオ", "mio"],
    "korone": ["戌神ころね", "戌神沁音", "ころね", "korone"],
    "suisei": ["星街すいせい", "星街彗星", "すいせい", "suisei"],
    "sora": ["ときのそら", "时乃空", "時乃空", "そら", "sora"],
    "miko": ["さくらみこ", "樱巫女", "櫻巫女", "みこ", "miko"],
    "azki": ["azki", "あずき"],
    "roboco": ["ロボ子さん", "ロボ子", "萝卜子", "robocosan", "roboco-san", "roboco"],
    "matsuri": ["夏色まつり", "夏色祭", "まつり", "matsuri"],
    "haato": ["赤井はあと", "赤井心", "はあちゃま", "haachama", "haato"],
    "aki": ["アキ・ローゼンタール", "アキロゼ", "亚绮·罗森塔尔", "akirose", "aki"],
    "chris": ["人見クリス", "人见克里斯", "chris"],
    "mel": ["夜空メル", "夜空梅露", "メル", "mel"],
    "aqua": ["湊あくあ", "凑あくあ", "凑阿库娅", "湊阿库娅", "あくあ", "aqua"],
    "shion": ["紫咲シオン", "紫咲诗音", "シオン", "shion"],
    "ayame": ["百鬼あやめ", "百鬼绫目", "あやめ", "ayame"],
    "subaru": ["大空スバル", "大空昴", "スバル", "subaru"],
    "choco": ["癒月ちょこ", "愈月巧可", "ちょこ", "choco"],
    "marine": ["宝鐘マリン", "宝钟玛琳", "寶鐘瑪琳", "マリン", "marine"],
    "pekora": ["兎田ぺこら", "兔田佩克拉", "ぺこら", "pekora"],
    "flare": ["不知火フレア", "不知火芙蕾雅", "フレア", "flare"],
    "noel": ["白銀ノエル", "白银诺艾尔", "ノエル", "noel"],
    "rushia": ["潤羽るしあ", "润羽露西娅", "るしあ", "rushia"],
    "kanata": ["天音かなた", "天音彼方", "かなた", "kanata"],
    "towa": ["常闇トワ", "常暗永远", "常暗永遠", "トワ", "towa"],
    "watame": ["角巻わため", "角卷绵芽", "わため", "watame"],
    "luna": ["姫森ルーナ", "姬森璐娜", "ルーナ", "luna"],
    "coco": ["桐生ココ", "桐生可可", "ココ", "coco"],
    "polka": ["尾丸ポルカ", "尾丸波尔卡", "ポルカ", "polka"],
    "nene": ["桃鈴ねね", "桃铃音音", "ねね", "nene"],
    "botan": ["獅白ぼたん", "狮白牡丹", "ぼたん", "botan"],
    "lamy": ["雪花ラミィ", "雪花菈米", "ラミィ", "lamy"],
    "aloe": ["魔乃アロエ", "魔乃阿萝耶", "アロエ", "aloe"],
    "lui": ["鷹嶺ルイ", "鹰岭琉依", "ルイ", "lui"],
    "laplus": ["ラプラス・ダークネス", "ラプラス", "拉普拉斯", "拉普拉斯·达克尼斯", "laplus", "la+ darkness", "laplus darknesss"],
    "chloe": ["沙花叉クロヱ", "沙花叉克洛伊", "クロヱ", "chloe"],
    "koyori": ["博衣こより", "博衣小夜璃", "こより", "koyori"],
    "iroha": ["風真いろは", "风真伊吕波", "いろは", "iroha"],
    "vivi": ["綺々羅々ヴィヴィ", "绮绮罗罗薇薇", "ヴィヴィ", "vivi"],
    "niko": ["虎金妃笑虎", "niko"],
    "chihaya": ["輪堂千速", "轮堂千速", "chihaya"],
    "riona": ["響咲リオナ", "响咲莉欧娜", "リオナ", "riona"],
    "su": ["水宮枢", "水宫枢"],
    "kanade": ["音乃瀬奏", "音乃濑奏", "kanade"],
    "hajime": ["轟はじめ", "轰一", "hajime"],
    "raden": ["儒烏風亭らでん", "儒乌风亭螺钿", "らでん", "raden"],
    "ao": ["火威青"],
    "ririka": ["一条莉々華", "一条莉莉华", "ririka"],
    "moona": ["ムーナ・ホシノヴァ", "暮娜·星之瓦", "ムーナ", "moona"],
    "risu": ["アユンダ・リス", "阿芸达·莉丝", "risu"],
    "iofi": ["アイラニ・イオフィフティーン", "艾拉妮·伊欧菲芙婷", "iofi"],
    "ollie": ["クレイジー・オリー", "克蕾西·奥莉", "ollie"],
    "reine": ["パヴォリア・レイネ", "帕沃莉亚·蕾内", "reine"],
    "anya": ["アーニャ・メルフィッサ", "阿妮娅·梅尔菲莎", "anya"],
    "kobo": ["コボ・カナエル", "こぼ・かなえる", "可波·卡娜埃露", "kobo"],
    "zeta": ["ベスティア・ゼータ", "维斯蒂亚·泽塔", "zeta"],
    "kaela": ["カエラ・コヴァルスキア", "卡埃拉·科瓦尔斯基亚", "kaela"],
    "nerissa": ["ネリッサ・レイヴンクロフト", "ネリッサ", "内丽莎·雷文克罗夫特", "nerissa"],
    "fuwamoco": ["フワモコ", "フワワ", "モココ", "fuwawa", "mococo", "fuwawa abyssgard", "mococo abyssgard", "fuwamoco"],
    "bijou": ["古石ビジュー", "古石碧珠", "bijou", "biboo"],
    "shiori": ["シオリ・ノヴェラ", "诗织·诺维拉", "shiori"],
    "gigi": ["ジジ・ムリン", "吉吉·穆林", "gigi"],
    "elizabeth": ["エリザベス・ローズ・ブラッドフレイム", "伊丽莎白·罗丝·布拉德弗雷姆", "elizabeth"],
    "cecilia": ["セシリア・イマーグリーン", "塞西莉亚·伊默格林", "cecilia"],
    "raora": ["ラオーラ・パンテーラ", "拉奥拉·潘瑟拉", "raora"],
    "calliope": ["森カリオペ", "森美声", "calliope", "calli"],
    "gura": ["がうる・ぐら", "噶呜·古拉", "gura"],
    "kiara": ["小鳥遊キアラ", "小鸟游琪亚拉", "kiara"],
    "ina": ["一伊那尓栖", "一伊那尔栖", "ninomae ina'nis", "ninomae inanis", "ina"],
    "amelia": ["ワトソン・アメリア", "华生·阿米莉亚", "amelia watson", "watson amelia", "amelia", "ame"],
    "baelz": ["ハコス・ベールズ", "哈科斯·贝尔兹", "baelz", "bae"],
    "irys": ["irys"],
    "mumei": ["七詩ムメイ", "ナナシ・ムメイ", "七诗无名", "mumei"],
    "kronii": ["オーロ・クロニー", "奥罗·克洛尼", "kronii"],
    "fauna": ["セレス・ファウナ", "塞蕾丝·法乌娜", "fauna"],
    "sana": ["九十九佐命", "sana"],
}

# Canonical cross-script aliases for song titles (normalized lowercase ASCII/kana/kanji).
# Maps variant -> canonical token group so e.g. "bibbidiba" matches "ビビデバ".
TITLE_EQUIV_GROUPS: list[list[str]] = [
    ["ビビデバ", "bibbidiba"],
    ["フォニイ", "phony"],
    ["グッバイ宣言", "goodbyesengen", "goodbye declaration"],
    ["stellar stellar", "stellarstellar"],
    ["ソワレ", "soiree", "soirée"],
    ["美少女無罪パイレーツ", "美少女无罪海盗", "bishoujomuzaipirates"],
    ["おちゃめ機能", "ochamekinou", "ochame kinou", "吹っ切れた"],
    ["失礼しますがrip", "excusemyrudenessbutcouldyoupleaserip", "rip"],
    ["requiem", "レクイエム"],
    ["iii", "スリー"],
    ["i'myourtreasurebox", "imyourtreasurebox", "treasurebox"],
    ["あくあ色ぱれっと", "aquairopalette", "阿库娅色调色盘"],
    ["ahoy我ら宝鐘海賊団", "ahoy", "我等宝钟海贼团"],
    ["nextcolorplanet", "ncp"],
    ["天球彗星は夜を跨いで", "tenkyuusuiseihayoruwomataide"],
    ["駆けろ", "kakero"],
    ["みちづれ", "michizure"],
    ["綺麗事", "kireigoto"],
    ["灼熱にて純情", "shakunetsunitejunjou", "wiiwiiwoo"],
    ["紫咲シオン", "mageofviolet"],
    ["iii", "3"],
]

# Short generic words that must NEVER trigger a loose substring match on their own.
STOP_TOKENS = {
    "cover", "original", "official", "music", "video", "musicvideo", "mv", "pv", "ver", "version",
    "live", "歌ってみた", "踊ってみた", "弾き語り", "カラオケ", "ニコカラ", "字幕", "纯k", "自用",
    "ktv", "hololive", "ホロライブ", "shorts", "short", "full", "anime", "originalanime",
    "covered", "coveredby", "feat", "with", "karaoke", "offvocal", "inst", "instrumental",
    "中字", "中日", "双语", "罗马音", "假名", "平假名", "注音", "跟唱", "练歌", "纯享", "特效",
    "dynamic", "lyrics", "lyric", "audio", "remake", "remix", "piano", "acoustic", "band",
    "birth", "birthday", "anniversary", "生诞", "生誕", "周年", "3d", "4k", "hd", "hd1080p",
    "歌枠", "切り抜き", "ch", "channel", "by", "the", "and", "for", "you", "love", "song",
    "one", "two", "new", "day", "night", "star", "sky", "blue", "red", "white", "black",
    "out", "end", "run", "fly", "go", "me", "my", "we", "in", "on", "to", "of", "is", "it",
    "no", "be", "up", "hi", "ha", "oh", "ah", "na", "la",
}

def _basic_norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "").lower()
    s = s.replace("’", "'").replace("‘", "'").replace("`", "'")
    return s

def compact(s: str) -> str:
    s = _basic_norm(s)
    s = re.sub(r"[\s_\-‐–—―−·•・!！?？,，。.、:：;；'\"“”‘’/／\\|~～♡♥☆★♪♫♬＆&×*#＋+`]+", "", s)
    return s


def kata_to_hira(s: str) -> str:
    """将全角片假名（ァ-ヶ）统一转为平假名（ぁ-ゖ），消除 まじかる / マジカル 差异。"""
    out: list[str] = []
    for ch in s:
        code = ord(ch)
        if 0x30A1 <= code <= 0x30F6:
            out.append(chr(code - 0x60))
        else:
            out.append(ch)
    return "".join(out)


# 内部 member_id 归一化查找表（compact 文本 -> member_id）
MEMBER_ALIAS_TO_ID: dict[str, str] = {}
for _canon, _mid in MEMBER_CANONICAL_TO_ID.items():
    MEMBER_ALIAS_TO_ID[compact(_canon)] = _mid
    MEMBER_ALIAS_TO_ID[compact(_mid)] = _mid
    # 同时支持 "名 姓" 倒序英文（如 "Koyori Hakui", "Marine Houshou"）
    _parts = _canon.split()
    if len(_parts) == 2:
        MEMBER_ALIAS_TO_ID[compact(f"{_parts[1]} {_parts[0]}")] = _mid
for _canon, _names in ktv_singers.ALIASES.items():
    _mid = MEMBER_CANONICAL_TO_ID.get(_canon)
    if not _mid:
        continue
    for _n in _names:
        _c = compact(_n)
        if _c:
            MEMBER_ALIAS_TO_ID[_c] = _mid
for _mid, _names in _EXTRA_MEMBER_ALIASES.items():
    for _n in _names:
        _c = compact(_n)
        if _c:
            MEMBER_ALIAS_TO_ID[_c] = _mid


def normalize_member_id(raw_name: str) -> str | None:
    """将任意中/日/英/简称成员名统一归一化为内部 member_id（如 宝鐘マリン / Houshou Marine / 宝钟玛琳 -> marine）。"""
    c = compact(raw_name)
    if not c:
        return None
    if c in MEMBER_ALIAS_TO_ID:
        return MEMBER_ALIAS_TO_ID[c]
    # 尝试平假名统一后再查一次
    ch = kata_to_hira(c)
    if ch in MEMBER_ALIAS_TO_ID:
        return MEMBER_ALIAS_TO_ID[ch]
    return None


def normalize_member_ids(raw_names: list[str] | set[str] | None) -> set[str]:
    """批量将成员名集合归一化为内部 member_id 集合。"""
    out: set[str] = set()
    for name in raw_names or []:
        mid = normalize_member_id(str(name))
        if mid:
            out.add(mid)
    return out


# 用于 KTV 标题成员补全的高置信长别名表（长度 >= 3 或明确无歧义全名，防止单字误触发）
_SAFE_TITLE_MEMBER_PATTERNS: list[tuple[str, str]] = sorted(
    [
        (alias_c, mid)
        for alias_c, mid in MEMBER_ALIAS_TO_ID.items()
        if len(alias_c) >= 4 or (len(alias_c) == 3 and any(ord(ch) > 127 for ch in alias_c))
    ],
    key=lambda x: -len(x[0]),
)


def _singer_strip_patterns() -> list[str]:
    names = [name for aliases in ktv_singers.ALIASES.values() for name in aliases]
    for group, aliases, _ in ktv_singers.GROUPS:
        names.extend([group, *aliases])
    names.extend([
        "hololive", "ホロライブ", "ホロメン", "ほろめん", "いろはにほへっとあやふぶみ", "いろはにほへっと",
        "あやふぶみ", "holoen", "holoid", "coveredby", "歌ってみた", "こぼかなえる",
        "森カリオペ", "宝鐘マリン", "星街すいせい", "白上フブキ", "湊あくあ", "百鬼あやめ",
        "兔田佩克拉", "兎田ぺこら", "常闇トワ", "天音かなた", "博衣こより", "沙花叉クロヱ",
        "ラプラスダークネス", "風真いろは", "鷹嶺ルイ", "轟はじめ", "音乃瀬奏", "輪堂千速",
        "一条莉々華", "儒烏風亭らでん", "火威青", "水宮枢", "虎金妃笑虎", "響咲リオナ",
        "綺々羅々ヴィヴィ", "戌神ころね", "猫又おかゆ", "大神ミオ", "大空スバル", "さくらみこ",
        "ときのそら", "ロボ子さん", "夏色まつり", "赤井はあと", "白銀ノエル", "不知火フレア",
        "角巻わため", "姫森ルーナ", "桃鈴ねね", "尾丸ポルカ", "雪花ラミィ", "獅白ぼたん",
        "癒月ちょこ", "紫咲シオン", "夜空メル", "桐生ココ", "潤羽るしあ", "アキローゼンタール",
    ])
    # 长词优先。同长度时保留词表顺序，以免相互包含的艺名改变删除结果。
    patterns = dict.fromkeys(compact(name) for name in names)
    return sorted((p for p in patterns if len(p) >= 3), key=len, reverse=True)


_SINGER_STRIP_PATTERNS = _singer_strip_patterns()

_EQUIV_MAP: dict[str, set[str]] = {}
for _grp in TITLE_EQUIV_GROUPS:
    _normed = {compact(x) for x in _grp} - {""}
    for _tok in _normed:
        _EQUIV_MAP.setdefault(_tok, set()).update(_normed)

_BRACKET_RE = re.compile(r"【([^】]*)】|\[([^\]]*)\]|「([^」]*)」|『([^』]*)』")
_SQUARE_BRACKET_RE = re.compile(r"【([^】]*)】|\[([^\]]*)\]")
_QUOTE_BRACKET_RE = re.compile(r"「([^」]*)」|『([^』]*)』")
_PAREN_RE = re.compile(r"\(([^)]*)\)|（([^）]*)）")
_NOISE_TAG_RE = re.compile(
    r"(?:ktv|纯k|純k|自用|カラオケ|ニコカラ|字幕|歌词|歌詞|逐字|双语|中日|罗马音|假名|平假名|注音|"
    r"跟唱|练歌|纯享|特效|卡拉ok|歌ってみた動画|歌ってみた|踊ってみた|弾き語り|生誕|生诞|高音质|高画质|"
    r"カバーソング|オリジナルソング|オリジナル楽曲|オリジナル曲|オリジナル|カバー|ソロでライブ風|リリックビデオ|"
    r"(?<![a-z])(?:karaoke|official|music\s*video|anime\s*mv|original\s*anime\s*mv|original\s*song|"
    r"original\s*rap|original|covered\s*by|cover|3d\s*live|sololive|live|ver\.?|version|mv|pv|"
    r"off\s*vocal|inst|hololive|full\.?\s*ver|full|short|shorts|youtube|nico|niconico|"
    r"feat\.?|prod\.?|4k|1080p|60fps|hdr|english|promise|advent|justice|myth|regloss|"
    r"flow\s*glow|blue\s*journey|idol\s*project|april\s*fool'?s|hi-res|hires|the\s*first\s*take)(?![a-z])|"
    r"ホロライブ)",
    re.I,
)

# Exact set of singer/group/branch names that must NEVER serve as song title tokens.
_BANNED_TITLE_TOKENS: set[str] = set(_SINGER_STRIP_PATTERNS) | set(STOP_TOKENS) | {
    "irys", "azki", "aqua", "marine", "suisei", "miko", "sora", "roboco", "fubuki", "matsuri",
    "haato", "haachama", "aki", "mel", "shion", "ayame", "subaru", "choco", "mio", "okayu",
    "korone", "pekora", "flare", "noel", "rushia", "kanata", "towa", "watame", "coco", "luna",
    "polka", "nene", "botan", "lamy", "lui", "chloe", "koyori", "laplus", "iroha", "vivi",
    "niko", "chihaya", "riona", "su", "kanade", "hajime", "raden", "ririka", "ao", "moona",
    "risu", "iofi", "reine", "anya", "ollie", "kobo", "zeta", "kaela", "nerissa", "fuwamoco",
    "bijou", "shiori", "gigi", "elizabeth", "cecilia", "raora", "calliope", "calli", "gura",
    "kiara", "ina", "amelia", "ame", "baelz", "bae", "mumei", "kronii", "fauna", "sana",
    "holoen", "holoid", "holojp", "holox", "holomyth", "holopromise", "holoadvent", "holojustice",
    "hololiveenglish", "hololiveindonesia", "hololiveenglishpromise", "hololiveenglishadvent",
    "hololiveenglishjustice", "hololiveenglishmyth", "hololiveidolproject", "bluejourney",
    "startend", "micomet", "soraz", "hologss", "nepolabo", "kanaken", "umisea", "lyra",
    "gamers", "hololivegamers", "regloss", "flowglow", "shiraken", "ayafubumi",
    "devis", "hololivedevis", "hololiveproduction", "producedby", "mixedby", "coveredby",
    "officialmv", "musicvideo", "originalsong", "originalanimemv", "covermv", "3dmv", "2dmv",
    "1stlive", "2ndlive", "3rdlive", "4thlive", "5thlive", "6thlive", "sololive", "solo", "livever",
    "hires", "performancevideo", "試聴動画", "conceptmovie", "music", "song",
    "中字", "歌词", "歌词版", "歌单", "自用", "纯k自用", "整活向", "整活", "循环自用", "四分钟",
    "あやめ", "マリン", "あくあ", "すいせい", "みこ", "そら", "フブキ", "まつり", "はあと",
    "シオン", "スバル", "ちょこ", "ミオ", "おかゆ", "ころね", "ぺこら", "フレア", "ノエル",
    "るしあ", "かなた", "トワ", "わため", "ココ", "ルーナ", "ポルカ", "ねね", "ぼたん",
    "ラミィ", "ルイ", "クロヱ", "こより", "ラプラス", "いろは", "ヴィヴィ", "奏", "はじめ",
    "らでん", "莉々華", "青", "千速", "枢", "笑虎", "リオナ",
    "星街", "宝鐘", "宝钟", "湊", "凑", "紫咲", "百鬼", "大空", "癒月", "大神", "猫又",
    "戌神", "兎田", "兔田", "不知火", "白銀", "白银", "潤羽", "天音", "常闇", "常暗",
    "角巻", "角卷", "桐生", "姫森", "尾丸", "桃鈴", "獅白", "雪花", "鷹嶺", "沙花叉",
    "博衣", "風真", "风真", "白上", "夏色", "赤井", "夜空", "桜", "樱",
    "星街すいせい", "宝鐘マリン", "湊あくあ", "犬山たまき", "神楽めあ", "緑仙", "96猫",
    "いろはにほへっとあやふぶみ", "いろはにほへっと", "あやふぶみ", "ホロメン", "ほろめん",
    "hatsune", "miku", "hatsunemiku", "roselia", "deco27", "kanaria", "ayase", "eve", "yoasobi",
    "fhana", "radwimps", "zutomayo", "reol", "ado", "sakanaction", "サカナクション",
    "ナナヲアカリ", "ななをあかり", "jonyakitory", "ポルノグラフィティ", "ぽるのぐらふぃてぃ",
    "thefirsttake", "fromthefirsttake", "ソング", "そんぐ",
    "covered", "remix", "ver", "fullver", "tvsize", "shortver", "anime", "mv", "pv", "live",
    "日本語", "英語", "中国語", "中日", "双语", "双語", "罗马音", "假名",
}


def _strip_singers(text: str) -> str:
    for pattern in _SINGER_STRIP_PATTERNS:
        if pattern in text:
            text = text.replace(pattern, "")
    return text


def _extract_single_kana_title(title: str) -> str | None:
    """识别极少数单字假名独立曲名（如尾丸波尔卡「ぽ」），仅当剥离标签与成员后核心恰好为 1 个假名时返回。"""
    s = _basic_norm(title)
    s = _BRACKET_RE.sub(" ", s)
    s = _PAREN_RE.sub(" ", s)
    s = re.sub(r"\bcovered\s+by\b.*$", " ", s, flags=re.I)
    s = _NOISE_TAG_RE.sub(" ", s)
    parts = [p.strip() for p in re.split(r"[/／|｜]|[\s]*[-‐–—―−_]+[\s]*|\|\||　{2,}", s) if p.strip()]
    non_singer_parts: list[str] = []
    for p in parts:
        c = compact(p)
        if not c or c in _BANNED_TITLE_TOKENS or normalize_member_id(c):
            continue
        c_ns = _strip_singers(c)
        if c_ns:
            non_singer_parts.append(c_ns)
    if len(non_singer_parts) == 1 and len(non_singer_parts[0]) == 1:
        ch = non_singer_parts[0]
        code = ord(ch)
        is_kana = (0x3041 <= code <= 0x3096) or (0x30A1 <= code <= 0x30F6)
        if is_kana:
            return kata_to_hira(ch)
    return None


def _extract_song_segments(title: str) -> set[str]:
    """Extract meaningful candidate title segments from a YouTube or Bilibili title."""
    s = _basic_norm(title)
    # Capture non-noise bracketed text too (many Hololive titles put the song name inside 【...】!)
    kept_brackets: list[str] = []
    def _bracket_repl(m: re.Match) -> str:
        inner = (m.group(1) or m.group(2) or m.group(3) or m.group(4) or "").strip()
        if not inner:
            return " "
        cleaned_inner = _NOISE_TAG_RE.sub(" ", inner)
        # If bracket still has substantial text after removing tags/singers, keep it
        if len(compact(cleaned_inner)) >= 2:
            kept_brackets.append(cleaned_inner)
        return " / "
    body = _BRACKET_RE.sub(_bracket_repl, s)
    # Remove trailing noise annotations in parentheses while keeping alternate titles like (Soirée)
    kept_parens: list[str] = []
    def _paren_repl(m: re.Match) -> str:
        inner = (m.group(1) or m.group(2) or "").strip()
        if not inner:
            return " "
        if _NOISE_TAG_RE.fullmatch(inner.strip()) or any(w in inner for w in ("cover", "official", "ver", "mv", "pv", "live", "生誕", "生诞", "karaoke", "字幕", "自用", "prod.", "feat.", "歌ってみた", "原曲", "本家", "original", "revenge", "music video", "lyric", "audio", "remaster", "edit", "mix")):
            # still keep short subtitle before comma/space if needed
            return " "
        if len(compact(inner)) >= 2:
            kept_parens.append(inner)
        return " "
    body = _PAREN_RE.sub(_paren_repl, body)
    # Remove "covered by ..." suffix
    body = re.sub(r"\bcovered\s+by\b.*$", " ", body, flags=re.I)
    body = re.sub(r"\bby\s+[a-z0-9_'\s]+$", " ", body, flags=re.I)
    # Remove noise suffixes like " - Official Music Video", " 2021生诞live ver"
    body = re.sub(r"\b\d{4}\s*(生誕|生诞|周年).*$", " ", body)
    body = _NOISE_TAG_RE.sub(" ", body)

    raw_parts = []
    for chunk in [body, *kept_brackets, *kept_parens]:
        # Split on typical title/artist separators (including U+2010 hyphen ‐ and U+2212 minus −)
        for p in re.split(r"[/／|｜]|[\s]+[-‐–—―−_]+[\s]+|[‐−]|\|\||　{2,}", chunk):
            p = p.strip()
            if p:
                raw_parts.append(p)
    # Also add full cleaned body (collapsed) for cases like "III" or single-word titles
    if body.strip():
        raw_parts.append(body.strip())

    tokens: set[str] = set()
    for p in raw_parts:
        # Remove trailing artist after single dash when looks like "Title-Artist"
        sub_candidates = [p]
        if re.search(r"[^\s][-‐−][^\s]", p):
            sub_candidates.extend(x.strip() for x in re.split(r"[-‐−]", p) if x.strip())
        for sc in sub_candidates:
            c = compact(sc)
            cand = _strip_singers(c)
            if c in _BANNED_TITLE_TOKENS or cand in _BANNED_TITLE_TOKENS:
                continue
            if len(cand) < 2 or (cand.isdigit() and len(cand) < 3):
                continue
            tokens.add(cand)
            hira = kata_to_hira(cand)
            if hira not in _BANNED_TITLE_TOKENS:
                tokens.add(hira)

    single_kana = _extract_single_kana_title(title)
    if single_kana:
        tokens.add(f"SINGLE_KANA:{single_kana}")

    # 只展开原有词的同义词，避免跨多个分组传递。
    for token in tokens.copy():
        tokens.update(_EQUIV_MAP.get(token, ()))
    return tokens


def title_core_tokens(title: str, extra_titles: list[str] | None = None) -> set[str]:
    tokens = _extract_song_segments(title)
    if extra_titles:
        for et in extra_titles:
            if et:
                tokens.update(_extract_song_segments(et))
    return tokens


def song_member_ids(song: dict[str, Any]) -> set[str]:
    """将曲库歌曲的演唱者统一归一化为内部 member_id 集合（如 Houshou Marine -> marine）。"""
    raw = list(song.get("members") or [])
    if song.get("soloMember"):
        raw.append(song["soloMember"])
    return normalize_member_ids(raw)


def extract_ktv_members(video: dict[str, Any]) -> tuple[set[str], list[str], list[str]]:
    """
    从 KTV 视频提取并统一归一化演唱者：
    返回 (normalized_member_ids, canonical_singer_ids, group_ids)。
    """
    bvid = str(video.get("bvid") or "")
    title = str(video.get("title") or "")
    singer_ids = list(video.get("singerIds") or [])
    group_ids = list(video.get("groupIds") or [])
    if not singer_ids and not group_ids:
        singer_ids, group_ids = ktv_singers.classify(title, bvid)

    member_ids = normalize_member_ids(singer_ids)

    # 若 groupIds 对应明确固定组合，同步展开归一化为 member_id
    for gname, _gkeys, gmembers in ktv_singers.GROUPS:
        if gname in group_ids:
            member_ids.update(normalize_member_ids(gmembers))

    # 兜底：若仍为空（例如旧数据未带 singerIds 且使用了 ktv_singers 之外的日/中/英别名），按长别名表安全补全
    if not member_ids and not group_ids:
        title_c = compact(title)
        for alias_c, mid in _SAFE_TITLE_MEMBER_PATTERNS:
            if alias_c in title_c:
                member_ids.add(mid)
                canon = MEMBER_ID_TO_CANONICAL.get(mid)
                if canon and canon not in singer_ids:
                    singer_ids.append(canon)

    return member_ids, singer_ids, group_ids


def extract_primary_song_part(ktv_title: str) -> str:
    """Quick clean of KTV title for substring safety checks (strips tags and singers, keeps 「...」/『...』 song names)."""
    s = _basic_norm(ktv_title)
    # 保留日文书名号「...」/『...』中的歌名正文，仅去除【...】/[...]标签壳
    s = _QUOTE_BRACKET_RE.sub(lambda m: " " + (m.group(1) or m.group(2) or "") + " ", s)
    s = _SQUARE_BRACKET_RE.sub(" ", s)
    s = _PAREN_RE.sub(" ", s)
    s = re.sub(r"\bcovered\s+by\b.*$", " ", s, flags=re.I)
    s = _NOISE_TAG_RE.sub(" ", s)
    return _strip_singers(compact(s))


def extract_compact_part(raw_title: str) -> str:
    s = _basic_norm(raw_title or "")
    s = _BRACKET_RE.sub(lambda m: " " + (m.group(1) or m.group(2) or m.group(3) or m.group(4) or "") + " ", s)
    s = _PAREN_RE.sub(" ", s)
    s = _NOISE_TAG_RE.sub(" ", s)
    return _strip_singers(compact(s))


def extract_song_compacts(song: dict[str, Any], include_yt_title: bool = True) -> list[str]:
    """汇总曲目的 title_ja / title / title_en / ytTitle / aliases 各自的主干紧凑串（含平假名版）。"""
    raw_titles = [
        song.get("title_ja") or "",
        song.get("title") or "",
        song.get("title_en") or "",
        (song.get("ytTitle") or "") if include_yt_title else "",
        *(song.get("aliases") or []),
    ]
    out: list[str] = []
    seen: set[str] = set()
    for rt in raw_titles:
        if not rt:
            continue
        c = extract_compact_part(str(rt))
        for cand in (c, kata_to_hira(c)):
            if cand and cand not in seen:
                seen.add(cand)
                out.append(cand)
    return out
