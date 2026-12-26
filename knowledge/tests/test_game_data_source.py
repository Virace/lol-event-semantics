"""GAME data snapshot 在线 source adapter 测试。"""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from lol_event_sources.game_data_source import (
    GameDataSourceError,
    champion_ids,
    download_game_data_snapshot_subset,
)


class GameDataSourceTests(unittest.TestCase):
    """验证 GAME data snapshot 按需下载。"""

    def test_champion_ids_dedupes_and_sorts(self) -> None:
        """英雄 id 从 summary 中稳定读取。"""

        self.assertEqual(champion_ids([{"id": "2"}, {"id": 1}, {"id": 1}, {"id": None}]), [1, 2])

    def test_champion_ids_requires_list(self) -> None:
        """summary 不是数组时失败。"""

        with self.assertRaisesRegex(GameDataSourceError, "list"):
            champion_ids({"data": []})

    def test_download_game_data_snapshot_subset_writes_ingestion_layout(self) -> None:
        """按需下载 GAME data 到现有 ingestion layout。"""

        calls: list[str] = []

        def snapshot_fetch(url: str) -> bytes:
            if not url.endswith("/metadata.json"):
                return fetch(url)
            files = []
            for locale in ("default", "zh_CN"):
                for name in ("champion-summary", "maps", "skinlines", "items", "champions/1"):
                    path = f"global/{locale}/v1/{name}.json"
                    raw = response(f"/{path}")
                    files.append({"path": path, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
            return json.dumps(
                {
                    "schemaVersion": 1,
                    "gameVersion": "16.12",
                    "lcuManifestId": "0123456789ABCDEF",
                    "files": files,
                }
            ).encode()

        def fetch(url: str) -> bytes:
            calls.append(url)
            return response(url)

        def response(url: str) -> bytes:
            if url.endswith("/global/default/v1/champion-summary.json"):
                return json.dumps([{"id": 1, "alias": "Annie", "name": "Annie"}]).encode("utf-8")

            if url.endswith("/global/zh_CN/v1/champion-summary.json"):
                return json.dumps([{"id": 1, "alias": "Annie", "name": "安妮"}], ensure_ascii=False).encode("utf-8")

            if url.endswith("/maps.json"):
                return json.dumps([{"id": 11, "mapStringId": "SummonersRift", "name": "Summoner's Rift"}]).encode(
                    "utf-8"
                )

            if url.endswith("/skinlines.json"):
                return json.dumps([{"id": 19, "name": "Star Guardian Season 1"}]).encode("utf-8")

            if url.endswith("/global/default/v1/items.json"):
                return json.dumps([{"id": 1035, "name": "Emberknife"}]).encode("utf-8")

            if url.endswith("/global/zh_CN/v1/items.json"):
                return json.dumps([{"id": 1035, "name": "灰烬小刀"}], ensure_ascii=False).encode("utf-8")

            if url.endswith("/champions/1.json"):
                return json.dumps({"id": 1, "alias": "Annie", "name": "Annie", "spells": []}).encode("utf-8")

            raise AssertionError(url)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "game-data"
            download_game_data_snapshot_subset(
                output_root=root,
                game_version="16.12",
                languages=("en_US", "zh_CN"),
                revision="0" * 40,
                fetcher=snapshot_fetch,
            )

            self.assertTrue((root / "global" / "default" / "v1" / "champion-summary.json").is_file())
            self.assertTrue((root / "global" / "default" / "v1" / "skinlines.json").is_file())
            self.assertTrue((root / "global" / "default" / "v1" / "items.json").is_file())
            self.assertTrue((root / "global" / "zh_CN" / "v1" / "items.json").is_file())
            self.assertTrue((root / "global" / "zh_CN" / "v1" / "champions" / "1.json").is_file())

        self.assertEqual(len(calls), 10)


if __name__ == "__main__":
    unittest.main()
