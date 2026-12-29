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

import fetch_hololive_music as fhm
from music_fetch import client, discovery, wiki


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


if __name__ == "__main__":
    unittest.main()
