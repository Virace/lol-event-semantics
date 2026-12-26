"""从本地参考和明确选定的规则构建可选中文包。无需读取任何游戏或 V1 产物。"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from typing import Any

from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from . import event_plugin


SCHEMA_VERSION = 2


def read_yaml(path: Path) -> dict[str, Any]:
    """独立读取参考与规则，拒绝非映射输入。"""
    data = YAML(typ="safe").load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"需要 YAML 映射：{path.name}")
    return data


def _context(root: Path, actor: str) -> dict[str, Any]:
    """actor 只能来自已核实的常规英雄参考。"""
    doc = read_yaml(root.parent / "knowledge" / "rules" / "contextual" / "champions" / f"{actor}.yaml")
    if doc["scope"] != "champion" or doc["owner"] != actor or not isinstance(doc["aliases"], dict):
        raise ValueError(f"技能别名范围错误 {actor}")
    return doc["aliases"]


def _spell_rule(rules: dict[str, Any], actor: str, key: str, *, prefix: str | None = None) -> dict[str, Any]:
    """只迁移能保留全部限制的人工判断。纯技能别名无法表达事件前缀限制。"""
    rule = rules[key]
    if (
        not isinstance(rule, dict)
        or rule["kind"] != "champion_spell_component"
        or rule["source"] != "manual_contextual_alias"
        or rule["confidence"] != "high"
        or rule["spell"] not in ("p", "q", "w", "e", "r")
        or rule.keys() - {"kind", "source", "confidence", "spell", "component", "label", "note", "asset_kind"}
        or ("asset_kind" in rule and (not prefix or rule["asset_kind"] != prefix))
    ):
        raise ValueError(f"技能组件的来源或适用范围需要复核 {actor}/{key}")
    return rule


def _champions(
    root: Path, reference: Path, aliases: dict[str, list[str]]
) -> tuple[dict[str, str], dict[str, dict[str, str | None]]]:
    """按常规英雄名单收集全名和所有技能来源，局部封锁多解 ID。"""
    files = sorted((reference / "champions").glob("*.yaml"))
    manifest = read_yaml(reference / "manifest.yaml")
    if not files or manifest["schema_version"] != SCHEMA_VERSION or len(files) != manifest["entities"]["champions"]:
        raise ValueError("英雄参考不完整或版本不匹配")
    champions: dict[str, str] = {}
    spells: dict[str, dict[str, str | None]] = {}
    for path in files:
        doc = read_yaml(path)
        entity = doc["entity"]
        if doc["schema_version"] != SCHEMA_VERSION or entity["type"] != "champion" or entity["alias"] != path.stem:
            raise ValueError(f"英雄来源不匹配 {path.name}")
        actor = entity["alias"]
        # 模式实体也能出现在 game_data。只选有 Data Dragon 中文名的常规英雄。
        names = {
            row["value"]
            for row in entity["names"].get("zh_CN", [])
            if any(source["source"] == "data_dragon" for source in row["sources"])
        }
        if not names:
            continue
        if len(names) != 1:
            raise ValueError(f"英雄中文名有歧义 {actor}")
        champions[actor] = names.pop()
        slots: dict[str, set[str]] = defaultdict(set)
        for skill in doc["spells"]:
            slot = skill["slot"]
            if slot not in ("P", "Q", "W", "E", "R"):
                raise ValueError(f"技能槽位无效 {actor}")
            for record in skill["ids"]:
                if not any(source["source"] in ("game_data", "data_dragon") for source in record["sources"]):
                    raise ValueError(f"技能缺少可核实的来源 {actor}")
                slots[record["value"]].add(slot)

        if actor in aliases:
            rules = _context(root, actor)
            for key in aliases[actor]:
                rule = _spell_rule(rules, actor, key)
                if rule["spell"] == "p":
                    raise ValueError(f"被动组件不能用作普通技能别名 {actor}{key}")
                slots[actor + key].add(rule["spell"].upper())

        # 被动也只凭完整 ID 判定，不能把任意一个 P 当作被动。
        spells[actor] = {key: next(iter(values)) if len(values) == 1 else None for key, values in slots.items()}
    if not champions or aliases.keys() - champions.keys():
        raise ValueError("没有常规英雄或技能别名缺少对应英雄")
    return champions, spells


def _spell_components(root: Path, selected: dict[str, Any], champions: dict[str, str]) -> dict[str, Any]:
    """限定前缀、完整拼写和尾部，不把组件注册为不限范围的技能 ID。"""
    result: dict[str, Any] = {}
    for prefix, actors in selected.items():
        result[prefix] = {}
        for actor, entries in actors.items():
            if actor not in champions:
                raise ValueError(f"技能组件缺少对应英雄 {actor}")
            rules = _context(root, actor)
            result[prefix][actor] = {}
            for stem, scope in entries.items():
                key = scope.get("alias", stem)
                head = stem.partition("_")[0].lower()
                if head not in (key.lower(), (actor + key).lower()) or scope.keys() - {"alias", "tails", "variants"}:
                    raise ValueError(f"技能组件拼写或范围需要复核 {actor}/{stem}")
                rule = _spell_rule(rules, actor, key, prefix=prefix)
                result[prefix][actor][stem] = {
                    "slot": rule["spell"].upper(),
                    "key": rule["component"],
                    "label": rule["label"],
                    "tails": scope["tails"],
                }
                if "variants" in scope:
                    result[prefix][actor][stem]["variants"] = scope["variants"]
    return result


def _terms(
    spec: dict[str, Any], labels: dict[str, Any], phases: dict[str, Any], words: dict[str, str]
) -> dict[str, str]:
    """同一拼写在不同动作下使用各自的词条，保留效果和声音两种生命周期。"""
    phase_keys = (
        "attack_cast",
        "hit",
        "missile_launch",
        "missile_cast",
        "land",
        "detonate",
        "charge",
        "fullcharge",
        "miss",
        "return",
        "reset",
        "audio_start",
        "audio_end",
        "loop",
        "leadin",
        "leadout",
        "windup",
        "winddown",
        "in",
        "out",
    )
    return {
        **spec["terms"],
        **{key: labels["phase"][key]["zh_CN"] for key in phase_keys},
        **{
            phases[token]["key"]: phases[token]["name"]
            for token in ("OnCast", "OnBuffActivate", "OnBuffDeactivate", "OnBuffCast", "OnHitLocation")
        },
        **{key: labels["action"][key.removesuffix("_action")]["zh_CN"] for key in spec["sound_actions"]},
        **{
            key.lower(): labels["counterpart"][key]
            for key in ("Ally", "Enemy", "Self", "Champion", "Minion", "General")
        },
        **{
            key.lower(): words[key]
            for key in ("Attack", "Kill", "Move", "Passive", "Shield", "Ping", "Launch", "Tower")
        },
        **{
            key: labels["voice_qualifier"][key.replace("_", "")]["zh_CN"]
            for key in ("on_my_way", "assist_me", "danger")
        },
        **{
            key.lower() + "_kill": labels["announcer"]["event"][key + "Kill"]
            for key in ("Double", "Triple", "Quadra", "Penta")
        },
    }


def _targets(spec: dict[str, Any], labels: dict[str, Any]) -> dict[str, dict[str, str]]:
    """仅接受选定的非英雄词条，不从整张展示词表反推对象身份。"""
    targets: dict[str, dict[str, str]] = {}
    for kind, names in spec["targets"].items():
        for name in names:
            token = name.replace(" ", "")
            if token in targets:
                raise ValueError(f"对象拼写有歧义 {token}")
            targets[token] = {"kind": kind, "label": labels["counterpart"][name]}
    for alias, token in spec["target_aliases"].items():
        if alias in targets:
            raise ValueError(f"对象别名有歧义 {alias}")
        targets[alias] = targets[token]
    return targets


def _assemble(root: Path, reference: Path) -> dict[str, Any]:
    """从已选择的词表构造独立包，拒绝会发生静默覆盖的拼写。"""
    spec = read_yaml(root / "data" / "event-plugin.yaml")
    phases = read_yaml(root.parent / "knowledge" / "rules" / "phases.yaml")["phases"]
    labels = read_yaml(root.parent / "knowledge" / "rules" / "display_labels.yaml")
    words = read_yaml(root.parent / "knowledge" / "rules" / "normalization.yaml")["word_labels"]
    champions, spells = _champions(root, reference, spec["spell_aliases"])
    shared = {token: phases[token]["key"] for token in spec["tails"]}
    spell_tails = dict(spec["spell_tails"])
    for token in (*spec["tails"], *spec["spell_phases"]):
        if token in spell_tails:
            raise ValueError(f"技能尾部拼写重复 {token}")
        spell_tails[token] = {"phase": phases[token]["key"]}
    for token, variants in spec["numbered_phases"].items():
        for number in variants:
            if token + number in spell_tails:
                raise ValueError(f"技能尾部拼写重复 {token}{number}")
            spell_tails[token + number] = {**spell_tails[token], "phase_variant": number}
    actions = {}
    for action, tokens in spec["sound_actions"].items():
        for token in tokens:
            if token in actions:
                raise ValueError(f"动作音效拼写重复 {token}")
            actions[token] = action
    return {
        "format": event_plugin.FORMAT,
        "locale": "zh_CN",
        "champions": champions,
        "spells": spells,
        "spell_components": _spell_components(root, spec["spell_components"], champions),
        "attack_forms": spec["attack_forms"],
        "attack_tails": {
            token: {"phase": "attack_cast" if phase == "cast" else phase} for token, phase in shared.items()
        },
        "spell_tails": spell_tails,
        "spell_variants": spec["spell_variants"],
        "components": spec["components"],
        "sound_actions": actions,
        "sound_tails": spec["sound_tails"],
        "voices": spec["voices"],
        "interactions": spec["interactions"],
        "dialogue": spec["dialogue"],
        "targets": _targets(spec, labels),
        "terms": _terms(spec, labels, phases, words),
    }


def build_data(root: Path) -> bytes:
    """生成确定性 UTF-8 字节，并使用独立读取器检查整个包。

    Args:
        root: 与 knowledge 并列的 enhancement 工程根目录。

    Returns:
        可直接分发的中文包内容。

    Raises:
        OSError: 输入文件不可读。
        ValueError: 资料结构、来源或数据包不符合约定。
    """
    return _checked_package(root)[0]


def _checked_package(root: Path, reference: Path | None = None) -> tuple[bytes, event_plugin.EventPlugin]:
    """从同一份字节取得内容和修订，避免重复解析数据包。"""
    try:
        pack = _assemble(root, reference or root.parent / "knowledge/reference")
        data = json.dumps(pack, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode(
            "utf-8"
        )
        return data, event_plugin.EventPlugin(data)
    except (KeyError, TypeError, AttributeError, YAMLError) as exc:
        raise ValueError("请核对英雄参考、阶段、显示词表和插件选词") from exc


def _replace(path: Path, payload: bytes) -> None:
    """写完并关闭文件后才替换，避免并发构建共用同一份临时内容。"""
    stream = NamedTemporaryFile(dir=path.parent, delete=False)
    pending = Path(stream.name)
    try:
        with stream:
            stream.write(payload)
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)


def _archive(output: Path, data: bytes, plugin: event_plugin.EventPlugin) -> bytes:
    """先将完整数据与清单存到按摘要命名的独立目录，已存修订只读复核。"""
    manifest = (json.dumps(plugin.manifest(), ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    directory = output / "revisions" / plugin.revision.removeprefix("sha256:")
    files = {"zh_CN.json": data, "zh_CN.manifest.json": manifest}
    if directory.exists():
        if any((directory / name).read_bytes() != payload for name, payload in files.items()):
            raise ValueError("存档中的增强修订与本次内容不符，请检查已存文件")
    else:
        directory.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=directory.parent) as temporary:
            stage = Path(temporary) / "package"
            stage.mkdir()
            for name, payload in files.items():
                (stage / name).write_bytes(payload)
            stage.rename(directory)
    return manifest


def _write_plugin(output: Path, data: bytes, plugin: event_plugin.EventPlugin) -> Path:
    """普通构建与试构建使用同一份读取器和修订格式。"""
    reader = Path(event_plugin.__file__)
    output.mkdir(parents=True, exist_ok=True)
    manifest = _archive(output, data, plugin)
    # 旧调用方仍可直接读取原路径。需要核对版本的调用方最后才会看到新清单。
    _replace(output / reader.name, reader.read_bytes())
    _replace(output / "zh_CN.json", data)
    _replace(output / "zh_CN.manifest.json", manifest)
    return output / "zh_CN.json"


def build_plugin(root: Path) -> Path:
    """保留独立修订，在校验后更新 dist/plugin 的读取器、数据与清单。

    Args:
        root: enhancement 工程根目录。

    Returns:
        已生成的中文包文件路径。
    """
    return _write_plugin(root.parent / "dist/plugin", *_checked_package(root))


def preview_plugin(root: Path, reference: Path, output: Path) -> Path:
    """用参考候选试构建，禁止写入源目录、当前插件或已保留的试构建。"""
    if output.exists() or output.is_symlink():
        raise ValueError("试构建须指定新的输出目录")
    output = output.resolve()
    inputs = (reference, root, root.parent / "knowledge", root.parent / "dist/plugin")
    if any(output.is_relative_to(path.resolve()) for path in inputs):
        raise ValueError("请在源码、参考和当前插件目录之外试构建")
    data, plugin = _checked_package(root, reference)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temporary:
        stage = Path(temporary) / "preview"
        _write_plugin(stage, data, plugin)
        stage.rename(output)
    return output / "zh_CN.json"
