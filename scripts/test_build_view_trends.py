#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/build_view_trends.py 单元测试（快照幂等、脏数据熔断、边界清洗与窗口选择）。"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_view_trends as bvt


def _make_songs(pairs: list[tuple[str, int]]) -> dict:
    return {"songs": [{"id": sid, "views": v} for sid, v in pairs]}


class BuildViewTrendsTests(unittest.TestCase):
    def test_snapshot_upsert_idempotent_and_retention(self):
        store = {"schemaVersion": 1, "snapshots": []}
        store = bvt.upsert_snapshot(
            store,
            date_str="2026-10-01",
            captured_at="2026-10-01T10:00:00+08:00",
            source_commit="old1",
            views_map={"a": 100},
            retention_days=40,
        )
        store = bvt.upsert_snapshot(
            store,
            date_str="2026-12-26",
            captured_at="2026-12-26T10:00:00+08:00",
            source_commit="c1",
            views_map={"a": 200},
            retention_days=40,
        )
        # 同日再次写入应幂等覆盖而非重复追加，且超过 40 天的 2026-10-01 被滚动清理
        store = bvt.upsert_snapshot(
            store,
            date_str="2026-12-26",
            captured_at="2026-12-26T18:00:00+08:00",
            source_commit="c2",
            views_map={"a": 250},
            retention_days=40,
        )
        self.assertEqual([s["date"] for s in store["snapshots"]], ["2026-12-26"])
        self.assertEqual(store["snapshots"][0]["views"]["a"], 250)
        self.assertEqual(store["snapshots"][0]["sourceCommit"], "c2")

    def test_dirty_data_circuit_breaker(self):
        # 1. 超过 5% 曲目播放量为 0 -> 拒绝
        bad_payload = _make_songs([(f"s{i}", 1000 if i < 90 else 0) for i in range(100)])
        store = {"schemaVersion": 1, "snapshots": []}
        _, ok, reason = bvt.record_current_snapshot(store, bad_payload, date_str="2026-12-26", source_commit="x")
        self.assertFalse(ok)
        self.assertIn("占比过低", reason)

        # 2. 相对历史快照总播放量异常暴跌 > 5% -> 拒绝
        base_views = {f"s{i}": 100_000 for i in range(100)}
        store = bvt.upsert_snapshot(
            store,
            date_str="2026-12-20",
            captured_at="2026-12-20T10:00:00+08:00",
            source_commit="b1",
            views_map=base_views,
        )
        dropped_payload = _make_songs([(f"s{i}", 80_000) for i in range(100)])
        new_store, ok, reason = bvt.record_current_snapshot(
            store, dropped_payload, date_str="2026-12-26", source_commit="b2"
        )
        self.assertFalse(ok)
        self.assertIn("异常暴跌", reason)
        self.assertEqual(len(new_store["snapshots"]), 1)

    def test_boundary_cleaning_zero_prev_negative_delta_and_new_songs(self):
        store = {"schemaVersion": 1, "snapshots": []}
        store = bvt.upsert_snapshot(
            store,
            date_str="2026-12-20",
            captured_at="2026-12-20T10:00:00+08:00",
            source_commit="b1",
            views_map={
                "rising": 50_000,
                "zero_prev": 0,
                "dropped": 20_000,
                "flat": 10_000,
            },
        )
        store = bvt.upsert_snapshot(
            store,
            date_str="2026-12-26",
            captured_at="2026-12-26T10:00:00+08:00",
            source_commit="b2",
            views_map={
                "rising": 65_000,
                "zero_prev": 8_000,
                "dropped": 19_000,
                "flat": 10_000,
                "brand_new": 120_000,
            },
        )
        current_songs = [
            {"id": "rising", "views": 65_000},
            {"id": "zero_prev", "views": 8_000},
            {"id": "dropped", "views": 19_000},
            {"id": "flat", "views": 10_000},
            {"id": "brand_new", "views": 120_000},
        ]
        trends = bvt.compute_trends_payload(store, current_songs)
        win7 = trends["windows"]["7d"]
        self.assertTrue(win7["available"])
        self.assertEqual(win7["actualDays"], 6)
        self.assertEqual(win7["fromDate"], "2026-12-20")
        self.assertEqual(win7["toDate"], "2026-12-26")

        # 负增量和零增量不进入 bySong
        self.assertNotIn("dropped", win7["bySong"])
        self.assertNotIn("flat", win7["bySong"])
        # 新曲隔离到 newSongIds，不混入 bySong
        self.assertNotIn("brand_new", win7["bySong"])
        self.assertEqual(win7["newSongIds"], ["brand_new"])
        # 正常涨幅与除零保护
        self.assertEqual(win7["bySong"]["rising"]["delta"], 15_000)
        self.assertEqual(win7["bySong"]["rising"]["pct"], 30.0)
        self.assertEqual(win7["bySong"]["rising"]["dailyAvg"], 2500)
        self.assertEqual(win7["bySong"]["zero_prev"]["delta"], 8_000)
        self.assertIsNone(win7["bySong"]["zero_prev"]["pct"])

        # 1d（间隔 6 天 > 2 天）与 30d（最长 6 天 < 15 天）均如实标不可用
        self.assertFalse(trends["windows"]["1d"]["available"])
        self.assertFalse(trends["windows"]["30d"]["available"])


if __name__ == "__main__":
    unittest.main()
