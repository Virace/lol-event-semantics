"""英雄联盟音频事件基础分类。范围由宿主确认，结果按声明顺序返回。"""

from typing import Literal, TypedDict

from ._native import CORE_VERSION as CORE_VERSION
from ._native import PROTOCOL as PROTOCOL
from ._native import __version__ as __version__
from ._native import group_id as group_id
from ._native import parse as parse
from ._native import parse_many as parse_many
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
