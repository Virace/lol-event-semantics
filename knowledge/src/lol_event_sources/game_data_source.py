"""按快照清单读取或下载参考更新需要的 GAME 文件。"""

from __future__ import annotations

import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .http_fetch import fetch_bytes
from .reference_source import SUPPORTED_LANGUAGES, Fetcher, assert_main_versions_match, main_version, parse_int
from .snapshot import RAW_URL, SnapshotFile, metadata_files, prepare_file, write_bytes

GAME_LOCALES = {"en_US": "default", "zh_CN": "zh_CN"}
CATALOGS = ("champion-summary.json", "maps.json", "skinlines.json", "items.json")


class GameDataSourceError(ValueError):
    """GAME 快照来源或声明的文件无效。"""


@dataclass(frozen=True, slots=True)
class GameDataSnapshot:
    """版本和摘要均来自同一份 metadata，读取原件时复核，避免混入别的缓存。"""

    root: Path
    version: str
    lcu_manifest_id: str
    metadata_sha256: str
    files: dict[str, SnapshotFile]

    @classmethod
    def open(cls, root: Path, game_version: str, metadata: bytes | None = None) -> GameDataSnapshot:
        """读取快照来源身份，旧缓存也需要对应原件的 metadata.json。"""

        if metadata is None:
            metadata = (root / "metadata.json").read_bytes()
        payload = json.loads(metadata)
        if not isinstance(payload, dict) or payload.get("schemaVersion") != 1:
            raise GameDataSourceError("GAME metadata.schemaVersion 必须为 1")
        version = payload.get("gameVersion")
        lcu_id = payload.get("lcuManifestId")
        if not isinstance(version, str) or not isinstance(lcu_id, str) or not re.fullmatch(r"[A-Fa-f0-9]{16}", lcu_id):
            raise GameDataSourceError("GAME metadata 缺少 gameVersion 或 lcuManifestId")
        assert_main_versions_match(game_version, version, "GAME metadata")
        if game_version != main_version(game_version) and game_version != version:
            raise GameDataSourceError(f"GAME metadata 无法证明指定构建版本：{version} != {game_version}")
        records = payload.get("files")
        if not isinstance(records, list):
            raise GameDataSourceError("GAME metadata 缺少 files")
        paths = [
            row["path"]
            for row in records
            if isinstance(row, dict)
            and isinstance(row.get("path"), str)
            and re.fullmatch(
                r"global/(default|zh_CN)/v1/(champion-summary|maps|items|skinlines|champions/[0-9]+)\.json", row["path"]
            )
        ]
        files = metadata_files(payload, paths)
        return cls(root, version, lcu_id, hashlib.sha256(metadata).hexdigest(), files)

    def file(self, language: str, name: str) -> SnapshotFile:
        """定位快照中的原始路径，禁止导入未列明的文件。"""

        path = f"global/{GAME_LOCALES[language]}/v1/{name}"
        try:
            return self.files[path]
        except KeyError as exc:
            raise GameDataSourceError(f"GAME metadata 未声明：{path}") from exc

    def read(self, language: str, name: str, *, optional: bool = False) -> Any:
        """按声明核对文件长度与 SHA-256，兼容旧本地目录 zh_cn。"""

        base = self.root / "global" / GAME_LOCALES[language]
        if language == "zh_CN" and not base.is_dir():
            base = self.root / "global" / "zh_cn"
        path = base / "v1" / name
        if optional and f"global/{GAME_LOCALES[language]}/v1/{name}" not in self.files and not path.exists():
            return None
        file = self.file(language, name)
        data = path.read_bytes()
        if not file.matches(data):
            raise GameDataSourceError(f"GAME 文件长度或 SHA-256 不符：{path}")
        return json.loads(data)


def download_game_data_snapshot_subset(
    *,
    output_root: Path | str,
    game_version: str,
    revision: str,
    languages: tuple[str, ...] = SUPPORTED_LANGUAGES,
    fetcher: Fetcher = fetch_bytes,
) -> None:
    """与事件采集共用按提交隔离的缓存，只补齐指定语言的目录和英雄详情。"""

    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise GameDataSourceError("大厅快照必须绑定完整 Git 提交 SHA")
    root = Path(output_root)
    metadata = fetcher(f"{RAW_URL}/{revision}/metadata.json")
    snapshot = GameDataSnapshot.open(root, game_version, metadata)

    def download(file: SnapshotFile) -> None:
        prepare_file(root, revision, file, fetcher=fetcher)

    files: list[SnapshotFile] = []
    for language in languages:
        summary_file = snapshot.file(language, CATALOGS[0])
        summary = json.loads(prepare_file(root, revision, summary_file, fetcher=fetcher))
        files.extend(snapshot.file(language, name) for name in CATALOGS[1:])
        files.extend(snapshot.file(language, f"champions/{key}.json") for key in champion_ids(summary))
    with ThreadPoolExecutor(max_workers=6) as executor:
        list(executor.map(download, files))
    write_bytes(root / "metadata.json", metadata)


def champion_ids(summary: Any) -> list[int]:
    """按英雄 ID 下载详情，排除没有详情的负数占位条目。"""

    if not isinstance(summary, list):
        raise GameDataSourceError("GAME champion-summary.json must be a list")
    return sorted(
        {key for row in summary if isinstance(row, dict) and (key := parse_int(row.get("id"))) is not None and key >= 0}
    )
