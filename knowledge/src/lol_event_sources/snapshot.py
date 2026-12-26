"""按完整提交和 metadata 校验采集与参考更新共用的大厅快照。"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

from .http_fetch import fetch_bytes

RAW_URL = "https://raw.githubusercontent.com/Virace/lol-game-data-snapshot"


@dataclass(frozen=True, slots=True)
class SnapshotFile:
    """快照声明的单份目录身份。"""

    path: str
    size: int
    digest: str

    def matches(self, data: bytes) -> bool:
        """比对声明的原始字节长度和 SHA-256。"""

        return len(data) == self.size and hashlib.sha256(data).hexdigest() == self.digest


def metadata_files(metadata: Mapping[str, Any], paths: Iterable[str]) -> dict[str, SnapshotFile]:
    """只接受本次请求的目录 JSON，每份必须在固定快照中有唯一的长度和摘要。"""

    records = metadata.get("files")
    if not isinstance(records, list):
        raise ValueError("大厅快照 metadata 缺少 files 清单")
    required = set(paths)
    files: dict[str, SnapshotFile] = {}
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("大厅快照 metadata.files 条目必须是对象")
        path = record.get("path")
        if not isinstance(path, str):
            raise ValueError("大厅快照 metadata.files 条目缺少 path")
        if path not in required:
            continue
        if not re.fullmatch(r"global/[a-zA-Z_]+/v1/(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+\.json", path):
            raise ValueError(f"大厅快照 metadata.files 路径无效：{path}")
        if path in files:
            raise ValueError(f"大厅快照 metadata.files 路径重复：{path}")
        size, digest = record.get("bytes"), record.get("sha256")
        if (
            type(size) is not int
            or size <= 0
            or not isinstance(digest, str)
            or not re.fullmatch(r"[0-9a-f]{64}", digest)
        ):
            raise ValueError(f"大厅快照 metadata.files 缺少有效长度或 SHA-256：{path}")
        files[path] = SnapshotFile(path, size, digest)
    missing = required - files.keys()
    if missing:
        raise ValueError(f"大厅快照 metadata.files 缺少必要文件：{', '.join(sorted(missing))}")
    return files


def write_bytes(path: Path, data: bytes) -> None:
    """在同目录同步临时文件后再替换，避免并发或中断留下半份结果。"""

    path.parent.mkdir(parents=True, exist_ok=True)
    pending = path.with_name(f".{path.name}.{uuid4().hex}.pending")
    with pending.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    # Windows 上只读句柄也可能暂时阻止替换。只重试原子操作，不能先删掉已有清单。
    for delay in (0.03, 0.08, 0.2, 0.5):
        try:
            pending.replace(path)
            return
        except PermissionError as exc:
            if getattr(exc, "winerror", None) not in (5, 32):
                raise
            time.sleep(delay)
    pending.replace(path)


def validate_catalog_json(path: str, data: bytes) -> None:
    """核对大厅目录的 JSON 结构，避免用错误响应替换可追溯的旧文件。"""

    try:
        value = json.loads(data)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"大厅快照不是有效 JSON：{path}") from exc
    expected = dict if "/champions/" in path or path.endswith("/skins.json") else list
    if not isinstance(value, expected):
        raise ValueError(f"大厅快照 JSON 顶层结构无效：{path}")


def prepare_file(
    root: Path, revision: str, file: SnapshotFile, *, fetcher: Callable[[str], bytes] = fetch_bytes
) -> bytes:
    """在指定提交的缓存根内复用或补取一份 JSON，校验通过后才替换原字节。"""

    target = root / file.path
    if target.is_file():
        data = target.read_bytes()
        if file.matches(data):
            validate_catalog_json(file.path, data)
            return data
    data = fetcher(f"{RAW_URL}/{revision}/{file.path}")
    if not file.matches(data):
        raise ValueError(f"大厅快照长度或 SHA-256 不符：{file.path}")
    validate_catalog_json(file.path, data)
    write_bytes(target, data)
    return data
