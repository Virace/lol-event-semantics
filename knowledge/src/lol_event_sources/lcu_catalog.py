"""从用于配对的 LCU 清单按需读取大厅 JSON，不依赖已停止更新的 Git 镜像。"""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

from .collection_discovery import related_prime_ids, selected_champion_ids
from .reference_source import main_version
from .snapshot import SnapshotFile, metadata_files, validate_catalog_json, write_bytes
from .wad_source import ManifestPair, WadSourceError, lcu_extractor

_PLUGIN = "Plugins/rcp-be-lol-game-data"


def _bundle_paths(meta: dict[str, Any], locale: str) -> list[str]:
    """从插件描述选择本次语言的资源包；默认语言可能拆成多个 WAD。"""

    names = meta.get("globalAssetBundles")
    if locale != "default":
        languages = meta.get("perLocaleAssetBundles")
        if not isinstance(languages, dict):
            raise WadSourceError("LCU 插件描述缺少 perLocaleAssetBundles")
        names = next((v for k, v in languages.items() if k.lower() == locale.lower()), None)
    if not isinstance(names, list) or not names or not all(isinstance(name, str) and name for name in names):
        raise WadSourceError(f"LCU 插件描述缺少 {locale} 资源包")
    return [f"{_PLUGIN}/{name}" for name in names]


def _extract(extractor: Any, paths: set[str]) -> dict[str, bytes]:
    """只提取指定 JSON 所在的分片，要求每条声明在对应的 WAD 中唯一命中。"""

    from league_tools import WAD  # type: ignore[import-untyped]

    files = extractor.manifest.files
    description = files.get(f"{_PLUGIN}/description.json")
    if description is None:
        raise WadSourceError("LCU 清单缺少大厅插件描述")
    payload = description.download_chunks(description.chunks)
    if len(payload) != description.size:
        raise WadSourceError("LCU 插件描述长度与清单不符")
    document = json.loads(payload)
    if not isinstance(document, dict) or not isinstance(document.get("riotMeta"), dict):
        raise WadSourceError("LCU 插件描述缺少 riotMeta")
    requests: dict[str, list[str]] = defaultdict(list)
    for locale in sorted({path.split("/")[1] for path in paths}):
        lookup = {WAD.get_hash(f"{_PLUGIN}/{path}"): path for path in paths if path.startswith(f"global/{locale}/")}
        found: set[str] = set()
        for wad in _bundle_paths(document["riotMeta"], locale):
            if wad not in files:
                raise WadSourceError(f"LCU 清单缺少大厅 WAD：{wad}")
            for entry in extractor.get_wad_header(files[wad]).files:
                if (path := lookup.get(entry.path_hash)) is None:
                    continue
                if path in found:
                    raise WadSourceError(f"LCU 大厅目录不唯一：{path}")
                found.add(path)
                requests[wad].append(path)
        if missing := set(lookup.values()) - found:
            raise WadSourceError(f"LCU 大厅目录缺少：{', '.join(sorted(missing))}")
    result: dict[str, bytes] = {}
    for wad, targets in requests.items():
        for start in range(0, len(targets), 100):
            batch = targets[start : start + 100]
            blobs = extractor.extract_files({wad: [f"{_PLUGIN}/{path}" for path in batch]}).get(wad, {})
            for path in batch:
                data = blobs.get(f"{_PLUGIN}/{path}")
                if not isinstance(data, bytes):
                    raise WadSourceError(f"LCU 大厅目录未成功提取：{path}")
                validate_catalog_json(path, data)
                result[path] = data
    return result


def _previous_files(root: Path, source: dict[str, object]) -> dict[str, SnapshotFile]:
    """本地摘要只用于同一 LCU 和请求范围的缓存恢复；无有效记录就从清单取回。"""

    try:
        previous = json.loads((root / "metadata.json").read_bytes())
        if not isinstance(previous, dict) or any(previous.get(k) != v for k, v in source.items()):
            return {}
        return metadata_files(previous, (row["path"] for row in previous["files"]))
    except (FileNotFoundError, ValueError, KeyError, TypeError):
        return {}


def prepare_lcu_catalog(
    cache_root: Path,
    pair: ManifestPair,
    *,
    champions: tuple[str, ...] | None = None,
    maps: tuple[str, ...] | None = None,
    reference: bool = False,
    locales: tuple[str, ...] = ("default", "zh_CN"),
) -> Path:
    """准备采集或参考更新所需的同轮目录，返回包含原始文件及摘要清单的根目录。

    采集按所选英雄获取详情，地图共用一份地图表。参考更新需要所选语言的全体英雄、
    地图、物品和皮肤系列。缓存按 LCU 身份和请求范围隔离，避免互相替换来源。
    """

    patch = main_version(pair.lcu_version)
    if not re.fullmatch(r"[A-Fa-f0-9]{16}", pair.lcu_id) or main_version(pair.game_version) != patch:
        raise ValueError("LCU 清单缺少有效标识或与 GAME 不同补丁")
    if reference:
        champions, maps = None, None
        if not locales or set(locales) - {"default", "zh_CN"}:
            raise ValueError("参考目录仅支持 default 和 zh_CN")
    else:
        locales = ("default",)
    scope = {"champions": champions, "maps": maps != (), "reference": locales if reference else False}
    scope_id = hashlib.sha256(json.dumps(scope, sort_keys=True).encode()).hexdigest()[:24]
    root = cache_root / "catalogs" / f"lcu-{pair.lcu_id}" / scope_id
    source: dict[str, object] = {"schemaVersion": 1, "gameVersion": patch, "lcuManifestId": pair.lcu_id}
    previous = _previous_files(root, source)
    records: dict[str, SnapshotFile] = {}
    extractor = None

    def prepare(paths: set[str]) -> None:
        """按字节长度和 SHA-256 复核缓存，只补取缺失或损坏的目录。"""

        nonlocal extractor
        missing = set()
        for path in paths:
            cached = previous.get(path)
            target = root / path
            if cached and target.is_file() and cached.matches(target.read_bytes()):
                records[path] = cached
            else:
                missing.add(path)
        if missing:
            if extractor is None:
                extractor = lcu_extractor(pair)
            for path, data in _extract(extractor, missing).items():
                write_bytes(root / path, data)
                records[path] = SnapshotFile(path, len(data), hashlib.sha256(data).hexdigest())

    entries: set[str] = {"items", "skinlines"} if reference else set()
    if champions != ():
        entries.add("champion-summary")
    if maps != ():
        entries.add("maps")
    if not entries:
        raise ValueError("英雄与地图不能同时为 none")
    prepare({f"global/{lang}/v1/{name}.json" for lang in locales for name in entries})
    if champions != ():
        for lang in locales:
            folder = f"global/{lang}/v1"
            ids = selected_champion_ids(root / folder / "champion-summary.json", champions)
            if not ids:
                raise WadSourceError(f"LCU 大厅 {lang} 英雄目录为空")
            prepare({f"{folder}/champions/{identifier}.json" for identifier in ids})
            if champions is not None:
                related = related_prime_ids(root / folder, ids)
                prepare({f"{folder}/champions/{identifier}.json" for identifier in related})
    source["files"] = [
        {"path": path, "bytes": file.size, "sha256": file.digest} for path, file in sorted(records.items())
    ]
    write_bytes(root / "metadata.json", (json.dumps(source, sort_keys=True, indent=2) + "\n").encode())
    return root
