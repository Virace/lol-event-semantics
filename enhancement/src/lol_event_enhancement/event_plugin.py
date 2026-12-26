"""离线解释一条英雄音频事件。可单独复制给宿主，只使用 Python 标准库。"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from types import MappingProxyType
from typing import NamedTuple, Never, NotRequired, TypedDict

FORMAT = "lol-event-labels/3"
_REVISION_FORMAT = "lol-event-revision/1"
_V2 = "lol-event-labels/2"
_LEGACY = "lol-event-labels/1"
_BASE_FIELDS = {"format", "locale", "champions", "spells", "attack_tails", "spell_tails", "terms"}
_FIELDS = _BASE_FIELDS | {
    "attack_forms",
    "components",
    "spell_variants",
    "sound_actions",
    "sound_tails",
    "voices",
    "interactions",
    "targets",
    "dialogue",
}
_BASE_TERMS = {
    "basic_attack",
    "crit_attack",
    "first_encounter",
    "attack_cast",
    "cast",
    "hit",
    "missile_launch",
    "enemy",
    "ally",
}
_SIDES = {"ally", "enemy"}
_NUMBERS = set("123456789")
_ATTACK_CONDITIONS = {"tower", "ranged", "passive", "passive_melee", "passive_melee_minion", "passive_minion"}
_ATTACK_PHASES = {"attack_cast", "hit", "missile_launch", "missile_cast"}
_SPELL_PHASES = {
    "cast",
    "hit",
    "missile_launch",
    "missile_cast",
    "buff_activate",
    "buff_deactivate",
    "buff_cast",
    "hit_location",
    "land",
    "detonate",
    "charge",
    "fullcharge",
    "miss",
    "return",
    "reset",
    "loop",
}
_SPELL_CONDITIONS = {"self", "other", "champion", "minion"}
_ATTACK_COMPONENTS = {"attack", "basic_attack", "crit_attack", "passive_attack"}
_MISSILES = {"missile", "return_missile", "left_missile", "right_missile"}
_COMPONENTS = (
    _ATTACK_COMPONENTS
    | _MISSILES
    | {
        "shield",
        "mark",
        "dash",
        "heal",
        "recast",
        "recast_missile",
    }
)
_SEGMENTS = {"loop", "leadin", "leadout", "windup", "winddown", "in", "out"}
_AUDIO_PHASES = {"audio_start", "audio_end"} | _SEGMENTS
_SOUNDS = {"recall", "dance", "joke", "taunt", "laugh", "death", "respawn", "idle", "homeguard", "winddown_action"}
_INTERACTIONS = {
    "attack",
    "first_encounter",
    "kill",
    "assist",
    "taunt",
    "joke",
    "taunt_response",
    "joke_response",
    "move",
}
_VOICES = _INTERACTIONS | {"death", "dance", "laugh", "recall", "respawn", "ping"}
_MOVE = {"first_move", "long_move"}
_KILLS = {"first_kill", "double_kill", "triple_kill", "quadra_kill", "penta_kill"}
_PINGS = {"on_my_way", "assist_me", "danger", "enemy_missing"}
_TERMS = (
    _BASE_TERMS
    | _ATTACK_PHASES
    | _ATTACK_CONDITIONS
    | _SPELL_PHASES
    | _SPELL_CONDITIONS
    | _COMPONENTS
    | _AUDIO_PHASES
    | _SOUNDS
    | _VOICES
    | _MOVE
    | _KILLS
    | _PINGS
    | {"passive", "launch", "general", "dialogue", "near", "far", "take"}
)
_ALIAS = re.compile(r"[A-Za-z][A-Za-z0-9]*")
_SPELL_ID = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)*")
_COMPONENT_KEY = re.compile(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*")
_TAIL = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z][A-Za-z0-9]*)?")
_ATTACK = re.compile(r"([A-Za-z]+)([1-9][0-9]*)?")
_SKIN = re.compile(r"Skin[0-9]+")
_IDLE = re.compile(r"Idle([0-9]+)")
_DIALOGUE = re.compile(
    r"Chat3D(?P<partner>[A-Za-z][A-Za-z0-9]*?)(?P<distance>Near|Far)_(?P<cue>[A-Za-z][A-Za-z0-9]*[A-Za-z])"
    r"(?:(?P<cue_id>0[1-9]|[1-9][0-9])_Chat(?P<chat_id>[1-9][0-9]*)(?:_(?P<take>0[1-9]|[1-9][0-9]))?)?"
)


class Dialogue(TypedDict):
    """对话搭档、远近和原始编号。编号不代表说话顺序。"""

    partner: str
    distance: str
    cue: str
    cue_id: NotRequired[str]
    chat_id: NotRequired[str]
    take: NotRequired[str]


class Description(TypedDict):
    """单条事件的附加说明，未确认或不适用的字段省略。"""

    raw_event_name: str
    actor: str
    action: str
    parts: list[str]
    skin_token: NotRequired[str]
    variant: NotRequired[str]
    slot: NotRequired[str]
    spell_variant: NotRequired[str]
    phase: NotRequired[str]
    phase_variant: NotRequired[str]
    side: NotRequired[str]
    component: NotRequired[str]
    condition: NotRequired[str]
    segment: NotRequired[str]
    dimension: NotRequired[str]
    target: NotRequired[dict[str, str]]
    dialogue: NotRequired[Dialogue]


class _Tail(NamedTuple):
    """完整尾部所能证明的阶段和附加条件。"""

    phase: str
    side: str | None = None
    condition: str | None = None
    segment: str | None = None
    dimension: str | None = None
    phase_variant: str = ""


class _Target(NamedTuple):
    """名字中的一个完整对象，不代表媒体归属。"""

    kind: str
    alias: str
    label: str


class _Component(NamedTuple):
    """拼在技能 ID 右侧的组件，可以限定到单个英雄和技能。"""

    suffix: str
    key: str
    phases: frozenset[str]
    actor: str | None
    spell: str | None
    variants: frozenset[str]


class _Interaction(NamedTuple):
    """必须紧跟一个已知对象的语音前缀。"""

    prefix: str
    action: str
    targets: frozenset[str]
    side: str | None = None


class _Conflict(Exception):
    """一条完整读法有明确反证，其余读法也不能重新命中。"""


class _Match(NamedTuple):
    """先比较全部角色，得到唯一结果后再生成中文。"""

    action: str
    skin: str
    slot: str = ""
    variant: str = ""
    component: str = ""
    component_label: str = ""
    phase: str = ""
    side: str | None = None
    condition: str | None = None
    segment: str | None = None
    target: _Target | None = None
    dimension: str | None = None
    spell_variant: str = ""
    phase_variant: str = ""
    dialogue: Dialogue | None = None


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """在 JSON 解码时阻止后一个键覆盖已有证据。"""
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("数据包中有重复字段")
    return result


def _reject_constant(token: str) -> Never:
    """拒绝解码器默认接受的 NaN 和正负 Infinity，避免把坏行当作有效事件。"""
    raise ValueError(f"JSON 不接受 {token}")


def _decode(data: bytes, field: str, *, allow_bom: bool = False) -> dict[str, object]:
    """按同一套规则解析数据包和逐行请求，只有首行请求可携带 BOM。"""
    text = data.decode("utf-8-sig" if allow_bom else "utf-8")
    return _table(json.loads(text, object_pairs_hook=_unique, parse_constant=_reject_constant), field)


def _table(value: object, field: str) -> dict[str, object]:
    """取出必须是 JSON 对象的表。"""
    if not isinstance(value, dict):
        raise ValueError(f"{field} 必须是对象")
    return value


def _label(value: object) -> str:
    """拒绝空标签、不可显示的控制字符和无效 Unicode。"""
    if not isinstance(value, str) or not value.strip() or not value.isprintable():
        raise ValueError("显示词条必须是非空的单行文本")
    return value


def _aliases(value: object, field: str) -> dict[str, object]:
    """在忽略 ASCII 大小写之前检查英雄内部名是否唯一。"""
    table = _table(value, field)
    if any(not _ALIAS.fullmatch(key) for key in table) or len({key.lower() for key in table}) != len(table):
        raise ValueError(f"{field} 的英雄内部名无效或有歧义")
    return table


def _spells(value: object, *, legacy: bool) -> Mapping[str, Mapping[str, str | None]]:
    """以英雄限定 ID，保留显式冲突，禁止只凭一个字母判定技能。"""
    groups: dict[str, Mapping[str, str | None]] = {}
    for actor, values in _aliases(value, "spells").items():
        slots: dict[str, str | None] = {}
        for key, slot in _table(values, "spells").items():
            if len(key) < 2 or not _SPELL_ID.fullmatch(key):
                raise ValueError("技能 ID 必须是完整标识")
            if slot is not None and (
                not isinstance(slot, str) or slot not in ("P", "Q", "W", "E", "R") or (legacy and slot == "P")
            ):
                raise ValueError("技能槽位无效")
            slots[key] = slot
        groups[actor.lower()] = MappingProxyType(slots)
    return MappingProxyType(groups)


def _choice(value: object, allowed: set[str], field: str) -> str:
    """检查封闭词表中的单个键，拒绝未知角色和空值。"""
    if not isinstance(value, str) or value not in allowed:
        raise ValueError(f"{field} 的取值无效")
    return value


def _choices(value: object, allowed: set[str], field: str) -> frozenset[str]:
    """校验并冻结一组适用范围。"""
    if not isinstance(value, list) or not value:
        raise ValueError(f"{field} 需要非空列表")
    keys = frozenset(_choice(key, allowed, field) for key in value)
    if len(keys) != len(value):
        raise ValueError(f"{field} 有重复项")
    return keys


def _dimension(row: dict[str, object], token: str) -> str | None:
    """只保留原词中有明确拼写且需要显示的维度，不推断真实播放方式。"""
    if "dimension" not in row:
        return None
    dimension = _choice(row["dimension"], {"2D", "3D"}, "维度")
    if dimension not in token:
        raise ValueError("维度与原词不符")
    return dimension


def _tails(value: object, kind: str, *, legacy: bool = False) -> Mapping[str, _Tail]:
    """按攻击、技能或动作音效分别检查阶段，不允许把条件用于其他角色。"""
    phases = {"attack": _ATTACK_PHASES, "spell": _SPELL_PHASES, "sound": _AUDIO_PHASES}[kind]
    if legacy:
        phases = phases & _BASE_TERMS
    pattern = _ALIAS if legacy or kind == "attack" else _TAIL
    result: dict[str, _Tail] = {}
    for key, row in _table(value, kind + "_tails").items():
        tail = _table(row, "尾部")
        phase = _choice(tail.get("phase"), phases, "动作阶段")
        fields = {"phase", "side", "condition", "segment", "dimension", "phase_variant"}
        if not pattern.fullmatch(key) or tail.keys() - fields:
            raise ValueError("尾部拼写或字段无效")
        side = _choice(tail["side"], _SIDES, "阵营") if "side" in tail else None
        condition = _choice(tail["condition"], _SPELL_CONDITIONS, "条件") if "condition" in tail else None
        segment = _choice(tail["segment"], _SEGMENTS, "音效分段") if "segment" in tail else None
        if ((side or condition) and kind != "spell") or (condition and (legacy or side)):
            raise ValueError("尾部条件与动作不符")
        if segment and phase not in {"audio_start", "audio_end"}:
            raise ValueError("仅动作音效起止可以同时指定分段")
        dimension = _dimension(tail, key)
        if dimension and (legacy or kind != "spell"):
            raise ValueError("只有格式 2 技能尾部可以标注维度")
        variant = ""
        if "phase_variant" in tail:
            variant = _choice(tail["phase_variant"], _NUMBERS, "阶段编号")
            if legacy or kind != "spell" or not key.endswith(variant) or key[-2].isdigit():
                raise ValueError("阶段编号与技能尾部不符")
        result[key] = _Tail(phase, side, condition, segment, dimension, variant)
    return MappingProxyType(result)


def _attack_forms(value: object) -> Mapping[str, _Match]:
    """仅接受完整攻击词，额外条件不能转变为技能槽位。"""
    result = {}
    for token, raw in _table(value, "attack_forms").items():
        row = _table(raw, "攻击")
        if not token.isascii() or not token.isalpha() or row.keys() - {"action", "condition"}:
            raise ValueError("攻击拼写或字段无效")
        action = _choice(row.get("action"), {"attack", "basic_attack", "crit_attack"}, "攻击动作")
        condition = _choice(row["condition"], _ATTACK_CONDITIONS, "攻击条件") if "condition" in row else None
        result[token] = _Match(action, "", condition=condition)
    return MappingProxyType(result)


def _components(value: object, spells: Mapping[str, Mapping[str, str | None]]) -> tuple[_Component, ...]:
    """核对组件后缀的适用阶段和可选的英雄、完整技能 ID 限定。"""
    result = []
    for suffix, raw in _table(value, "components").items():
        row = _table(raw, "技能组件")
        if not suffix.isascii() or not suffix.isalpha() or row.keys() - {"key", "phases", "actor", "spell", "variants"}:
            raise ValueError("技能组件拼写或字段无效")
        key = _choice(row.get("key"), _COMPONENTS, "技能组件")
        phases = _choices(row.get("phases"), _SPELL_PHASES, "组件阶段")
        actor = spell = None
        if "actor" in row or "spell" in row:
            actor = _label(row.get("actor")).lower()
            spell = _label(row.get("spell"))
            if spell not in spells.get(actor, {}):
                raise ValueError("组件缺少对应的英雄技能")
        variants = _choices(row["variants"], _NUMBERS, "飞弹编号") if "variants" in row else frozenset[str]()
        if variants and key not in _MISSILES:
            raise ValueError("只有飞弹组件可以另列编号")
        result.append(_Component(suffix, key, phases, actor, spell, variants))
    return tuple(result)


def _spell(
    slot: str | None,
    skin: str,
    tail: _Tail,
    target: _Target | None = None,
    component: str = "",
    variant: str = "",
) -> _Match:
    """攻击组件的施放阶段称为出手，保留技能本身的槽位。"""
    if slot is None:
        raise _Conflict
    phase = "attack_cast" if component in _ATTACK_COMPONENTS and tail.phase == "cast" else tail.phase
    return _Match(
        "spell",
        skin,
        slot=slot,
        variant=variant,
        component=component,
        phase=phase,
        phase_variant=tail.phase_variant,
        side=tail.side,
        condition=tail.condition,
        target=target,
        dimension=tail.dimension,
    )


def _component_forms(
    stem: str, row: dict[str, object], slots: Mapping[str, str | None], phases: Mapping[str, _Tail]
) -> Iterator[tuple[str, _Match | None]]:
    """展开有限的拼写。组件编号与循环、引爆等阶段编号分别来自原词和尾部。"""
    if not _SPELL_ID.fullmatch(stem) or row.keys() - {"slot", "key", "label", "tails", "variants"}:
        raise ValueError("专属组件拼写或字段无效")
    slot = _choice(row.get("slot"), {"P", "Q", "W", "E", "R"}, "专属组件槽位")
    key = _label(row.get("key"))
    label = _label(row.get("label"))
    if (
        slot not in slots.values()
        or (len(stem) == 1 and stem != slot)
        or not _COMPONENT_KEY.fullmatch(key)
        or key in _COMPONENTS
    ):
        raise ValueError("专属组件的英雄槽位或标识无效")
    variants = _choices(row.get("variants", [""]), _NUMBERS | {""}, "组件编号")
    tails = _choices(row.get("tails"), set(phases) | {"0" + n for n in _NUMBERS}, "组件尾部")
    for token in tails:
        if token in phases:
            match = _spell(slot, "", phases[token], component=key)
        elif variants == {""}:
            # P_Drone_01 的末段是带前导零的组件变体，没有单独的阶段。
            match = _Match("spell", "", slot=slot, variant=token, component=key)
        else:
            raise ValueError("专属组件同时声明了两种编号")
        for variant in variants:
            word = stem + variant
            cue = f"{word}_{token}"
            if word in slots and slots[word] != slot:
                # 即使末段是资源编号，完整 ID 的反证仍有效。封锁本条以免通用判断重新命中。
                yield cue, None
            else:
                yield cue, match._replace(variant=variant or match.variant, component_label=label)


def _spell_components(
    value: object,
    spells: Mapping[str, Mapping[str, str | None]],
    phases: Mapping[str, _Tail],
) -> Mapping[tuple[str, bool, str], _Match | None]:
    """按英雄、前缀和完整动作段索引，歧义只封锁有冲突的拼写。"""
    result: dict[tuple[str, bool, str], _Match | None] = {}
    for prefix, actors in _table(value, "spell_components").items():
        vo = _choice(prefix, {"sfx", "vo"}, "事件前缀") == "vo"
        for actor, rows in _aliases(actors, "专属组件").items():
            alias = actor.lower()
            slots = spells.get(alias)
            if slots is None:
                raise ValueError("专属组件缺少对应英雄")
            for stem, raw in _table(rows, "专属组件").items():
                for cue, match in _component_forms(stem, _table(raw, "专属组件"), slots, phases):
                    key = alias, vo, cue
                    if result.setdefault(key, match) != match:
                        result[key] = None
    return MappingProxyType(result)


def _voices(value: object) -> Mapping[str, _Match]:
    """检查无需对象的语音整词以及动作和条件的搭配。"""
    result = {}
    for cue, raw in _table(value, "voices").items():
        row = _table(raw, "语音")
        action = _choice(row.get("action"), _VOICES, "语音动作")
        allowed = {"move": _MOVE, "kill": _KILLS | {"general"}, "ping": _PINGS}.get(action, {"general"})
        condition = _choice(row["condition"], allowed, "语音条件") if "condition" in row else None
        if not _ALIAS.fullmatch(cue) or row.keys() - {"action", "condition", "dimension"}:
            raise ValueError("语音拼写或字段无效")
        result[cue] = _Match(action, "", condition=condition, dimension=_dimension(row, cue))
    return MappingProxyType(result)


def _interactions(value: object) -> tuple[_Interaction, ...]:
    """限制不同互动允许的对象类别。首次移动还要区分阵营。"""
    result = []
    for prefix, raw in _table(value, "interactions").items():
        row = _table(raw, "互动")
        action = _choice(row.get("action"), _INTERACTIONS, "互动动作")
        targets = _choices(row.get("targets"), {"champion", "group", "monster"}, "互动对象")
        side = _choice(row["side"], _SIDES, "阵营") if "side" in row else None
        if (
            not _ALIAS.fullmatch(prefix)
            or row.keys() - {"action", "targets", "side"}
            or (action == "move") != bool(side)
        ):
            raise ValueError("互动前缀、条件或字段无效")
        result.append(_Interaction(prefix, action, targets, side))
    return tuple(result)


def _targets(champions: object, others: object) -> Mapping[str, _Target]:
    """同形的英雄、群体和野怪不得互相覆盖。"""
    result = {
        alias.lower(): _Target("champion", alias, _label(label))
        for alias, label in _aliases(champions, "champions").items()
    }
    for token, raw in _aliases(others, "targets").items():
        row = _table(raw, "非英雄对象")
        if row.keys() != {"kind", "label"} or token.lower() in result:
            raise ValueError("对象字段错误或对象身份冲突")
        kind = _choice(row["kind"], {"monster", "group"}, "对象类型")
        result[token.lower()] = _Target(kind, token, _label(row["label"]))
    return MappingProxyType(result)


def _dialogue_rules(
    value: object,
    targets: Mapping[str, _Target],
) -> tuple[Mapping[str, _Target], Mapping[tuple[str, str], str]]:
    """限制搭档身份和各距离下能完整确认的动作，拒绝缺少名称依据的配对。"""
    table = _table(value, "dialogue")
    if table.keys() != {"partners", "near", "far"}:
        raise ValueError("对话表字段不完整或有未知字段")
    pairs = {}
    for actor, alias in _aliases(table["partners"], "partners").items():
        owner = targets.get(actor.lower())
        partner = targets.get(_label(alias).lower())
        if not owner or not partner or owner == partner or owner.kind != "champion" or partner.kind != "champion":
            raise ValueError("对话搭档必须是两个不同的已知英雄")
        pairs[actor.lower()] = partner
    cues = {}
    for distance in ("near", "far"):
        for cue, label in _table(table[distance], distance).items():
            if not _ALIAS.fullmatch(cue) or cue[-1].isdigit():
                raise ValueError("对话动作必须是未带编号的完整拼写")
            cues[distance, cue] = _label(label)
    return MappingProxyType(pairs), MappingProxyType(cues)


class EventPlugin:
    """已校验的中文数据包。可跨同一批事件复用，不持有宿主事件或查询缓存。"""

    def __init__(self, data: bytes, *, manifest: bytes | None = None) -> None:
        """载入完整的 UTF-8 数据包。

        Args:
            data: 由调用方读入的 JSON 字节。
            manifest: 可选的独立修订清单。给出时必须与本次传入的内容完全相符。

        Raises:
            TypeError: 输入不是字节串。
            ValueError: 内容损坏、格式不支持或存在不能安全解释的字段。
        """
        if not isinstance(data, bytes):
            raise TypeError("需要 UTF-8 数据包字节")
        if manifest is not None and not isinstance(manifest, bytes):
            raise TypeError("需要 UTF-8 修订清单字节")
        try:
            doc = _decode(data, "数据包")
            expected = _decode(manifest, "修订清单") if manifest is not None else None
        except RecursionError as exc:
            raise ValueError("数据包或清单嵌套过深") from exc
        legacy = doc.get("format") == _LEGACY
        fields = _BASE_FIELDS if legacy else _FIELDS
        if doc.get("format") == FORMAT:
            fields = fields | {"spell_components"}
        if doc.keys() != fields or doc["format"] not in (_LEGACY, _V2, FORMAT) or doc["locale"] != "zh_CN":
            raise ValueError("数据包格式、语种或字段不匹配")
        self._revision = "sha256:" + hashlib.sha256(data).hexdigest()
        self._size = len(data)
        self._format = str(doc["format"])
        if expected is not None and (type(expected.get("bytes")) is not int or expected != self.manifest()):
            raise ValueError("数据包与修订清单不匹配")
        terms = _table(doc["terms"], "terms")
        if terms.keys() != (_BASE_TERMS if legacy else _TERMS):
            raise ValueError("显示词表不完整或存在未知词条")
        self._terms = MappingProxyType({k: _label(v) for k, v in terms.items()})
        self._targets = _targets(doc["champions"], doc.get("targets", {}))
        self._spells = _spells(doc["spells"], legacy=legacy)
        self._attack_forms = _attack_forms(
            doc.get(
                "attack_forms", {"BasicAttack": {"action": "basic_attack"}, "CritAttack": {"action": "crit_attack"}}
            )
        )
        self._attacks = _tails(doc["attack_tails"], "attack", legacy=legacy)
        self._phases = _tails(doc["spell_tails"], "spell", legacy=legacy)
        self._components = _components(doc.get("components", {}), self._spells)
        self._spell_components = _spell_components(doc.get("spell_components", {}), self._spells, self._phases)
        self._spell_variants = frozenset[str]() if legacy else _choices(doc["spell_variants"], _NUMBERS, "技能编号")
        self._partners, self._dialogue_cues = _dialogue_rules(
            doc.get("dialogue", {"partners": {}, "near": {}, "far": {}}), self._targets
        )
        self._voices = _voices(doc.get("voices", {}))
        self._interactions = (
            (_Interaction("FirstEncounter3D", "first_encounter", frozenset({"champion"})),)
            if legacy
            else _interactions(doc["interactions"])
        )
        self._sounds = MappingProxyType(
            {
                token: _choice(key, _SOUNDS, "动作音效")
                for token, key in _aliases(doc.get("sound_actions", {}), "sound_actions").items()
            }
        )
        self._sound_tails = _tails(doc.get("sound_tails", {}), "sound")
        self._legacy = legacy

    @property
    def revision(self) -> str:
        """原始数据字节的内容修订，与读取器、内核和客户端版本相互独立。"""
        return self._revision

    def manifest(self) -> dict[str, str | int]:
        """导出本次实际加载的数据身份。清单不包含文件路径或执行入口。"""
        return {
            "schema": _REVISION_FORMAT,
            "format": self._format,
            "locale": "zh_CN",
            "scope": "champion",
            "revision": self.revision,
            "bytes": self._size,
        }

    def describe(self, event: Mapping[str, object]) -> Description | None:
        """仅为有唯一完整解释的声明返回新对象，不修改输入。

        Args:
            event: 完整 raw_event_name 及已核实的 scope（kind 为 champion，alias 为内部名）。

        Returns:
            可用「 · 」连接 parts 的说明。缺少范围、无匹配或冲突时返回 None。
        """
        name, scope = event.get("raw_event_name"), event.get("scope")
        if not isinstance(scope, Mapping) or scope.get("kind") != "champion":
            return None
        actor = scope.get("alias")
        if not isinstance(actor, str) or not _ALIAS.fullmatch(actor):
            return None
        if not isinstance(name, str) or not name.isascii() or "tft" in name.lower():
            return None
        vo = name.startswith("Play_vo_")
        if not vo and not name.startswith("Play_sfx_"):
            return None
        body = name.removeprefix("Play_vo_" if vo else "Play_sfx_")
        if body[: len(actor)].lower() != actor.lower():
            return None

        result = None
        try:
            for reading in self._readings(body, actor, vo):
                if result is not None and reading != result:
                    return None
                result = reading
        except _Conflict:
            return None
        return self._render(name, actor, result) if result else None

    def _readings(self, body: str, actor: str, vo: bool) -> Iterator[_Match]:
        """同时尝试完整短技能和有主体段的结构，不先从整串删除英雄名。"""
        alias = actor.lower()
        ids = self._spells.get(alias, {})
        if vo:
            stem, _, last = body.rpartition("_")
            if stem in ids and last in self._phases:
                yield _spell(ids[stem], "", self._phases[last])

        subject, sep, cue = body.partition("_")
        skin = subject[len(actor) :]
        if not sep or not cue or (skin and not _SKIN.fullmatch(skin)):
            return
        # 专属读法不能抢先返回。整词、通用组件和禁用 ID 仍要参与冲突判定。
        key = alias, vo, cue
        if key in self._spell_components:
            specific = self._spell_components[key]
            if specific is None:
                raise _Conflict
            yield specific._replace(skin=skin)
        if vo and "_" not in cue:
            yield from self._voice(cue, skin)
            return
        if vo and alias in self._partners and cue.startswith("Chat3D"):
            if dialogue := self._dialogue(cue, self._partners[alias]):
                yield _Match("dialogue", skin, dialogue=dialogue)
        if not vo:
            action, _, ending = cue.partition("_")
            if ending in self._sound_tails:
                sound = self._sound(action, skin, self._sound_tails[ending])
                if sound:
                    yield sound

        word, sep, last = cue.rpartition("_")
        if not sep:
            return
        attack = self._attacks.get(last)
        if attack and word[: len(actor)].lower() == alias:
            match = _ATTACK.fullmatch(word[len(actor) :])
            if match and (form := self._attack_forms.get(match[1])):
                yield form._replace(skin=skin, variant=match[2] or "", phase=attack.phase)

        if word in ids and ids[word] is None:
            raise _Conflict
        tail = self._phases.get(last)
        if tail:
            yield from self._spell_readings(alias, ids, word, skin, tail)
        if self._legacy:
            return
        # RellW_Dismount 是一个 ID，hit_minion 则是一个完整尾部。两种切分都要核对。
        stem, sep, before = word.rpartition("_")
        if sep and (compound := self._phases.get(before + "_" + last)):
            yield from self._spell_readings(alias, ids, stem, skin, compound)
        if vo and last.startswith(("cast3D", "hit3D")):
            marker = "cast3D" if last.startswith("cast3D") else "hit3D"
            target = self._target(last[len(marker) :])
            phase = self._phases.get(marker)
            if target and target.kind in {"champion", "group"} and phase:
                yield from self._spell_readings(alias, ids, word, skin, phase, target)

    def _target(self, token: str) -> _Target | None:
        """仅英雄别名可以忽略 ASCII 大小写，其他对象必须逐字匹配。"""
        target = self._targets.get(token.lower())
        if target and (target.kind == "champion" or target.alias == token):
            return target
        return None

    def _dialogue(self, cue: str, partner: _Target) -> Dialogue | None:
        """区分动作编号、Chat 编号和录音变体，未解释的尾部不能截去。"""
        match = _DIALOGUE.fullmatch(cue)
        if not match or match["partner"].lower() != partner.alias.lower():
            return None
        distance = match["distance"].lower()
        if (distance, match["cue"]) not in self._dialogue_cues:
            return None
        result = Dialogue(partner=partner.alias, distance=distance, cue=match["cue"])
        if match["cue_id"]:
            result["cue_id"] = match["cue_id"]
            result["chat_id"] = match["chat_id"]
        if match["take"]:
            result["take"] = match["take"]
        return result

    def _voice(self, cue: str, skin: str) -> Iterator[_Match]:
        """整词和带对象语音并列判定，避免把条件词截成英雄名。"""
        if voice := self._voices.get(cue):
            yield voice._replace(skin=skin)
        for rule in self._interactions:
            if not cue.startswith(rule.prefix):
                continue
            target = self._target(cue[len(rule.prefix) :])
            if target and target.kind in rule.targets:
                yield _Match(
                    rule.action,
                    skin,
                    side=rule.side,
                    target=target,
                    condition="first_move" if rule.action == "move" else None,
                )

    def _sound(self, word: str, skin: str, tail: _Tail) -> _Match | None:
        """动作音效可同时有循环等分段和该分段的起止。"""
        action = self._sounds.get(word)
        variant = ""
        if "Idle" in self._sounds and (match := _IDLE.fullmatch(word)):
            if action:
                raise _Conflict
            action, variant = self._sounds["Idle"], match[1]
        if not action:
            return None
        return _Match(action, skin, variant=variant, phase=tail.phase, segment=tail.segment)

    def _spell_readings(
        self,
        alias: str,
        ids: Mapping[str, str | None],
        word: str,
        skin: str,
        tail: _Tail,
        target: _Target | None = None,
    ) -> Iterator[_Match]:
        """整词、组件和变体各自要求完整 ID 证据，显式禁用优先于任何推断。"""
        if word in ids:
            yield _spell(ids[word], skin, tail, target)
        base = word.rstrip("0123456789")
        variant = word[len(base) :]
        if not base or variant.startswith("0"):
            return
        if variant in self._spell_variants and base[:-1].lower() == alias and base[-1] in "QWER" and base in ids:
            if ids[base] != base[-1]:
                raise _Conflict
            yield _spell(ids[base], skin, tail, target)._replace(spell_variant=variant)
        for rule in self._components:
            if not base.endswith(rule.suffix) or tail.phase not in rule.phases:
                continue
            if variant and rule.key not in _ATTACK_COMPONENTS and variant not in rule.variants:
                continue
            stem = base[: -len(rule.suffix)]
            if rule.actor and (rule.actor != alias or rule.spell != stem):
                continue
            if stem in ids:
                yield _spell(ids[stem], skin, tail, target, rule.key, variant)

    def _render(self, name: str, actor: str, match: _Match) -> Description:
        """由确认的角色生成一条新描述，同一条件或阶段只展示一次。"""
        terms = self._terms
        if match.slot:
            parts = [terms["passive"] if match.slot == "P" else match.slot]
        else:
            parts = [terms[match.action] + match.variant]
        result = Description(raw_event_name=name, actor=actor, action=match.action, parts=parts)
        if match.skin:
            result["skin_token"] = match.skin
        if match.variant:
            result["variant"] = match.variant
        if match.slot:
            result["slot"] = match.slot
        if match.spell_variant:
            result["spell_variant"] = match.spell_variant
            parts[0] += match.spell_variant
        if match.component:
            result["component"] = match.component
            parts.append((match.component_label or terms[match.component]) + match.variant)
        if match.segment:
            result["segment"] = match.segment
            parts.append(terms[match.segment])
        if match.phase:
            result["phase"] = match.phase
            phase = match.phase
            if match.component in _MISSILES:
                phase = {"missile_launch": "launch", "missile_cast": "cast"}.get(phase, phase)
            if match.phase_variant:
                result["phase_variant"] = match.phase_variant
            if match.phase_variant or not (match.component in {"recast", "recast_missile"} and phase == "cast"):
                parts.append(terms[phase] + match.phase_variant)
        if match.condition:
            result["condition"] = match.condition
            if match.condition in _MOVE or match.condition in _KILLS:
                parts[0] = terms[match.condition]
            else:
                parts.append(terms[match.condition])
        if match.side:
            result["side"] = match.side
            parts.append(terms[match.side])
        if match.target:
            result["target"] = {"kind": match.target.kind, "alias": match.target.alias}
            parts.append(match.target.label)
        if match.dimension:
            result["dimension"] = match.dimension
            parts.append(match.dimension)
        if dialogue := match.dialogue:
            result["dialogue"] = dialogue
            distance = dialogue["distance"]
            partner = self._targets[dialogue["partner"].lower()]
            parts[0] += dialogue.get("chat_id", "")
            parts.append(f"{partner.label}（{terms[distance]}）")
            parts.append(self._dialogue_cues[distance, dialogue["cue"]] + dialogue.get("cue_id", ""))
            if "take" in dialogue:
                parts.append(terms["take"] + dialogue["take"])
        return result


def load_optional(path: Path | str | None, *, on_error: Callable[[str], None] | None = None) -> EventPlugin | None:
    """尝试启用一次，失败后由宿主保留基础标题。

    Args:
        path: 本地文件路径。传入 None 表示未配置。
        on_error: 文件或数据异常时接收一次简短诊断，不包含路径或事件内容。

    Returns:
        校验通过的读取器，未启用时返回 None。
    """
    if path is None:
        return None
    try:
        return EventPlugin(Path(path).read_bytes())
    except (OSError, ValueError) as exc:
        if on_error:
            on_error(f"未启用事件翻译，请检查文件、格式与语种（{type(exc).__name__}）")
        return None


def load_revision(
    path: Path | str | None, *, previous: EventPlugin | None = None, on_error: Callable[[str], None] | None = None
) -> EventPlugin | None:
    """核对本地数据与同名 .manifest.json 后整包换用，出错时沿用同一范围的旧实例。

    传入 None 表示明确关闭。单条未命中时由宿主显示基础结果，不能再查上一版。
    """
    if path is None:
        return None
    try:
        source = Path(path)
        manifest = source.with_suffix(".manifest.json").read_bytes()
        return EventPlugin(source.read_bytes(), manifest=manifest)
    except (OSError, ValueError) as exc:
        if on_error:
            fallback = "沿用上一修订" if previous is not None else "保留基础显示"
            on_error(f"增强修订不可用，{fallback}（{type(exc).__name__}）")
        return previous


def _write_json(row: Description | None) -> None:
    """机器输出使用 UTF-8，与 Windows 控制台当前代码页无关。"""
    sys.stdout.buffer.write((json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8"))


def _stream(plugin: EventPlugin) -> int:
    """逐行处理混合英雄请求，坏行占一个空结果，避免错位到下一条声明。"""
    invalid = 0
    first = 0
    for number, raw in enumerate(sys.stdin.buffer, 1):
        try:
            event = _decode(raw, "事件", allow_bom=number == 1)
        except (ValueError, RecursionError):
            invalid += 1
            first = first or number
            _write_json(None)
        else:
            _write_json(plugin.describe(event))
        sys.stdout.buffer.flush()
    if invalid:
        print(f"有 {invalid} 行无法读取为 UTF-8 JSON 对象，首个错误在第 {first} 行，已保留空结果", file=sys.stderr)
        return 2
    return 0


def _main() -> int:
    """单独查询一个英雄，或从标准输入接收一批带范围的事件。"""
    import argparse

    parser = argparse.ArgumentParser(description="查看英雄事件名的可选中文说明")
    parser.add_argument("alias", nargs="?", help="已核实的常规英雄内部名")
    parser.add_argument("names", nargs="*", help="完整事件名，可给出多条")
    parser.add_argument("--data", type=Path, default=Path(__file__).with_name("zh_CN.json"), help="中文包路径")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--json", action="store_true", help="逐行输出结构化结果或 null")
    mode.add_argument("--jsonl", action="store_true", help="从标准输入逐行读入带 scope 的 JSON 对象，一行对应一个结果")
    args = parser.parse_args()
    if args.jsonl and args.alias is not None:
        parser.error("--jsonl 从每行读取范围和事件，不接受命令行英雄名或事件名")
    if not args.jsonl and (not args.alias or not args.names):
        parser.error("请给出英雄内部名和至少一个完整事件名，或用 --jsonl 批量读取")
    plugin = load_optional(args.data, on_error=lambda message: print(message, file=sys.stderr))
    if plugin is None:
        return 1
    if args.jsonl:
        return _stream(plugin)
    scope = {"kind": "champion", "alias": args.alias}
    for name in args.names:
        row = plugin.describe({"raw_event_name": name, "scope": scope})
        if args.json:
            _write_json(row)
        else:
            print(" · ".join(row["parts"]) if row else name)
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
