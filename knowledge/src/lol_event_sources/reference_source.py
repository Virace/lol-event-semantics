"""参考资料各来源共用的版本、身份校验。"""

from __future__ import annotations

import re
from collections.abc import Callable

type Fetcher = Callable[[str], bytes]
SUPPORTED_LANGUAGES = ("en_US", "zh_CN")


def main_version(version: str) -> str:
    """按数值版本前两段对齐 GAME、Data Dragon 与腾讯英雄列表。"""

    if not isinstance(version, str) or not re.fullmatch(r"[0-9]+\.[0-9]+(?:\.[0-9]+)*", version):
        raise ValueError(f"无效版本号，至少需要 major.minor：{version}")
    return ".".join(version.split(".")[:2])


def assert_main_versions_match(game_version: str, version: str, source: str = "Data Dragon") -> None:
    """拒绝跨游戏补丁合并资料。"""

    if main_version(game_version) != main_version(version):
        raise ValueError(f"{source} main version 与 GAME 不一致：{version} != {game_version}")


def checked_alias(value: str) -> str:
    """英雄和地图代号会进入文件路径，只接受单个实体标识。"""

    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError(f"无效实体标识：{value!r}")
    return value


def parse_int(value: object) -> int | None:
    """读取 JSON 整数或十进制数字字符串，排除布尔值。"""

    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and re.fullmatch(r"-?[0-9]+", value.strip()):
        return int(value)
    return None
