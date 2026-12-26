"""英雄联盟音频事件基础分类。范围由宿主确认，结果按声明顺序返回。"""

from typing import Literal, TypedDict

from ._native import CORE_VERSION as CORE_VERSION
from ._native import PROTOCOL as PROTOCOL
from ._native import __version__ as __version__
from ._native import group_id as group_id
from ._native import parse as parse
from ._native import parse_many as parse_many
from ._native import parse_structures as parse_structures
from ._native import resolve_targets as resolve_targets
from ._native import skill_markers as skill_markers


class Champion(TypedDict):
    kind: Literal["champion"]
    alias: str


class OtherScope(TypedDict):
    kind: Literal["map", "unknown"]


class Event(TypedDict):
    raw_event_name: str
    category: str
    scope: Champion | OtherScope


class Marker(TypedDict):
    action: str
    kind: str
    subject: str | None
    marker: str
    slot: str


class _Action(TypedDict):
    raw_event_name: str
    subject: str | None
    action: str


class Structure(_Action, total=False):
    """原名中的显式结构。未出现的细节不返回，编号保留原始拼写。"""

    slot: str
    phase: str
    component: str
    segment: str
    side: str
    condition: str
    dimension: str
    distance: str
    variant: str
    spell_variant: str
    phase_variant: str
    target: str
    cue: str
    cue_id: str
    chat_id: str
    take: str


class SpecificSkin(TypedDict):
    kind: Literal["specific_skin"]
    alias: str
    skin: str


class Subject(TypedDict):
    kind: Literal["skin_line", "region", "monster"]
    key: str


Candidate = Champion | SpecificSkin | Subject


class Analysis(TypedDict):
    raw_event_name: str
    excluded: Literal["tft"] | None
    tag: str
    group: str
    detail: str
    slot: str
    marker: Marker | None
    target: str
    target_alias: str
    target_skin: str | None
