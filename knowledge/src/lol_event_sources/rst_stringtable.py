"""读取 GAME 里的中英 RST 原文，同一语言包内按键查词，不参与语义包生成。"""

from __future__ import annotations

import hashlib
import json
import re
import struct
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from .advisory_lock import advisory_file_lock
from .reference_source import SUPPORTED_LANGUAGES, main_version
from .wad_source import ManifestPair, open_extractor, resolve_pair

RST_MAGIC = b"RST"
# 两个语言 WAD 的内部目录都叫 en_us，只凭内部路径无法判定文件语言。
_INNER = "data/menu/en_us/lol.stringtable"
_NAMES = {lang: f"Global.{lang}-lol.stringtable" for lang in SUPPORTED_LANGUAGES}
_WADS = {lang: f"DATA/FINAL/Localized/Global.{lang}.wad.client" for lang in SUPPORTED_LANGUAGES}


@dataclass(frozen=True, slots=True)
class RstTable:
    """单份 RST 的格式、实际键位宽和原文，保留空字符串和共用文本的不同键。"""

    version: int
    hash_bits: int
    entries: dict[int, str]


def _parse(raw: bytes) -> RstTable:
    """用全部偏移检查字符串起点，不能把落在英文词中的偏移误判为有效条目。"""
    if len(raw) < 8 or raw[:3] != RST_MAGIC or raw[3] != 5:
        raise ValueError("需要完整的 RST 5 文件头")
    count = struct.unpack_from("<I", raw, 4)[0]
    start = 8 + 8 * count
    if not count or start >= len(raw) or raw[-1]:
        raise ValueError("RST 条目数、字符串区或结束符无效")
    pool: dict[int, str] = {}
    offset = 0
    while start + offset < len(raw):
        if len(pool) >= count:
            raise ValueError("RST 字符串数量超过条目数")
        end = raw.index(0, start + offset)
        pool[offset] = raw[start + offset : end].decode("utf-8")
        offset = end + 1 - start
    values = struct.unpack_from(f"<{count}Q", raw, 8)
    for bits in (38, 39, 40):
        if {value >> bits for value in values} != pool.keys():
            continue
        mask = (1 << bits) - 1
        entries = {value & mask: pool[value >> bits] for value in values}
        if len(entries) == count:
            return RstTable(raw[3], bits, entries)
    raise ValueError("RST 偏移未覆盖完整字符串区，或存在重复键")


def load(path: Path) -> RstTable:
    """读取一份原始字符串表。"""
    return _parse(path.read_bytes())


@dataclass(frozen=True, slots=True)
class StringtablePair:
    """语言表可按同键查证。没有清单的历史原件不声称来自同一补丁。"""

    chinese: RstTable
    english: RstTable
    game_version: str | None
    game_id: str | None

    def lookup(self, keyword: str) -> tuple[int, int, list[int]]:
        """按中文、英文分别统计命中，共用键只展示一次。"""
        term = keyword.casefold()
        if not term.strip():
            raise ValueError("关键词不能为空")
        zh = {key for key, text in self.chinese.entries.items() if term in text.casefold()}
        en = {key for key, text in self.english.entries.items() if term in text.casefold()}
        return len(zh), len(en), sorted(zh | en)


def read_pair(root: Path, *, expected: ManifestPair | None = None) -> StringtablePair:
    """按清单逐文件复核新缓存，也可查询仅有两份原件的旧目录。"""
    manifest = root / "stringtables.json"
    game_version = game_id = None
    digests = None
    if expected or manifest.exists():
        meta = json.loads(manifest.read_bytes())
        if not isinstance(meta, dict) or meta.get("schema_version") != 1:
            raise ValueError("字符串表清单格式无效")
        game_version, game_id, digests = meta.get("game_version"), meta.get("game_id"), meta.get("files")
        lcu_id, lcu_version = meta.get("lcu_id"), meta.get("lcu_version")
        if (
            not isinstance(digests, dict)
            or digests.keys() != set(_NAMES.values())
            or meta.get("wads") != _WADS
            or meta.get("path") != _INNER
            or not all(isinstance(i, str) and re.fullmatch("[0-9a-fA-F]{16}", i) for i in (game_id, lcu_id))
            or not isinstance(game_version, str)
            or not isinstance(lcu_version, str)
            or main_version(game_version) != main_version(lcu_version)
        ):
            raise ValueError("字符串表来源或文件清单不完整")
        if expected and (game_id, game_version, lcu_id, lcu_version) != (
            expected.game_id,
            expected.game_version,
            expected.lcu_id,
            expected.lcu_version,
        ):
            raise ValueError("已存字符串表与本轮 GAME 或 LCU 不符")
    tables = {}
    for lang, filename in _NAMES.items():
        payload = (root / filename).read_bytes()
        if digests is not None and digests[filename] != hashlib.sha256(payload).hexdigest():
            raise ValueError(f"字符串表与来源清单不符：{filename}")
        tables[lang] = _parse(payload)
    zh, en = tables["zh_CN"], tables["en_US"]
    if zh.hash_bits != en.hash_bits or zh.entries.keys().isdisjoint(en.entries):
        raise ValueError("两份字符串表无法按键对照")
    return StringtablePair(zh, en, game_version, game_id)


def live_pair(work: Path, region: str) -> tuple[Path, StringtablePair]:
    """从同一 GAME 获取双语原件，不向已有历史目录写入另一版文件。"""
    if work.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("字符串表缓存不能位于 knowledge 内")
    work.mkdir(parents=True, exist_ok=True)
    with advisory_file_lock(work / ".collection.lock"):
        cache = work / "cache"
        pair = resolve_pair(region, work_dir=cache / "resolver")
        root = cache / "stringtables" / f"{pair.game_id}-{pair.lcu_id}"
        if root.exists():
            return root, read_pair(root, expected=pair)
        extractor = open_extractor(pair.game_url, cache / "game" / pair.game_id)
        extracted = extractor.extract_files({wad: [_INNER] for wad in _WADS.values()})
        root.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=root.parent) as temporary:
            stage = Path(temporary) / "stringtables"
            stage.mkdir()
            digests = {}
            for lang, wad in _WADS.items():
                raw = extracted.get(wad, {}).get(_INNER)
                if not isinstance(raw, bytes):
                    raise ValueError(f"GAME 缺少字符串表：{wad}")
                filename = _NAMES[lang]
                (stage / filename).write_bytes(raw)
                digests[filename] = hashlib.sha256(raw).hexdigest()
            meta = {
                "schema_version": 1,
                "region": pair.region,
                "game_version": pair.game_version,
                "game_id": pair.game_id,
                "lcu_version": pair.lcu_version,
                "lcu_id": pair.lcu_id,
                "wads": _WADS,
                "path": _INNER,
                "files": digests,
            }
            (stage / "stringtables.json").write_bytes((json.dumps(meta, indent=2, sort_keys=True) + "\n").encode())
            tables = read_pair(stage, expected=pair)
            stage.rename(root)
    return root, tables
