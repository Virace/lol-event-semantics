"""Data Dragon 按版本读取英雄摘要、详情和本地缓存。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .http_fetch import fetch_bytes
from .reference_source import SUPPORTED_LANGUAGES, Fetcher, assert_main_versions_match, checked_alias, main_version
from .snapshot import write_bytes

DATA_DRAGON_BASE_URL = "https://ddragon.leagueoflegends.com"


class DataDragonSourceError(ValueError):
    """Data Dragon 版本或英雄资料无效。"""


def select_data_dragon_version(versions: list[Any], game_version: str, exact: str | None = None) -> str:
    """指定补丁时只接受原值，否则按上游列表顺序选择同主版本首项。"""

    target = main_version(game_version)
    if exact is not None:
        assert_main_versions_match(game_version, exact)
    if not isinstance(versions, list):
        raise DataDragonSourceError("Data Dragon versions.json 应为版本列表")
    for version in versions:
        if isinstance(version, str) and (exact is None or version == exact) and main_version(version) == target:
            return version
    raise DataDragonSourceError(f"Data Dragon 不存在匹配版本：{exact or target}")


def checked_data(payload: Any, version: str, path: Path) -> dict[str, Any]:
    """同时核验文件声明和目标版本，不能仅凭目录名判断。"""

    if not isinstance(payload, dict) or payload.get("version") != version:
        raise DataDragonSourceError(f"Data Dragon 文件未声明匹配版本 {version}：{path}")
    data = payload.get("data")
    if not isinstance(data, dict) or not data:
        raise DataDragonSourceError(f"Data Dragon 文件缺少英雄资料：{path}")
    return data


def read_champion_summary(root: Path, version: str, language: str) -> dict[str, Any]:
    """读取单种语言的英雄摘要，核对条目自身声明的版本与英雄代号。"""

    path = root / version / "data" / language / "champion.json"
    data = checked_data(json.loads(path.read_bytes()), version, path)
    for alias, row in data.items():
        checked_alias(alias)
        if not isinstance(row, dict) or row.get("id") != alias or row.get("version", version) != version:
            raise DataDragonSourceError(f"Data Dragon 摘要英雄或版本不一致：{alias}，{path}")
    return data


def read_champion_detail(root: Path, version: str, language: str, alias: str) -> dict[str, Any]:
    """读取单英雄详情，保留摘要与详情之间的身份核对。"""

    path = root / version / "data" / language / "champion" / f"{checked_alias(alias)}.json"
    row = checked_data(json.loads(path.read_bytes()), version, path).get(alias)
    if not isinstance(row, dict) or row.get("id") != alias or row.get("version", version) != version:
        raise DataDragonSourceError(f"Data Dragon 详情英雄或版本不一致：{alias}，{path}")
    return row


def download_data_dragon_subset(
    *,
    output_root: Path | str,
    game_version: str,
    languages: tuple[str, ...] = SUPPORTED_LANGUAGES,
    version: str | None = None,
    fetcher: Fetcher = fetch_bytes,
) -> str:
    """优先下载每种语言的 championFull，仅在上游不可用或遗漏条目时逐个请求。"""

    versions = json.loads(fetcher(f"{DATA_DRAGON_BASE_URL}/api/versions.json"))
    selected = select_data_dragon_version(versions, game_version, version)
    root = Path(output_root)

    for language in languages:
        base = root / selected / "data" / language
        url = f"{DATA_DRAGON_BASE_URL}/cdn/{selected}/data/{language}"

        def load(name: str, *, optional: bool = False) -> dict[str, Any]:
            path = base / name
            if path.is_file():
                return checked_data(json.loads(path.read_bytes()), selected, path)
            try:
                raw = fetcher(f"{url}/{name}")
            except (OSError, RuntimeError):
                if optional:
                    return {}
                raise
            data = checked_data(json.loads(raw), selected, path)
            write_bytes(path, raw)
            return data

        summary = load("champion.json")
        full = load("championFull.json", optional=True)
        for alias in sorted(summary):
            checked_alias(alias)
            name = f"champion/{alias}.json"
            if alias in full:
                # 旧缓存拆分时丢失了 version，这里从已核对的本版原件恢复。
                detail = {"version": selected, "data": {alias: full[alias]}}
                write_bytes(base / name, json.dumps(detail, ensure_ascii=False).encode("utf-8"))
            else:
                load(name)
    return selected
