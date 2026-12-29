#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""单元测试：玩乐巡游队成员解析、member_channels 增量合并、Wiki 403 降级与空数据熔断。"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

ROOT_DIR = SCRIPTS_DIR.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import clean_and_audit
import fetch_hololive_music as fhm
from music_fetch import client, discovery, wiki
from music_fetch.cache import VideoCache


class TestWikiFallbackAndChannels(unittest.TestCase):
    def test_asobi_mawari_tai_classification(self) -> None:
        self.assertEqual(wiki.classify_branch_and_gen("ASOBI★MAWARI-TAI!"), ("JP", "ASOBI★MAWARI-TAI!"))
        self.assertEqual(wiki.classify_branch_and_gen("[[ASOBI★MAWARI-TAI!]]"), ("JP", "ASOBI★MAWARI-TAI!"))
        self.assertEqual(wiki.classify_branch_and_gen("アソビ★まわり隊！"), ("JP", "ASOBI★MAWARI-TAI!"))
        self.assertIsNone(wiki.classify_branch_and_gen("HOLOSTARS 1st Generation"))

    def test_merge_member_channels_incremental_and_preserve_manual(self) -> None:
        existing = {
            "Existing Auto": {"handle": "@AutoOld", "channelId": "", "source": "wiki"},
            "Manual Member": {
                "handle": "@ManualKeep",
                "channelId": "UC_MANUAL_00000000000001",
                "source": "manual",
                "manual": True,
            },
            "Keep Deleted From Wiki": {
                "handle": "@NeverDelete",
                "channelId": "UC_KEEP_0000000000000002",
                "source": "wiki",
            },
        }
        discovered = {
            "Existing Auto": ("@AutoNewShouldNotOverwrite", "UC_FILLED_00000000000003"),
            "Manual Member": ("@WikiTriesOverwrite", "UC_WIKI_SHOULD_NOT_WIN04"),
            "Hyakuto Kyoko": ("@HyakutoKyoko", "UCSjQDxud2HkAO2DVD3lwxmw"),
        }

        merged, changed = discovery.merge_member_channels(existing, discovered)
        self.assertTrue(changed)
        # 1. 只增不删
        self.assertIn("Keep Deleted From Wiki", merged)
        self.assertIn("Hyakuto Kyoko", merged)
        # 2. 不覆盖手动补录条目
        self.assertEqual(merged["Manual Member"]["handle"], "@ManualKeep")
        self.assertEqual(merged["Manual Member"]["channelId"], "UC_MANUAL_00000000000001")
        # 3. 自动条目只补齐缺失字段，不覆盖已有非空值
        self.assertEqual(merged["Existing Auto"]["handle"], "@AutoOld")
        self.assertEqual(merged["Existing Auto"]["channelId"], "UC_FILLED_00000000000003")

        # 再次合并相同内容应无变化
        merged2, changed2 = discovery.merge_member_channels(merged, discovered)
        self.assertFalse(changed2)
        self.assertEqual(merged2, merged)

    def test_save_and_load_member_channels_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "member_channels.json"
            sample = {
                "Hyakuto Kyoko": {"handle": "@HyakutoKyoko", "channelId": "UCSjQDxud2HkAO2DVD3lwxmw", "source": "wiki"}
            }
            discovery.save_member_channels(sample, path=p)
            loaded = discovery.load_member_channels(path=p)
            self.assertEqual(loaded, sample)

    def test_wiki_403_triggers_fallback_with_existing_catalog(self) -> None:
        existing_catalog = {
            "members": [
                {
                    "id": "Hyakuto Kyoko",
                    "name": "Hyakuto Kyoko",
                    "zhName": "百灯キョーコ",
                    "emoji": "👮📢",
                    "branch": "JP",
                    "gen": "ASOBI★MAWARI-TAI!",
                    "status": "active",
                    "debut": "2026-09-25",
                    "wikiTitle": "Hyakuto Kyoko",
                }
            ],
            "songs": [
                {
                    "id": "dQw4w9WgXcQ",
                    "title": "Test Song",
                    "type": "original",
                    "isCollab": False,
                    "members": ["Hyakuto Kyoko"],
                    "views": 12345,
                    "publishDate": "2026-10-01",
                }
            ],
        }
        with mock.patch.object(
            client,
            "fetch_wiki_pages",
            side_effect=client.WikiUnavailableError("hololive.wiki 不可访问（HTTP 403）", status_code=403),
        ):
            cat = fhm._fetch_wiki_catalog(existing_catalog)
        self.assertTrue(cat.degraded)
        self.assertIn("403", cat.degrade_reason)
        self.assertIn("Hyakuto Kyoko", cat.members)
        self.assertIn("dQw4w9WgXcQ", cat.songs)

    def test_assert_refresh_healthy_blocks_empty_or_failed_youtube(self) -> None:
        wiki_degraded = fhm._WikiCatalog(members={"A": {}}, member_pages={}, songs={"v1": {}}, degraded=True, degrade_reason="HTTP 403")
        existing = {"members": [{"id": "A"}], "songs": [{"id": "v1"}]}
        ok_members = [{"id": "A"}]
        ok_songs = [{"id": "v1"}]

        # 1. YouTube 详情全部失败 -> 直接中止
        with self.assertRaises(SystemExit):
            fhm._assert_refresh_healthy(
                wiki=wiki_degraded,
                existing_catalog=existing,
                songs=ok_songs,
                members=ok_members,
                yt_attempted=100,
                yt_succeeded=0,
                changes=discovery.ChannelChanges({}, [], channels_attempted=10, channels_succeeded=10, videos_seen=100),
                is_limited=False,
            )

        # 2. YouTube 详情成功率过低 (<50%) -> 直接中止
        with self.assertRaises(SystemExit):
            fhm._assert_refresh_healthy(
                wiki=wiki_degraded,
                existing_catalog=existing,
                songs=ok_songs,
                members=ok_members,
                yt_attempted=100,
                yt_succeeded=40,
                changes=discovery.ChannelChanges({}, [], channels_attempted=10, channels_succeeded=10, videos_seen=100),
                is_limited=False,
            )

        # 3. 降级模式下频道扫描返回空数据 -> 直接中止
        with self.assertRaises(SystemExit):
            fhm._assert_refresh_healthy(
                wiki=wiki_degraded,
                existing_catalog=existing,
                songs=ok_songs,
                members=ok_members,
                yt_attempted=100,
                yt_succeeded=95,
                changes=discovery.ChannelChanges({}, [], channels_attempted=80, channels_succeeded=0, videos_seen=0),
                is_limited=False,
            )

        # 4. 正常健康结果 -> 放行
        fhm._assert_refresh_healthy(
            wiki=wiki_degraded,
            existing_catalog=existing,
            songs=ok_songs,
            members=ok_members,
            yt_attempted=100,
            yt_succeeded=95,
            changes=discovery.ChannelChanges({}, [], channels_attempted=80, channels_succeeded=78, videos_seen=5000),
            is_limited=False,
        )

    def test_degraded_preserves_subtitle_and_aliases(self) -> None:
        existing_catalog = {
            "members": [
                {
                    "id": "Hoshimachi Suisei",
                    "name": "Hoshimachi Suisei",
                    "zhName": "星街彗星",
                    "emoji": "☄️",
                    "branch": "JP",
                    "gen": "JP 0期生",
                    "status": "active",
                    "debut": "2018-03-22",
                    "wikiTitle": "Hoshimachi Suisei",
                }
            ],
            "songs": [
                {
                    "id": "a51VH9BYzZA",
                    "title": "ビビデバ / 星街すいせい(official)",
                    "title_ja": "ビビデバ / 星街すいせい(official)",
                    "title_en": "BIBBIDIBA",
                    "ytTitle": "BIBBIDIBA",
                    "aliases": ["BIBBIDIBA", "Bibideba"],
                    "type": "original",
                    "isCollab": False,
                    "members": ["Hoshimachi Suisei"],
                    "views": 188000000,
                    "publishDate": "2024-03-22",
                    "duration": 170,
                }
            ],
        }
        cat = fhm._build_fallback_wiki_catalog(existing_catalog, "HTTP 403")
        # 降级曲目应保留原有 ytTitle 作为 wiki_title
        self.assertEqual(cat.songs["a51VH9BYzZA"]["title"], "BIBBIDIBA")

        with tempfile.TemporaryDirectory() as td:
            cache = VideoCache(Path(td) / "yt_cache.json", refresh_views=False, ttl_sec=86400)
            cache.remember_catalog(existing_catalog)
            # 模拟全新无缓存环境下 YouTube next 返回空 descAliases
            cache.store_metadata(
                "a51VH9BYzZA",
                {
                    "videoId": "a51VH9BYzZA",
                    "ok": True,
                    "views": 189000000,
                    "ytTitle": "ビビデバ / 星街すいせい(official)",
                    "titleJa": "ビビデバ / 星街すいせい(official)",
                    "descAliases": [],
                    "channel": "Suisei Channel",
                    "publishDate": "2024-03-22",
                    "duration": 0,
                },
            )
            built = fhm._build_song("a51VH9BYzZA", cat.songs["a51VH9BYzZA"], cache.entries["a51VH9BYzZA"])
            self.assertEqual(built["ytTitle"], "BIBBIDIBA")
            self.assertEqual(built["title_en"], "BIBBIDIBA")
            self.assertEqual(built["duration"], 170)
            self.assertIn("Bibideba", built["aliases"])
            self.assertIn("BIBBIDIBA", built["aliases"])

    def test_clean_and_audit_asobi_mawari_tai_roster(self) -> None:
        expected = ["Achichi Mela", "Sorashina Sopia", "Suzuna Tsuzuri", "Hyakuto Kyoko"]
        self.assertEqual(
            clean_and_audit.detect_unit_roster({"title": "怪物 / アソビ★まわり隊！(cover) 【歌ってみた/ホロライブ 】"}),
            expected,
        )
        self.assertEqual(
            clean_and_audit.detect_unit_roster({"title": "【おちゃめ機能】アソビ★まわり隊！が吹っ切れた【歌ってみた/ホロライブ】"}),
            expected,
        )
        # 带单人名的个人曲不应被误扩充为 4 人团曲
        self.assertIsNone(
            clean_and_audit.detect_unit_roster({"title": "テスト曲【百灯キョーコ/ホロライブ/アソビ★まわり隊！】"}),
        )


if __name__ == "__main__":
    unittest.main()
