"""校验当前 GAME/LCU 和大厅快照的一致性，只取采集范围需要的目录。"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .collection_discovery import related_prime_ids, selected_champion_ids
from .http_fetch import fetch_bytes
from .reference_source import main_version
from .snapshot import RAW_URL, SnapshotFile, metadata_files, prepare_file, write_bytes
from .wad_source import ManifestPair

SUMMARY = "global/default/v1/champion-summary.json"
SKINS = "global/default/v1/skins.json"
MAPS = "global/default/v1/maps.json"
CHAMPION_PATH = re.compile(r"global/default/v1/champions/[0-9]+\.json")


def _metadata_files(data: bytes, pair: ManifestPair) -> dict[str, SnapshotFile]:
    """同补丁还需核对精确 LCU 身份，拒绝错用另一次构建的目录。"""

    metadata = json.loads(data)
    if not isinstance(metadata, dict) or metadata.get("schemaVersion") != 1:
        raise ValueError("采集目录 metadata schemaVersion 无效")
    version = metadata.get("gameVersion")
    if not isinstance(version, str) or not re.fullmatch(r"[0-9]+\.[0-9]+(?:\.[0-9]+)*", version):
        raise ValueError("采集目录 metadata 缺少有效 gameVersion")
    if main_version(version) != main_version(pair.game_version) or main_version(version) != main_version(
        pair.lcu_version
    ):
        raise ValueError(
            f"采集目录与本轮 manifest 版本不一致：catalog={version} game={pair.game_version} lcu={pair.lcu_version}"
        )
    if not pair.lcu_id or metadata.get("lcuManifestId") != pair.lcu_id:
        raise ValueError("采集目录 lcuManifestId 与本轮 LCU manifest 不一致或缺失")
    records = metadata.get("files")
    if not isinstance(records, list):
        raise ValueError("采集目录 metadata 缺少 files 清单")
    details = {
        record["path"]
        for record in records
        if isinstance(record, dict) and isinstance(record.get("path"), str) and CHAMPION_PATH.fullmatch(record["path"])
    }
    if not details:
        raise ValueError("采集目录 metadata.files 缺少英雄详情")
    return metadata_files(metadata, [SUMMARY, SKINS, MAPS, *details])


def prepare_catalog(
    cache_root: Path,
    pair: ManifestPair,
    *,
    champions: tuple[str, ...] | None = None,
    maps: tuple[str, ...] | None = None,
    fetcher: Callable[[str], bytes] = fetch_bytes,
    revision: str,
) -> Path:
    """按提交缓存已核验的目录，指定英雄时只抓取相关详情。

    每次重取固定提交的 metadata；本地缓存不能自行证明其来源。全量目录保留
    全局皮肤表，按需采集仅在指定英雄没有独立详情时才需要该表。
    """

    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("采集目录必须绑定完整 Git 提交 SHA")
    metadata = fetcher(f"{RAW_URL}/{revision}/metadata.json")
    files = _metadata_files(metadata, pair)
    root = cache_root / "catalogs" / revision

    def prepare(path: str) -> None:
        """验证目录声明、原始字节和各类 JSON 的顶层结构。"""

        prepare_file(root, revision, files[path], fetcher=fetcher)

    paths = {MAPS} if maps != () else set()
    identifiers: set[int] = set()
    if champions != ():
        prepare(SUMMARY)
        if champions is None:
            paths.add(SKINS)
        identifiers = selected_champion_ids(root / SUMMARY, champions)
        for identifier in identifiers:
            detail = f"global/default/v1/champions/{identifier}.json"
            if detail in files:
                paths.add(detail)
            elif (root / detail).exists():
                raise ValueError(f"缓存存在快照未声明的英雄详情：{detail}")
            else:
                paths.add(SKINS)
    with ThreadPoolExecutor(max_workers=6) as executor:
        list(executor.map(prepare, sorted(paths)))
    if champions is not None:
        for identifier in related_prime_ids(root / "global/default/v1", identifiers):
            detail = f"global/default/v1/champions/{identifier}.json"
            if detail not in files:
                raise ValueError(f"快照未声明基础英雄详情：{detail}")
            prepare(detail)
    write_bytes(root / "metadata.json", metadata)
    return root


def build_manifest_source(
    *,
    game_version: str,
    game_manifest_id: str,
    lcu_version: str,
    lcu_manifest_id: str,
    region: str,
) -> dict[str, object]:
    """记录可移植的同轮身份，所有目标完成前将原始数据标为待采集。"""

    if not all(value.strip() for value in (game_version, game_manifest_id, lcu_version, lcu_manifest_id, region)):
        raise ValueError("采集来源缺少 GAME、LCU 身份或区服")
    return {
        "schema_version": 1,
        "mode": "manifest",
        "region": region,
        "game_version": game_version,
        "lcu_version": lcu_version,
        "game_manifest": {"id": game_manifest_id, "version": game_version},
        "lobby_snapshot": {"game_version": game_version, "lcu_manifest_id": lcu_manifest_id},
        "sources": {"raw-bins": "pending"},
    }
