"""抓取和清洗共用的歌曲人工修正，按 YouTube 视频 ID 索引。"""

from typing import Any

MYTH_MEMBERS = ["Mori Calliope", "Takanashi Kiara", "Ninomae Ina'nis", "Gawr Gura", "Watson Amelia"]

MANUAL_SONG_FIXES: dict[str, dict[str, Any]] = {
    # 原版由 Kanaria 和星街合唱，另有星街单独演唱的专辑版。成员表只收录站内歌手。
    # https://www.youtube.com/watch?v=5Jja39-69G8
    "5Jja39-69G8": {"isCollab": True, "members": ["Hoshimachi Suisei"]},
    "-7zY0TkIFG4": {"isCollab": False, "members": ["Hoshimachi Suisei"]},
    # 按这次发行的四人演唱名单收录，保留历史期生名单供其他作品使用。
    # https://www.youtube.com/watch?v=3KYhMk63lj4
    "3KYhMk63lj4": {
        "isCollab": True,
        "members": ["Aki Rosenthal", "Akai Haato", "Shirakami Fubuki", "Natsuiro Matsuri"],
    },
    # 2022 年夏季短版 MV 当时的 JP 35 人。发布时间取视频日期。
    # https://www.youtube.com/watch?v=vQOPE6kHeoU
    "vQOPE6kHeoU": {
        "type": "original",
        "isCollab": True,
        "publishDate": "2022-08-31",
        "members": [
            "Tokino Sora", "Roboco", "Yozora Mel", "Aki Rosenthal", "Akai Haato",
            "Shirakami Fubuki", "Natsuiro Matsuri", "Minato Aqua", "Murasaki Shion",
            "Nakiri Ayame", "Yuzuki Choco", "Oozora Subaru", "AZKi", "Ookami Mio",
            "Sakura Miko", "Nekomata Okayu", "Inugami Korone", "Hoshimachi Suisei",
            "Usada Pekora", "Shiranui Flare", "Shirogane Noel", "Houshou Marine",
            "Amane Kanata", "Tsunomaki Watame", "Tokoyami Towa", "Himemori Luna",
            "Yukihana Lamy", "Momosuzu Nene", "Shishiro Botan", "Omaru Polka",
            "La+ Darknesss", "Takane Lui", "Hakui Koyori", "Sakamata Chloe", "Kazama Iroha",
        ],
    },
    "I1cdQp5uz5s": {
        "type": "cover",
        "isCollab": True,
        "members": MYTH_MEMBERS,
    },
    "akfBMR6p0vA": {"isCollab": False, "members": ["Sakamata Chloe"]},
    "CfUIwzDo4HE": {"isCollab": False, "members": ["Hoshimachi Suisei"]},
    "ZwX8qpi54vI": {"isCollab": False, "members": ["Nekomata Okayu"]},
    "uQQunuGbvtU": {"isCollab": False, "members": ["Kazama Iroha"]},
    "twUFbqyul_M": {"isCollab": False, "members": ["Gawr Gura"]},
    "LfI8sxSFtuE": {"isCollab": False, "members": ["Pavolia Reine"]},
    "RsJY8bli86s": {"isCollab": False, "members": ["Mori Calliope"]},
    "N9cflnJYZ9c": {"isCollab": False, "members": ["Mori Calliope"]},
    "XEHbF1PsLI4": {"isCollab": False, "members": ["Mori Calliope"]},
    "41f02t3Yg40": {"isCollab": False, "members": ["Mori Calliope"]},
    "zpv1HPrSS5U": {"isCollab": False, "members": ["Houshou Marine"]},
    "q4O-JlmrdQA": {"isCollab": False, "members": ["Tsunomaki Watame"]},
    # 樱巫女个人原创曲《DAIDAIDAIファンタジスタ》，修正历史误标为双人合作的问题
    # https://www.youtube.com/watch?v=7wEkDdBa4QQ
    "7wEkDdBa4QQ": {"type": "original", "isCollab": False, "members": ["Sakura Miko"]},
    # 星街彗星 × Mori Calliope 合作原创曲《Wicked》，补齐遗漏的 Mori Calliope 署名
    # https://www.youtube.com/watch?v=88QKF3yuiyI
    "88QKF3yuiyI": {"type": "original", "isCollab": True, "members": ["Hoshimachi Suisei", "Mori Calliope"]},
    # hololive English -Advent- 全员出道曲《Rebellion》，补齐 Shiori Novella 与 Koseki Bijou
    # https://www.youtube.com/watch?v=pYNYhSsR8EE
    "pYNYhSsR8EE": {
        "type": "original",
        "isCollab": True,
        "members": ["Shiori Novella", "Koseki Bijou", "Nerissa Ravencroft", "FUWAMOCO"],
    },
    # hololive Indonesia 1 期生 3 人《HI-15 (日本語版)》补齐成员署名
    # https://www.youtube.com/watch?v=fTiLguEpX5Y
    "fTiLguEpX5Y": {
        "type": "original",
        "isCollab": True,
        "members": ["Ayunda Risu", "Moona Hoshinova", "Airani Iofifteen"],
    },
    # 歌唱成员见 https://www.youtube.com/watch?v=jkJJuL6oiVo 的视频说明。
    "jkJJuL6oiVo": {
        "isCollab": True,
        "members": ["Amane Kanata", "Sakamata Chloe", "AZKi"],
    },
    # Here Comes the CHADCast 的发行署名见 https://hololive.hololivepro.com/music/809/
    "or6VC0FkOOw": {
        "isCollab": True,
        "members": ["Hakos Baelz", "Mori Calliope", "IRyS"],
    },
    # 每项依据对应视频的发行说明或本场演唱名单，来源为 https://www.youtube.com/watch?v=<视频 ID>。
    # Shuffle Medley 按十段翻唱的版本署名。
    "SirMcRmSEB4": {
        "type": "cover",
        "isCollab": True,
        "members": [
            "Shirogane Noel", "Oozora Subaru", "Omaru Polka", "Shishiro Botan",
            "Moona Hoshinova", "Akai Haato", "Sakamata Chloe", "Tsunomaki Watame",
            "Hoshimachi Suisei", "Sakura Miko",
        ],
    },
    "3QJD9iekpDQ": {
        "type": "original",
        "isCollab": True,
        "members": ["Oozora Subaru", "Minato Aqua", "Usada Pekora"],
    },
    # THIS IS MYTH 本次只列三人，另见 https://www.youtube.com/watch?v=1XYZ_2UTfkA
    "T2351eZtQC0": {
        "type": "original",
        "isCollab": True,
        "members": ["Mori Calliope", "Takanashi Kiara", "Ninomae Ina'nis"],
    },
    "mTX41QjX_VI": {
        "type": "original",
        "isCollab": True,
        "members": [
            "Minato Aqua", "Houshou Marine", "Sakamata Chloe", "Ninomae Ina'nis",
            "Gawr Gura",
        ],
    },
    "hABJ6skZeMI": {
        "type": "original",
        "isCollab": True,
        "members": [
            "Shiranui Flare", "Omaru Polka", "Sakura Miko", "Hoshimachi Suisei",
            "Shirogane Noel",
        ],
    },
    "C_AHQ2Rwx3s": {
        "type": "original",
        "isCollab": True,
        "members": [
            "Mori Calliope", "Takanashi Kiara", "Ninomae Ina'nis", "Gawr Gura",
            "Watson Amelia", "IRyS", "Ceres Fauna", "Ouro Kronii",
            "Nanashi Mumei", "Hakos Baelz",
        ],
    },
    "FiljPRAhodw": {
        "type": "original",
        "isCollab": True,
        "members": [
            "Amane Kanata", "Sakura Miko", "Himemori Luna", "Houshou Marine",
            "Shirakami Fubuki", "Yukihana Lamy",
        ],
    },
    "cZ4Yex_x6ZQ": {
        "type": "original",
        "isCollab": True,
        "members": ["Kureiji Ollie", "Anya Melfissa", "Pavolia Reine"],
    },
    "9nOyPQZ4NcY": {
        "type": "original",
        "isCollab": True,
        "members": ["Kureiji Ollie", "Anya Melfissa", "Pavolia Reine"],
    },
    "jSUv29L6cgY": {
        "type": "original",
        "isCollab": True,
        "members": ["Minato Aqua", "Oozora Subaru", "Momosuzu Nene"],
    },
    # 发行方在视频说明中列出演唱者。原创与翻唱曲目表见 https://hololivesuperexpo2023.hololivepro.com/news/02/
    "CeA9G09mxK4": {"type": "original", "isCollab": False, "members": ["Nakiri Ayame"]},
    "O5l_t1ENVt8": {"type": "original", "isCollab": True, "members": ["Sakura Miko", "Usada Pekora"]},
    "fRr2k5zHgQM": {"type": "original", "isCollab": True, "members": ["Gawr Gura", "Hakos Baelz"]},
    "N435_Q2tz6E": {"type": "cover", "isCollab": True, "members": ["Yozora Mel", "Yuzuki Choco"]},
    "aNfs9OzvPUo": {"type": "cover", "isCollab": False, "members": ["Himemori Luna"]},
    "6FjNsTheyt0": {"type": "cover", "isCollab": True, "members": ["Ookami Mio", "Hakui Koyori"]},
    "1PLdDE1Y0ig": {"type": "cover", "isCollab": False, "members": ["Kureiji Ollie"]},
    "1Zgaystriio": {"type": "cover", "isCollab": False, "members": ["Airani Iofifteen"]},
    "A-K-9al9d48": {"type": "cover", "isCollab": False, "members": ["Shiranui Flare"]},
    "PYFgPuVfrzs": {"type": "cover", "isCollab": False, "members": ["Tokino Sora"]},
    # アソビ★まわり隊！全员 4 人翻唱合唱，演唱成员见对应 YouTube 视频说明（https://www.youtube.com/watch?v=<视频 ID>）。
    "Bz-0fr1EdS8": {
        "type": "cover",
        "isCollab": True,
        "members": ["Achichi Mela", "Sorashina Sopia", "Suzuna Tsuzuri", "Hyakuto Kyoko"],
    },
    "oH10Bd3oK7I": {
        "type": "cover",
        "isCollab": True,
        "members": ["Achichi Mela", "Sorashina Sopia", "Suzuna Tsuzuri", "Hyakuto Kyoko"],
    },
}
