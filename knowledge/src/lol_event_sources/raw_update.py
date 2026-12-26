"""校验一轮采集并预览按实体累计的原名，不在源目录内替换数据。"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from .collection import SCHEMA_VERSION, completed_manifest, completed_run_is_valid, digest_json, read_object, write_json
from .corpus_comparison import Collected, compare_corpus
from .raw_events import is_excluded_event_name
from .reference_source import main_version

_ENTITY = re.compile(r"(?:champions/[1-9][0-9]*|maps/(?:0|[1-9][0-9]*))\.txt")


def _entity(key: str) -> str:
    """目录段和数字 ID 一起构成实体身份，公共地图使用 0。"""
    if not _ENTITY.fullmatch(key) or key == "maps/22.txt":
        raise ValueError(f"原名文件的实体路径无效或不在采集范围内：{key}")
    return key


def _completed(run: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """按计划身份复查目标、来源、报告和实际落盘的每份文本。"""
    plan = read_object(run / "collection-plan.json")
    if plan.get("schema_version") != SCHEMA_VERSION or digest_json(plan)[:24] != run.name:
        raise ValueError("采集计划缺失或与轮次 ID 不符")
    report = read_object(run / "collection-report.json")
    try:
        targets, source = plan["targets"], plan["source"]
        valid_source = (
            source["schema_version"] == SCHEMA_VERSION
            and source["mode"] == "manifest"
            and source["sources"] == {"raw-bins": "pending"}
            and source["game_manifest"]["version"] == source["game_version"]
            and source["lobby_snapshot"]["game_version"] == source["game_version"]
            and re.fullmatch(r"[a-fA-F0-9]{16}", source["game_manifest"]["id"])
            and re.fullmatch(r"[a-fA-F0-9]{16}", source["catalog"]["lcu_manifest_id"])
            and re.fullmatch(r"[a-f0-9]{64}", source["catalog"]["metadata_sha256"])
            and source["catalog"]["lcu_manifest_id"] == source["lobby_snapshot"]["lcu_manifest_id"]
            and main_version(source["lcu_version"]) == main_version(source["game_version"])
        )
        if not valid_source or not isinstance(targets, list) or not targets:
            raise ValueError("采集来源或范围不完整")
        keys = {_entity(f"{row['group']}/{row['entity']}.txt") for row in targets}
        if (
            len(targets) != len(keys)
            or not re.fullmatch(r"[a-f0-9]{64}", plan["parser_digest"])
            or any(not isinstance(row["alias"], str) or not row["alias"] for row in targets)
            or not completed_run_is_valid(run, report, targets, source)
        ):
            raise ValueError("采集尚未完成，或目标、摘要和来源不符")
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("采集清单或报告结构错误") from exc
    return plan, report


def _names(data: bytes, key: str) -> set[str]:
    """只拆行终止符。保留大小写、空白和同一原名在其他实体中的记录。"""
    if not data:
        return set()
    text = data.decode("utf-8").replace("\r\n", "\n")
    lines = text.removesuffix("\n").split("\n")
    names = set(lines)
    if (
        text.startswith("\ufeff")
        or "\r" in text
        or "" in names
        or len(names) != len(lines)
        or any(is_excluded_event_name(name) for name in names)
    ):
        raise ValueError(f"{key} 含空行、重复、异常换行或已排除原名")
    return names


def _base(root: Path) -> dict[str, bytes]:
    """首轮核对累计资料计数，续接候选时另核对每份文件的字节。"""
    events = root / "events"
    files = {
        _entity(path.relative_to(events).as_posix()): path.read_bytes()
        for path in events.rglob("*.txt")
        if path.is_file()
    }
    if not files:
        raise ValueError("没有找到累计原名，请指定 knowledge/raw 或上一轮候选目录")
    if (root / "summary.json").exists():
        previous = read_object(root / "summary.json")
        digests = {key: hashlib.sha256(data).hexdigest() for key, data in files.items()}
        if previous.get("schema_version") != 1 or previous.get("files") != digests:
            raise ValueError("上一轮候选的原名文件与记录不符")
    else:
        state = read_object(root / "update-state.json")
        counts = {
            "champion_files": sum(key.startswith("champions/") for key in files),
            "map_files": sum(key.startswith("maps/") for key in files),
            "raw_event_names": sum(len(data.splitlines()) for data in files.values()),
        }
        if state.get("schema_version") != 1 or state.get("totals") != counts:
            raise ValueError("累计语料与 update-state.json 的文件或原名计数不符")
    return files


def review_raw(run: Path, base: Path, output: Path, *, corpus: Path | None = None) -> dict[str, Any]:
    """在新目录写出累计候选、逐实体增量和来源，被本轮漏掉的旧名称仍全部保留。"""
    run, base = run.resolve(), base.resolve()
    if output.exists() or output.is_symlink():
        raise ValueError("输出目录已存在，请为本次复核指定新目录")
    output = output.resolve()
    inputs = (run, base, corpus, Path(__file__).resolve().parents[2])
    if any(output.is_relative_to(path.resolve()) for path in inputs if path is not None):
        raise ValueError("候选目录不能位于采集轮次、累计输入、归档语料或 knowledge 内")
    plan, report = _completed(run)
    files = _base(base)
    original = {key: hashlib.sha256(data).hexdigest() for key, data in files.items()}
    before = 0
    requested = set(report["raw_files"])
    cached: dict[str, set[str]] = {}
    for key, payload in files.items():
        names = _names(payload, key)
        before += len(names)
        if key in requested:
            cached[key] = names
    changes = {}
    collected: Collected = {}
    added = 0
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temporary:
        stage = Path(temporary) / "candidate"
        for target in plan["targets"]:
            key = f"{target['group']}/{target['entity']}.txt"
            data = (run / "raw" / key).read_bytes()
            if hashlib.sha256(data).hexdigest() != report["raw_files"][key]:
                raise ValueError(f"复核期间采集结果已变化：{key}")
            old = files.get(key, b"")
            current = cached.get(key, set())
            incoming = _names(data, key)
            if corpus and target["group"] == "champions" and target.get("related_prime_id") is None:
                alias = target["alias"]
                if alias in collected:
                    raise ValueError(f"采集内部名对应多个 ID：{alias}")
                collected[alias] = target["entity"], incoming
            additions = sorted(incoming - current)
            changes[key] = {
                "alias": target["alias"],
                "existing": len(current),
                "observed": len(incoming),
                "added": len(additions),
                "historical_only": len(current - incoming),
            }
            if not additions:
                continue
            added += len(additions)
            delta = stage / "additions" / key
            delta.parent.mkdir(parents=True, exist_ok=True)
            delta.write_bytes(("\n".join(additions) + "\n").encode())
            newline = "\r\n" if b"\r\n" in old else "\n"
            files[key] = (newline.join(sorted(current | incoming)) + newline).encode()
        for key, payload in files.items():
            path = stage / "events" / key
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)
        source = read_object(run / "source-manifest.json")
        if source != completed_manifest(plan["source"], run.name, report["raw_files"]):
            raise ValueError("复核期间采集来源已变化")
        summary: dict[str, Any] = {
            "schema_version": 1,
            "run_id": run.name,
            "source": source,
            "parser_digest": plan["parser_digest"],
            "base_digest": digest_json(original),
            "existing": before,
            "observed": report["event_count"],
            "added": added,
            "cumulative": before + added,
            "entities": changes,
            "files": {key: hashlib.sha256(data).hexdigest() for key, data in files.items()},
        }
        if corpus is not None:
            summary["comparison"] = compare_corpus(corpus, collected, stage / "differences.csv")
        write_json(stage / "summary.json", summary)
        stage.rename(output)
    return summary
