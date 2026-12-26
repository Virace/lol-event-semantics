"""为现场采集配对 GAME/LCU 来源，按 WAD 内路径提取 BIN 的事件原名。"""

from __future__ import annotations

import hashlib
import re
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from importlib import import_module
from pathlib import Path
from threading import RLock, get_ident
from types import ModuleType
from typing import Any, Iterator

from .reference_source import main_version
from .snapshot import write_bytes

DEFAULT_REGION = "OC1"
_BIN_PARSE_LOCK = RLock()


def _riotmanifest() -> ModuleType:
    """离线审阅采集记录时无需安装下载依赖。"""

    try:
        return import_module("riotmanifest")
    except ImportError as exc:  # pragma: no cover - 依赖缺失提示
        raise WadSourceError("采集需要下载依赖，请使用 uv run --project knowledge --extra download") from exc


class WadSourceError(RuntimeError):
    """WAD 数据源获取失败（宁缺毋错：目标不完整即失败，不落盘半成品）。"""


@dataclass(frozen=True, slots=True)
class ManifestPair:
    """已解析并通过成对校验的 GAME/LCU manifest。

    Attributes:
        region: 解析用区服。
        game_version: GAME 侧版本显示串。
        lcu_version: LCU 侧版本显示串。
        game_url: GAME manifest 地址。
        lcu_url: LCU manifest 地址。
        game_id: GAME manifest 标识。
        lcu_id: LCU manifest 标识，用于绑定同轮大厅数据来源。
    """

    region: str
    game_version: str
    lcu_version: str
    game_url: str
    lcu_url: str
    game_id: str
    lcu_id: str
    # 同轮直接复用已解析的清单，不重复下载。同一身份不依赖这个运行时对象。
    lcu_manifest: Any = field(default=None, compare=False, repr=False)


def _version_text(version: object) -> str:
    """把 riotmanifest 的 VersionInfo 规范为构建号文本。"""

    return str(getattr(version, "normalized_build", None) or version)


def _read_lcu_version(payload: bytes) -> str:
    """读取 Windows 客户端资源中的四段版本，保留修订号原始位数。

    Riot 16.20 客户端使用 ``16.20.827.198``；PE 版本资源的数值分段
    不要求补零，不能沿用 riotmanifest 2.4.3 对第四段四位宽度的限制。
    """

    pattern = rb"(?:[0-9]\x00)+(?:\.\x00(?:[0-9]\x00)+){3}\x00\x00"
    for label in ("ProductVersion", "FileVersion"):
        offset = payload.find(label.encode("utf-16le"))
        if offset < 0:
            continue
        match = re.search(pattern, payload[offset : offset + 512])
        if match is not None:
            return match.group().decode("utf-16le").rstrip("\x00")
    raise WadSourceError("LeagueClient.exe 缺少四段 ProductVersion/FileVersion")


def _build_key(version: str) -> tuple[int, ...]:
    """将 GAME 紧凑版本与 LCU 四段版本转换为相同的数值排序键。"""

    parts = version.split(".")
    if not all(part.isascii() and part.isdigit() for part in parts):
        raise WadSourceError(f"无法比较 manifest 版本：{version}")
    if len(parts) == 3 and len(parts[2]) > 4:
        # GAME metadata 的构建号按 riotmanifest 的 3/4 规则拆分。
        parts = [*parts[:2], parts[2][:-4], parts[2][-4:]]
    if len(parts) != 4:
        raise WadSourceError(f"无法比较 manifest 版本：{version}")
    return tuple(int(part) for part in parts)


def _client_version(client: Any, cache: Path) -> str:
    """按清单 URL 隔离版本载体，尺寸和摘要均相符时才复用。"""

    path = cache / "LeagueClient.exe"
    digest = cache / "LeagueClient.exe.sha256"
    if path.is_file() and digest.is_file() and path.stat().st_size == client.size:
        payload = path.read_bytes()
        if digest.read_bytes() == hashlib.sha256(payload).hexdigest().encode("ascii"):
            return _read_lcu_version(payload)
    # 第三方按文件大小判断下载是否完成，可能误收中断后预分配的文件。
    payload = client.download_chunks(client.chunks)
    if len(payload) != client.size:
        raise WadSourceError("LeagueClient.exe 下载长度与 manifest 不一致")
    version = _read_lcu_version(payload)
    write_bytes(path, payload)
    write_bytes(digest, hashlib.sha256(payload).hexdigest().encode("ascii"))
    return version


def _resolve_pair(backend: ModuleType, region: str, work_dir: Path) -> ManifestPair:
    """通过公开 manifest API 读取真实 LCU 版本并选择兼容 GAME 候选。"""

    resolver = backend.LeagueManifestResolver()
    lcu = resolver.get_lcu_manifest(region)
    cache = work_dir / hashlib.sha256(lcu.url.encode("utf-8")).hexdigest()
    manifest = backend.PatcherManifest(lcu.url, path=str(cache))
    client = manifest.files.get("LeagueClient.exe")
    if client is None or client.name != "LeagueClient.exe":
        raise WadSourceError("LCU manifest 缺少 LeagueClient.exe 版本载体")
    lcu_version = _client_version(client, cache)
    candidates = [
        item
        for item in resolver.list_game_candidates(region)
        if item.version
        and main_version(_version_text(item.version)) == main_version(lcu_version)
        and _build_key(_version_text(item.version)) <= _build_key(lcu_version)
    ]
    if not candidates:
        raise WadSourceError(f"GAME/LCU manifest 未成对：没有不高于 LCU {lcu_version} 的同补丁 GAME")
    game = max(candidates, key=lambda item: _build_key(_version_text(item.version)))
    if not all(re.fullmatch(r"[A-Fa-f0-9]{16}", str(ref.manifest_id)) for ref in (game, lcu)):
        raise WadSourceError("GAME 或 LCU manifest 缺少有效标识")
    return ManifestPair(
        region=region,
        game_version=_version_text(game.version),
        lcu_version=lcu_version,
        game_url=game.url,
        lcu_url=lcu.url,
        game_id=str(game.manifest_id),
        lcu_id=str(lcu.manifest_id),
        lcu_manifest=manifest,
    )


def resolve_pair(
    region: str = DEFAULT_REGION,
    attempts: int = 4,
    backoff: float = 3.0,
    *,
    work_dir: Path,
) -> ManifestPair:
    """解析 live manifest 对并做成对校验。

    sieve/riotcdn 存在偶发不可达（历史上 GH Actions 与本地均遇到过），
    解析步骤带退避重试；下载步骤的重试由 riotmanifest 内部承担。

    Args:
        region: 本次实际查询的区服代号。
        attempts: 解析尝试次数。
        backoff: 重试基础退避秒数（线性递增）。
        work_dir: 缓存本轮版本载体的目录。

    Returns:
        校验通过的 :class:`ManifestPair`。

    Raises:
        WadSourceError: 版本载体不可用，或没有同补丁且不高于 LCU 的 GAME。
    """

    if attempts < 1 or backoff < 0:
        raise ValueError("attempts 必须为正数，backoff 不得为负数")
    backend = _riotmanifest()
    last: Exception | None = None
    for attempt in range(attempts):
        try:
            return _resolve_pair(backend, region, work_dir)
        except Exception as exc:  # noqa: BLE001 - 网络抖动统一重试
            last = exc
            if attempt < attempts - 1:
                time.sleep(backoff * (attempt + 1))
    raise WadSourceError(f"manifest 解析失败（重试 {attempts} 次）：{last}") from last


def open_extractor(manifest_url: str, work_dir: Path) -> Any:
    """构造 manifest 的 WAD 局部提取器（远程模式）。"""

    rm = _riotmanifest()
    return rm.WADExtractor(rm.PatcherManifest(manifest_url, path=str(work_dir)))


def lcu_extractor(pair: ManifestPair) -> Any:
    """复用配对时读取版本载体的同一 LCU 清单。"""

    if pair.lcu_manifest is None or pair.lcu_manifest.file != pair.lcu_url:
        raise WadSourceError("本轮缺少已核实的 LCU 清单")
    return _riotmanifest().WADExtractor(pair.lcu_manifest)


def extract_event_names(bin_data: bytes, *, strict: bool = False) -> list[str]:
    """从英雄或地图 BIN 结构化提取音频事件名（去重保序）。

    只读取 bank unit 的 events 字段，严格采集时拒绝解析器报告的部分结果。

    Args:
        bin_data: 从 WAD 提取的原始 BIN 字节。
        strict: 校验 PROP 文件头，并拒绝解析器报告诊断后的空或部分结果。
            采集统一开启；合法的无事件 BIN 仍返回空列表。

    Raises:
        WadSourceError: 严格模式下文件头无效、解析异常或存在 WARNING 及以上诊断。
    """

    if not strict:
        return _parse_event_names(bin_data)
    if not bin_data.startswith(b"PROP"):
        raise WadSourceError("BIN 文件头无效：需要 PROP")
    with _bin_diagnostics() as diagnostics:
        try:
            events = _parse_event_names(bin_data)
        except Exception as exc:
            raise WadSourceError(f"BIN 解析失败：{type(exc).__name__}") from exc
        if diagnostics:
            summary = "; ".join(diagnostics[:3])[:500]
            raise WadSourceError(f"BIN 解析存在诊断，拒绝不完整结果：{summary}")
        return events


def _parse_event_names(bin_data: bytes) -> list[str]:
    """保留解析器给出的原名，以首次出现的顺序去重。"""

    from league_tools import BIN  # type: ignore[import-untyped]

    seen: dict[str, None] = {}
    for top in BIN(bin_data).data:
        for unit in top.bank_units:
            for event in unit.events:
                seen.setdefault(str(event.string), None)
    return list(seen)


@contextmanager
def _bin_diagnostics() -> Iterator[list[str]]:
    """临时捕获当前严格解析的库诊断，并恢复原日志开关。

    第三方解析器会捕获部分解析异常并仅记录日志，且库默认关闭日志。
    严格调用串行切换公开日志开关，只添加和移除自己的诊断 sink，保留调用方
    现有 sink；调用方已启用的日志在退出后仍保持启用。
    """

    from league_tools import disable_logging, enable_logging, is_logging_enabled
    from loguru import logger

    with _BIN_PARSE_LOCK:
        enabled = is_logging_enabled()
        thread = get_ident()
        diagnostics: list[str] = []

        def capture(message: Any) -> None:
            """仅保存短诊断文本，避免把日志对象留在采集结果中。"""

            if len(diagnostics) < 3:
                diagnostics.append(str(message.record["message"])[:500])

        def relevant(record: Any) -> bool:
            """隔离其他线程和调用方自身日志。"""

            name = record["name"] or ""
            return name.startswith("league_tools.") and record["thread"].id == thread

        sink = logger.add(capture, level="WARNING", filter=relevant)
        try:
            if not enabled:
                enable_logging()
            yield diagnostics
        finally:
            if not enabled:
                disable_logging()
            logger.remove(sink)
