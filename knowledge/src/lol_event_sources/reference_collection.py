"""仓库内部 reference 精简合集。"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from difflib import SequenceMatcher
from io import StringIO
from pathlib import Path
from tempfile import mkdtemp
from typing import Any

from ruamel.yaml import YAML

from .reference_source import SUPPORTED_LANGUAGES, checked_alias

SCHEMA_VERSION = 2
DESCRIPTION_AUTO_MERGE_THRESHOLD = 0.97
GROUPS = ("champions", "maps", "skinlines", "skins", "items")


@dataclass(frozen=True, slots=True)
class ReferenceEntityInput:
    """待合并的实体基础信息。

    ``title`` / ``nicknames`` / ``search_alias`` 是英雄专用的名称体系扩展，
    分别承载称号、玩家俗称和拼音搜索别名；地图、皮肤系列复用本类型时留空。
    """

    id: int
    alias: str
    names: dict[str, str]
    source: str
    version: str
    title: dict[str, str] | None = None
    nicknames: dict[str, list[str]] | None = None
    search_alias: dict[str, list[str]] | None = None


@dataclass(frozen=True, slots=True)
class ReferenceSpellInput:
    """待合并的技能基础信息。"""

    slot: str
    id: str
    names: dict[str, str]
    source: str
    version: str


@dataclass(frozen=True, slots=True)
class ReferenceMapInput:
    """待合并的地图基础信息。"""

    id: int
    alias: str
    names: dict[str, str]
    source: str
    version: str


@dataclass(frozen=True, slots=True)
class ReferenceItemInput:
    """待合并的装备基础信息。

    装备以数字 id 为规范身份（跨语言、跨版本稳定），不设字符串 alias。
    """

    id: int
    names: dict[str, str]
    source: str
    version: str


@dataclass(frozen=True, slots=True)
class ReferenceSkinInput:
    """待合并的具体皮肤基础信息。"""

    champion_alias: str
    champion_id: int
    skin_number: int
    skin_token: str
    id: int
    alias: str
    names: dict[str, str]
    skinlines: list[dict[str, Any]]
    source: str
    version: str


@dataclass(frozen=True, slots=True)
class TextSnapshotInput:
    """待合并的长文本快照。"""

    language: str
    value: str
    source: str
    version: str


@dataclass(slots=True)
class ReferenceCollection:
    """仓库维护的累计 reference 合集。"""

    root: Path
    languages: tuple[str, ...] = SUPPORTED_LANGUAGES
    champions: dict[str, dict[str, Any]] = field(default_factory=dict)
    maps: dict[str, dict[str, Any]] = field(default_factory=dict)
    skinlines: dict[str, dict[str, Any]] = field(default_factory=dict)
    skins: dict[str, dict[str, Any]] = field(default_factory=dict)
    items: dict[str, dict[str, Any]] = field(default_factory=dict)
    source_versions: dict[str, dict[str, Any]] = field(default_factory=dict)
    updated_at: str | None = None
    _dirty: bool = False

    def __post_init__(self) -> None:
        """标准化根目录和语言顺序。"""

        self.root = Path(self.root)
        self.languages = tuple(self.languages)

    def set_source_version(self, source: str, **metadata: Any) -> None:
        """记录一个外部来源的版本或 hash 信息。"""

        current = self.source_versions.setdefault(source, {})
        for key, value in sorted(metadata.items()):
            if current.get(key) != value:
                self._dirty = True
            current[key] = value

    def merge_champion(self, item: ReferenceEntityInput) -> None:
        """合并一个英雄实体。"""

        alias = checked_alias(item.alias)
        key = canonical_key(self.champions, alias)
        if key is None:
            for other, champion in self.champions.items():
                if champion["entity"]["id"] == item.id:
                    raise ValueError(f"英雄 ID {item.id} 对应两个代号：{other} / {alias}")
            key = alias
        champion = self._merge_entity(self.champions, key, "champion", alias, item)
        champion.setdefault("spells", [])
        # FiddleSticks / Fiddlesticks 两端大小写不同，延用既有 Data Dragon 拼写。
        if item.source == "data_dragon":
            self._dirty = set_if_changed(champion["entity"], "alias", alias) or self._dirty
        self._merge_name_system(champion["entity"], item)

    def _merge_entity(
        self,
        group: dict[str, dict[str, Any]],
        key: str,
        kind: str,
        alias: str,
        item: ReferenceEntityInput | ReferenceMapInput | ReferenceItemInput | ReferenceSkinInput,
    ) -> dict[str, Any]:
        """先核对身份，再按语言和值累积来源，不覆盖已有实体。"""

        if key not in group:
            group[key] = {
                "schema_version": SCHEMA_VERSION,
                "entity": {"type": kind, "id": item.id, "alias": checked_alias(alias), "names": {}},
            }
            self._dirty = True
        row = group[key]
        entity = row["entity"]
        if entity["id"] != item.id or entity["alias"].casefold() != alias.casefold():
            raise ValueError(f"{kind} 身份冲突：{key}，{entity['id']} != {item.id}")
        for language, value in sorted(item.names.items()):
            self._dirty = (
                add_sourced_value(entity["names"].setdefault(language, []), value, item.source, item.version)
                or self._dirty
            )
        return row

    def _merge_name_system(self, entity: dict[str, Any], item: ReferenceEntityInput) -> None:
        """合并英雄名称体系扩展：称号、俗称、拼音搜索别名。"""

        for language, value in sorted((item.title or {}).items()):
            if not value:
                continue
            self._dirty = (
                add_sourced_value(
                    entity.setdefault("title", {}).setdefault(language, []),
                    value,
                    item.source,
                    item.version,
                )
                or self._dirty
            )

        for field_name, values_by_language in (
            ("nicknames", item.nicknames),
            ("search_alias", item.search_alias),
        ):
            for language, values in sorted((values_by_language or {}).items()):
                clean = [value for value in values if value]
                if not clean:
                    continue
                bucket = entity.setdefault(field_name, {}).setdefault(language, [])
                for value in clean:
                    self._dirty = add_sourced_value(bucket, value, item.source, item.version) or self._dirty

    def merge_spell(self, champion_alias: str, item: ReferenceSpellInput) -> None:
        """合并一个英雄技能。"""

        champion = self.require_champion(champion_alias)
        spell = find_or_create_spell(champion, item.slot)
        self._dirty = set_if_changed(spell, "slot", item.slot) or self._dirty
        self._dirty = add_sourced_value(spell.setdefault("ids", []), item.id, item.source, item.version) or self._dirty

        for language, value in sorted(item.names.items()):
            self._dirty = (
                add_sourced_value(
                    spell.setdefault("names", {}).setdefault(language, []),
                    value,
                    item.source,
                    item.version,
                )
                or self._dirty
            )

    def merge_map(self, item: ReferenceMapInput) -> None:
        """合并一个地图实体。"""

        self._merge_entity(self.maps, item.alias, "map", item.alias, item)

    def merge_item(self, item: ReferenceItemInput) -> None:
        """装备按数字 ID 聚合。"""

        self._merge_entity(self.items, str(item.id), "item", str(item.id), item)

    def merge_skinline(self, item: ReferenceEntityInput) -> None:
        """合并皮肤系列。"""

        self._merge_entity(self.skinlines, item.alias, "skinline", item.alias, item)

    def merge_skin(self, item: ReferenceSkinInput) -> None:
        """英雄代号和 SkinNN 共同标识具体皮肤。"""

        name = skin_reference_key(checked_alias(item.champion_alias), checked_alias(item.skin_token))
        key = canonical_key(self.skins, name) or name
        skin = self._merge_entity(self.skins, key, "skin", item.alias, item)
        entity = skin["entity"]
        entity.setdefault("champion_alias", item.champion_alias)
        entity.setdefault("skin_token", item.skin_token)
        for field_name, value in (("champion_id", item.champion_id), ("skin_number", item.skin_number)):
            if entity.setdefault(field_name, value) != value:
                raise ValueError(f"皮肤身份冲突：{key}，{field_name} != {value}")

        aliases = skin.setdefault("aliases", [])
        for alias in [
            item.alias,
            f"{item.champion_alias}{item.skin_token}",
            f"{item.champion_alias}Skin{item.skin_number}",
        ]:
            self._dirty = add_string_value(aliases, alias) or self._dirty

        skinline_rows = skin.setdefault("skinlines", [])
        for skinline in item.skinlines:
            self._dirty = add_sourced_skinline(skinline_rows, skinline, item.source, item.version) or self._dirty

    def merge_description(self, champion_alias: str, slot: str, item: TextSnapshotInput) -> None:
        """合并技能描述长文本快照。"""

        champion = self.require_champion(champion_alias)
        spell = find_or_create_spell(champion, slot)
        descriptions = spell.setdefault("descriptions", {})
        language_data = descriptions.setdefault(item.language, {"snapshots": []})
        snapshots = language_data.setdefault("snapshots", [])
        value_hash = text_hash(item.value)

        for snapshot in snapshots:
            if snapshot["hash"] == value_hash:
                # 历史 YAML 折行可能吞掉相邻空格。仅在原件精确命中历史摘要时恢复原文。
                self._dirty = set_if_changed(snapshot, "value", item.value) or self._dirty
                self._dirty = set_last_seen_if_newer(snapshot, item.version) or self._dirty
                self._dirty = add_source(snapshot.setdefault("sources", []), item.source, item.version) or self._dirty
                return

        if snapshots:
            previous = snapshots[-1]
            similarity = text_similarity(previous["value"], item.value)
            if similarity >= DESCRIPTION_AUTO_MERGE_THRESHOLD:
                self._dirty = set_last_seen_if_newer(previous, item.version) or self._dirty
                self._dirty = set_if_changed(previous, "similarity_to_latest", round(similarity, 6)) or self._dirty
                self._dirty = add_source(previous.setdefault("sources", []), item.source, item.version) or self._dirty
                return
        else:
            similarity = None

        snapshots.append(
            {
                "hash": value_hash,
                "value": item.value,
                "first_seen": item.version,
                "last_seen": item.version,
                "similarity_to_previous": round(similarity, 6) if similarity is not None else None,
                "review_status": "accepted" if similarity is None else "needs_review",
                "sources": [{"source": item.source, "first_seen": item.version, "last_seen": item.version}],
            }
        )
        self._dirty = True

    def require_champion(self, alias: str) -> dict[str, Any]:
        """返回已存在英雄；不存在时抛出明确错误。"""

        alias_key = canonical_key(self.champions, alias)
        if alias_key is not None:
            return self.champions[alias_key]

        try:
            return self.champions[alias]
        except KeyError as exc:
            raise KeyError(f"Champion must be merged before nested data: {alias}") from exc

    def to_manifest(self) -> dict[str, Any]:
        """生成合集 manifest。"""

        if self.updated_at is None or self._dirty:
            self.updated_at = current_timestamp()

        return {
            "schema_version": SCHEMA_VERSION,
            "updated_at": self.updated_at,
            "languages": list(self.languages),
            "source_versions": sort_mapping(self.source_versions),
            "entities": self.entity_counts(),
        }

    def entity_counts(self) -> dict[str, int]:
        """返回累计集合的各类实体总数。"""

        return {name: len(getattr(self, name)) for name in GROUPS}

    def write(self, output_root: Path | str | None = None) -> None:
        """只发布到新目录。全部分组写完后再重命名，失败时保留临时目录供核查。"""

        target = Path(output_root) if output_root is not None else self.root
        if target.exists() or target.is_symlink():
            raise FileExistsError(f"候选目录已存在：{target}")
        if self.root.exists() and target.resolve().is_relative_to(self.root.resolve()):
            raise ValueError("不能写入累计参考目录")
        target.parent.mkdir(parents=True, exist_ok=True)
        staging = Path(mkdtemp(prefix=f".{target.name}.pending-", dir=target.parent))
        try:
            for name in GROUPS:
                write_entity_group(staging / name, getattr(self, name))
            write_yaml(staging / "manifest.yaml", self.to_manifest())
            if target.exists() or target.is_symlink():
                raise FileExistsError(f"候选目录已存在：{target}")
            staging.rename(target)
        except (OSError, ValueError) as exc:
            raise RuntimeError(f"候选写出失败，保留未完成目录 {staging}：{exc}") from exc
        self._dirty = False


def load_reference_collection(root: Path | str) -> ReferenceCollection:
    """读取累计合集，文件缺失、异常身份和统计不符都不能作为新候选的基线。"""

    base = Path(root)
    if not base.exists():
        return ReferenceCollection(base)
    manifest = read_yaml(base / "manifest.yaml")
    if manifest.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"参考合集需要 schema_version {SCHEMA_VERSION}：{base}")
    collection = ReferenceCollection(
        base,
        languages=tuple(manifest["languages"]),
        source_versions=dict(manifest["source_versions"]),
        updated_at=manifest["updated_at"],
    )
    for name in GROUPS:
        setattr(collection, name, read_entity_group(base / name))
    if collection.entity_counts() != manifest.get("entities"):
        raise ValueError(f"参考实体统计与 manifest 不符：{base}")
    if len({row["entity"]["id"] for row in collection.champions.values()}) != len(collection.champions):
        raise ValueError(f"参考合集存在重复英雄 ID：{base}")
    return collection


def canonical_key(rows: dict[str, Any], key: str) -> str | None:
    """按大小写不敏感规则查找已有 key。"""

    if key in rows:
        return key

    normalized = key.casefold()
    for existing in rows:
        if existing.casefold() == normalized:
            return existing

    return None


def skin_reference_key(champion_alias: str, skin_token: str) -> str:
    """返回具体皮肤 reference 分组 key。"""

    return f"{champion_alias}/{skin_token}"


def find_or_create_spell(champion: dict[str, Any], slot: str) -> dict[str, Any]:
    """查找或创建指定技能槽。"""

    spells: list[dict[str, Any]] = champion.setdefault("spells", [])
    for spell in spells:
        if spell.get("slot") == slot:
            return spell

    spell = {"slot": slot, "ids": [], "names": {}}
    spells.append(spell)
    spells.sort(key=lambda row: str(row.get("slot") or ""))
    return spell


def set_if_changed(row: dict[str, Any], key: str, value: Any) -> bool:
    """仅在值变化时写入字段。"""

    if row.get(key) == value:
        return False

    row[key] = value
    return True


def add_sourced_value(rows: list[dict[str, Any]], value: str, source: str, version: str) -> bool:
    """把带来源的值加入数组，已有值只补来源。"""

    for row in rows:
        if row.get("value") == value:
            return add_source(row.setdefault("sources", []), source, version)

    rows.append({"value": value, "sources": [{"source": source, "first_seen": version, "last_seen": version}]})
    rows.sort(key=lambda row: str(row.get("value") or ""))
    return True


def add_string_value(rows: list[str], value: str) -> bool:
    """向字符串集合追加唯一值。"""

    if value in rows:
        return False

    rows.append(value)
    rows.sort()
    return True


def add_sourced_skinline(rows: list[dict[str, Any]], value: dict[str, Any], source: str, version: str) -> bool:
    """向皮肤系列集合追加唯一值，并记录来源。"""

    normalized = {key: value[key] for key in ["id", "alias", "name"] if key in value and value[key] not in (None, "")}
    if not normalized:
        return False

    for row in rows:
        if row.get("id") == normalized.get("id") and row.get("alias") == normalized.get("alias"):
            return add_source(row.setdefault("sources", []), source, version)

    normalized["sources"] = [{"source": source, "first_seen": version, "last_seen": version}]
    rows.append(normalized)
    rows.sort(key=lambda row: (row.get("id") is None, row.get("id") or 0, str(row.get("alias") or "")))
    return True


def add_source(rows: list[dict[str, Any]], source: str, version: str) -> bool:
    """在来源数组中记录一次来源确认，按来源折叠为版本区间。

    每个来源仅保留一行 ``{source, first_seen, last_seen}``，再次确认时只
    滚动区间端点——来源行数不随游戏版本数增长（入库数据的硬约束）。
    历史逐版本条目（``{source, version}``）在触碰时就地折叠为区间形式。

    Returns:
        是否发生了改动。
    """

    changed = fold_source_rows(rows)
    for row in rows:
        if row.get("source") == source:
            changed = set_first_seen_if_older(row, version) or changed
            changed = set_last_seen_if_newer(row, version) or changed
            return changed

    rows.append({"source": source, "first_seen": version, "last_seen": version})
    rows.sort(key=lambda row: str(row.get("source") or ""))
    return True


def fold_source_rows(rows: list[dict[str, Any]]) -> bool:
    """把来源数组就地折叠为每来源一行的区间形式。

    兼容历史逐版本条目（``{source, version}``）：同来源多行合并为一行，
    ``first_seen``/``last_seen`` 取所有已见版本的最小/最大值。已是折叠
    形式时不做改动。

    Returns:
        是否发生了改动。
    """

    folded: dict[str, dict[str, Any]] = {}
    for row in rows:
        source = str(row.get("source") or "")
        target = folded.setdefault(source, {"source": source})
        for key in ("version", "first_seen", "last_seen"):
            value = row.get(key)
            if value is None:
                continue
            version = str(value)
            if "first_seen" not in target or version_sort_key(version) < version_sort_key(str(target["first_seen"])):
                target["first_seen"] = version
            if "last_seen" not in target or version_sort_key(version) > version_sort_key(str(target["last_seen"])):
                target["last_seen"] = version

    new_rows = sorted(folded.values(), key=lambda row: str(row.get("source") or ""))
    if new_rows == rows:
        return False

    rows[:] = new_rows
    return True


def set_first_seen_if_older(row: dict[str, Any], version: str) -> bool:
    """仅当版本更早时回拨区间的 first_seen。"""

    current = row.get("first_seen")
    if current is not None and version_sort_key(str(version)) >= version_sort_key(str(current)):
        return False

    row["first_seen"] = version
    return True


def set_last_seen_if_newer(row: dict[str, Any], version: str) -> bool:
    """仅当版本向前推进时更新区间的 last_seen。"""

    current = row.get("last_seen")
    if current is not None and version_sort_key(str(version)) <= version_sort_key(str(current)):
        return False

    row["last_seen"] = version
    return True


def version_sort_key(version: str) -> tuple[int, tuple[int, ...] | str]:
    """返回稳定版本排序键，优先支持 dotted numeric 版本。"""

    parts = version.split(".")
    if parts and all(part.isdigit() for part in parts):
        return (1, tuple(int(part) for part in parts))

    return (0, version)


def text_hash(value: str) -> str:
    """计算文本快照 hash。"""

    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def text_similarity(left: str, right: str) -> float:
    """计算两段文本的确定性相似度。"""

    return SequenceMatcher(None, left, right).ratio()


def write_entity_group(root: Path, rows: dict[str, dict[str, Any]]) -> None:
    """写出一个实体分组目录。"""

    root.mkdir()
    for key, value in sorted(rows.items()):
        parts = key.split("/")
        if len(parts) != (2 if root.name == "skins" else 1):
            raise ValueError(f"无效参考路径：{key}")
        for part in parts:
            checked_alias(part)
        write_yaml(root / f"{key}.yaml", stable_entity(value))


def read_entity_group(root: Path) -> dict[str, dict[str, Any]]:
    """按实体身份读取分组，避免重复实体或异常路径在合并时被悄悄覆盖。"""

    items: dict[str, dict[str, Any]] = {}
    seen: set[str] = set()
    for path in sorted(root.rglob("*.yaml")):
        data = read_yaml(path)
        entity = data.get("entity")
        if (
            data.get("schema_version") != SCHEMA_VERSION
            or not isinstance(entity, dict)
            or entity.get("type") != root.name[:-1]
            or type(entity.get("id")) is not int
            or not isinstance(entity.get("names"), dict)
        ):
            raise ValueError(f"无效参考实体：{path}")
        key = checked_alias(entity["alias"])
        if root.name == "skins":
            key = skin_reference_key(checked_alias(entity["champion_alias"]), checked_alias(entity["skin_token"]))
        file_key = path.relative_to(root).with_suffix("").as_posix().casefold()
        if key.casefold() != file_key or file_key in seen:
            raise ValueError(f"参考实体路径与身份不符或重复：{path}")
        seen.add(file_key)
        items[key] = data
    return items


def stable_entity(data: dict[str, Any]) -> dict[str, Any]:
    """返回稳定排序后的实体数据。"""

    entity = dict(data)
    if "spells" in entity:
        entity["spells"] = sorted(entity["spells"], key=lambda row: str(row.get("slot") or ""))
    if "aliases" in entity:
        entity["aliases"] = sorted(entity["aliases"])
    if "skinlines" in entity:
        entity["skinlines"] = sorted(
            entity["skinlines"],
            key=lambda row: (row.get("id") is None, row.get("id") or 0, str(row.get("alias") or "")),
        )
    return entity


def sort_mapping(value: dict[str, Any]) -> dict[str, Any]:
    """递归排序普通 mapping，降低重复写入 diff。"""

    sorted_value: dict[str, Any] = {}
    for key in sorted(value):
        item = value[key]
        if isinstance(item, dict):
            sorted_value[key] = sort_mapping(item)
        else:
            sorted_value[key] = item
    return sorted_value


def read_yaml(path: Path) -> dict[str, Any]:
    """读取 YAML 文件。"""

    yaml = YAML(typ="safe")
    data = yaml.load(path.read_text(encoding="utf-8"))
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"Reference YAML did not decode to a dict: {path}")
    return data


def write_yaml(path: Path, data: dict[str, Any]) -> None:
    """稳定写出 YAML 文件。"""

    path.parent.mkdir(parents=True, exist_ok=True)
    yaml = YAML()
    yaml.default_flow_style = False
    yaml.allow_unicode = True
    yaml.indent(mapping=2, sequence=4, offset=2)
    output = StringIO()
    yaml.dump(data, output)
    # 连续空格恰逢 YAML 自动换行时会折叠，回读不同则禁用折行。
    if YAML(typ="safe").load(output.getvalue()) != data:
        yaml.width = 2**31 - 1
        output = StringIO()
        yaml.dump(data, output)
        if YAML(typ="safe").load(output.getvalue()) != data:
            raise ValueError(f"YAML 无法无损保存：{path}")
    with path.open("x", encoding="utf-8", newline="\n") as file:
        file.write(output.getvalue())


def current_timestamp() -> str:
    """返回 UTC 更新时间。"""

    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
