"""从经核对的 GAME、Data Dragon 和可选昵称来源累积参考资料。"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .data_dragon_source import read_champion_detail, read_champion_summary
from .game_data_source import GameDataSnapshot
from .reference_collection import (
    ReferenceCollection,
    ReferenceEntityInput,
    ReferenceItemInput,
    ReferenceMapInput,
    ReferenceSkinInput,
    ReferenceSpellInput,
    TextSnapshotInput,
    canonical_key,
    load_reference_collection,
    read_yaml,
)
from .reference_source import SUPPORTED_LANGUAGES, assert_main_versions_match, checked_alias, main_version, parse_int
from .tencent_hero_list_source import TENCENT_SOURCE, load_hero_list, parse_hero_entries

OVERRIDE_SOURCE = "override"
OVERRIDE_NICKNAMES_FILE = "champion_nicknames.yaml"
SPELL_SLOTS = ("Q", "W", "E", "R")

type Row = dict[str, Any]
type Localized = dict[str, Row]


def import_local_reference(
    reference_root: Path | str,
    game_data_root: Path | str,
    data_dragon_root: Path | str,
    game_version: str,
    data_dragon_version: str,
    languages: tuple[str, ...] = SUPPORTED_LANGUAGES,
    hero_list_root: Path | str | None = None,
    overrides_root: Path | str | None = None,
) -> ReferenceCollection:
    """仅在内存中更新累计合集，所有来源校验通过后由调用方发布新候选。"""

    assert_main_versions_match(game_version, data_dragon_version)
    if "en_US" not in languages or not set(languages).issubset(SUPPORTED_LANGUAGES):
        raise ValueError("参考语言必须包括 en_US，可同时选择 zh_CN")
    snapshot = GameDataSnapshot.open(Path(game_data_root), game_version)
    dragon = Path(data_dragon_root)
    summaries = {language: read_champion_summary(dragon, data_dragon_version, language) for language in languages}
    collection = load_reference_collection(reference_root)
    # 仅导入英文时，已有中文记录和语言声明也要保留。
    if not Path(reference_root).exists():
        collection.languages = languages
    else:
        collection.languages = tuple(dict.fromkeys((*collection.languages, *languages)))
    collection.set_source_version(
        "game_data",
        main_version=main_version(snapshot.version),
        lcu_manifest_id=snapshot.lcu_manifest_id,
        metadata_sha256=snapshot.metadata_sha256,
    )
    collection.set_source_version("data_dragon", version=data_dragon_version)
    import_game_data(collection, snapshot, languages)
    import_data_dragon(collection, dragon, data_dragon_version, summaries)
    if hero_list_root is not None:
        import_hero_list(collection, hero_list_root, languages=languages)
    if overrides_root is not None:
        import_nickname_overrides(collection, overrides_root, languages=languages)
    return collection


def _text(row: Row, key: str) -> str:
    value = row.get(key)
    return value.strip() if isinstance(value, str) else ""


def _names(rows: Localized) -> dict[str, str]:
    return {language: name for language, row in rows.items() if (name := _text(row, "name"))}


def _catalog(snapshot: GameDataSnapshot, languages: tuple[str, ...], name: str) -> dict[int, Localized]:
    """英文目录确定实体范围，按数字 ID 关联其它语言，缺失译名留空。"""

    result: dict[int, Localized] = {}
    for language in languages:
        optional = language != "en_US" or name in ("items.json", "skinlines.json")
        rows = snapshot.read(language, name, optional=optional)
        if rows is None and optional:
            continue
        if not isinstance(rows, list) or not rows:
            raise ValueError(f"GAME 目录应为非空数组：{language}/{name}")
        for row in rows:
            if not isinstance(row, dict) or (key := parse_int(row.get("id"))) is None:
                raise ValueError(f"GAME 目录缺少有效 ID：{language}/{name}")
            group = result.setdefault(key, {})
            if language in group:
                raise ValueError(f"GAME 目录 ID 重复：{language}/{name}，{key}")
            group[language] = row
    return {key: group for key, group in result.items() if "en_US" in group}


def import_game_data(collection: ReferenceCollection, snapshot: GameDataSnapshot, languages: tuple[str, ...]) -> None:
    """合并本轮 GAME 目录，允许 Data Dragon 补充缺失的中文和英雄详情。"""

    version = snapshot.version
    for key, rows in _catalog(snapshot, languages, "maps.json").items():
        alias = _text(rows["en_US"], "mapStringId") or f"Map{key}"
        collection.merge_map(ReferenceMapInput(key, alias, _names(rows), "game_data", version))
    for key, rows in _catalog(snapshot, languages, "skinlines.json").items():
        if _text(rows["en_US"], "name"):
            collection.merge_skinline(ReferenceEntityInput(key, f"Skinline{key}", _names(rows), "game_data", version))
    for key, rows in _catalog(snapshot, languages, "items.json").items():
        if names := _names(rows):
            collection.merge_item(ReferenceItemInput(key, names, "game_data", version))

    for key, summaries in _catalog(snapshot, languages, "champion-summary.json").items():
        alias = checked_alias(summaries["en_US"]["alias"])
        details = {}
        for language, row in summaries.items():
            if _text(row, "alias").casefold() != alias.casefold():
                raise ValueError(f"GAME 语言间英雄代号冲突：{alias}，{language}")
            if key < 0:
                continue
            detail = snapshot.read(language, f"champions/{key}.json", optional=True)
            if detail is None:
                continue
            if (
                not isinstance(detail, dict)
                or parse_int(detail.get("id")) != key
                or _text(detail, "alias").casefold() != alias.casefold()
            ):
                raise ValueError(f"GAME 英雄详情与摘要不一致：{alias}，{language}")
            details[language] = detail
        _import_champion(collection, key, alias, summaries, details, "game_data", version)


def import_data_dragon(
    collection: ReferenceCollection, root: Path, version: str, summaries: dict[str, dict[str, Any]]
) -> None:
    """按英雄代号选择详情，并核验跨语言的 ID。"""

    for alias, default in sorted(summaries["en_US"].items()):
        key = parse_int(default.get("key"))
        if key is None:
            raise ValueError(f"Data Dragon 摘要缺少英雄 ID：{alias}")
        rows = {}
        details = {}
        for language, summary in summaries.items():
            row = summary.get(alias)
            detail = read_champion_detail(root, version, language, alias)
            if not row or parse_int(row.get("key")) != key or parse_int(detail.get("key")) != key:
                raise ValueError(f"Data Dragon 英雄详情与摘要不一致：{alias}，{language}")
            rows[language] = row
            details[language] = detail
        _import_champion(collection, key, alias, rows, details, "data_dragon", version)


def _import_champion(
    collection: ReferenceCollection,
    key: int,
    alias: str,
    summaries: Localized,
    details: Localized,
    source: str,
    version: str,
) -> None:
    """中英文的 name 含义不同，GAME 中文摘要的本名实际存放在 description。"""

    names = {"en_US": _text(summaries["en_US"], "name") or alias}
    zh = summaries.get("zh_CN", {})
    name = _text(zh, "title")
    if source == "game_data":
        name = name or _text(zh, "description") or _text(details.get("zh_CN", {}), "title")
    if name:
        names["zh_CN"] = name
    title = {"zh_CN": _text(zh, "name")} if _text(zh, "name") else None
    collection.merge_champion(ReferenceEntityInput(key, alias, names, source, version, title))
    if "en_US" not in details:
        return
    _import_skins(collection, key, alias, details, source, version)
    for index, slot in enumerate(("P", *SPELL_SLOTS)):
        spells = {}
        for language, detail in details.items():
            if slot == "P":
                spell = detail.get("passive")
            else:
                rows = detail.get("spells") or []
                spell = rows[index - 1] if len(rows) >= index else None
            if not isinstance(spell, dict):
                continue
            if slot != "P" and _text(spell, "spellKey") and _text(spell, "spellKey").upper() != slot:
                raise ValueError(f"技能槽位冲突：{alias}，{language}，{slot}")
            spells[language] = spell
        if "en_US" not in spells:
            continue
        spell_id = f"{alias}Passive" if slot == "P" else f"{alias}{slot}"
        if source == "data_dragon" and slot != "P":
            spell_id = _text(spells["en_US"], "id") or spell_id
        collection.merge_spell(alias, ReferenceSpellInput(slot, spell_id, _names(spells), source, version))
        for language, spell in spells.items():
            description = spell.get("description")
            if isinstance(description, str) and description:
                collection.merge_description(alias, slot, TextSnapshotInput(language, description, source, version))


def _skin_rows(detail: Row) -> Iterator[Row]:
    """任务皮肤的首阶可能重复父皮肤，后续独立 ID 则单独收录。"""

    for skin in detail.get("skins") or []:
        yield skin
        for tier in (skin.get("questSkinInfo") or {}).get("tiers") or []:
            if parse_int(tier.get("id")) != parse_int(skin.get("id")):
                yield tier


def _import_skins(
    collection: ReferenceCollection, key: int, alias: str, details: Localized, source: str, version: str
) -> None:
    """具体皮肤以英雄 ID 和编号配对，跳过基础皮肤，保留系列来源。"""

    skins: dict[int, Localized] = {}
    for language, detail in details.items():
        for skin in _skin_rows(detail):
            skin_id = parse_int(skin.get("id"))
            if skin_id is None:
                raise ValueError(f"皮肤缺少 ID：{alias}，{language}")
            owner, number = divmod(skin_id, 1000)
            if owner != key or ("num" in skin and parse_int(skin["num"]) != number):
                raise ValueError(f"皮肤 ID 与英雄或编号冲突：{alias}，{skin_id}")
            if number == 0 or skin.get("isBase") is True:
                continue
            localized = skins.setdefault(number, {})
            if language in localized:
                raise ValueError(f"重复皮肤编号：{alias}，{language}，{number}")
            localized[language] = skin
    for number, rows in skins.items():
        if "en_US" not in rows:
            continue
        token = f"Skin{number:02d}"
        lines = [
            {"id": line_id}
            for line in rows["en_US"].get("skinLines") or []
            if isinstance(line, dict) and (line_id := parse_int(line.get("id"))) is not None
        ]
        collection.merge_skin(
            ReferenceSkinInput(
                alias, key, number, token, key * 1000 + number, f"{alias}{token}", _names(rows), lines, source, version
            )
        )


def import_hero_list(
    collection: ReferenceCollection,
    hero_list_root: Path | str,
    *,
    languages: tuple[str, ...] = SUPPORTED_LANGUAGES,
) -> None:
    """把腾讯 hero_list 名称体系并入已存在英雄。

    按 ``heroId`` → ``entity.id`` join，绕开 alias 大小写漂移；hero_list 中存在
    但 reference 未收录的英雄直接跳过，不创建新实体。
    """

    if "zh_CN" not in languages:
        return

    entries = parse_hero_entries(load_hero_list(Path(hero_list_root) / "hero_list.json"))
    if not entries:
        raise ValueError("腾讯英雄列表为空")
    if game_version := collection.source_versions.get("game_data", {}).get("main_version"):
        assert_main_versions_match(game_version, entries[0].version, "腾讯 hero_list")

    alias_by_id = champion_alias_by_id(collection)
    collection.set_source_version(TENCENT_SOURCE, version=entries[0].version)

    for entry in entries:
        alias_key = alias_by_id.get(entry.hero_id)
        if alias_key is None:
            continue
        if entry.alias and entry.alias.casefold() != alias_key.casefold():
            raise ValueError(f"腾讯英雄 ID 和代号不一致：{entry.hero_id}，{entry.alias} / {alias_key}")

        collection.merge_champion(
            ReferenceEntityInput(
                id=entry.hero_id,
                alias=alias_key,
                names={"zh_CN": entry.common_name} if entry.common_name else {},
                title={"zh_CN": entry.title} if entry.title else None,
                nicknames={"zh_CN": list(entry.nicknames)} if entry.nicknames else None,
                search_alias={"zh_CN": list(entry.search_alias)} if entry.search_alias else None,
                source=TENCENT_SOURCE,
                version=entry.version,
            )
        )


def import_nickname_overrides(
    collection: ReferenceCollection,
    overrides_root: Path | str,
    *,
    languages: tuple[str, ...] = SUPPORTED_LANGUAGES,
) -> None:
    """把人工俗称兜底并入已存在英雄。

    用于补 hero_list keywords 缺失的常用俗称（如 Irelia 刀妹）。按 alias 大小写
    不敏感匹配已存在英雄；reference 中不存在的 alias 直接跳过，不创建新实体。
    """

    path = Path(overrides_root) / OVERRIDE_NICKNAMES_FILE
    payload = read_yaml(path)
    nicknames_by_alias = payload.get("nicknames")
    if not isinstance(nicknames_by_alias, dict):
        raise ValueError(f"无效人工昵称表：{path}")

    version = str(payload.get("version") or "curated")
    applied = 0
    for alias, by_language in sorted(nicknames_by_alias.items()):
        alias_key = canonical_key(collection.champions, str(alias))
        if alias_key is None or not isinstance(by_language, dict):
            continue

        nicknames = {
            language: [value.strip() for value in values if isinstance(value, str) and value.strip()]
            for language, values in by_language.items()
            if language in languages and isinstance(values, list)
        }
        if not any(nicknames.values()):
            continue

        collection.merge_champion(
            ReferenceEntityInput(
                id=collection.champions[alias_key]["entity"]["id"],
                alias=alias_key,
                names={},
                nicknames=nicknames,
                source=OVERRIDE_SOURCE,
                version=version,
            )
        )
        applied += 1

    if applied:
        collection.set_source_version(OVERRIDE_SOURCE, version=version)


def champion_alias_by_id(collection: ReferenceCollection) -> dict[int, str]:
    """构建 entity.id → reference alias key 映射。"""

    mapping: dict[int, str] = {}
    for alias_key, champion in collection.champions.items():
        entity = champion.get("entity")
        if isinstance(entity, dict) and isinstance(entity.get("id"), int):
            mapping[entity["id"]] = alias_key
    return mapping
