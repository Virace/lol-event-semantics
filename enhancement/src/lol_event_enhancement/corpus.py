"""从已核实的常规英雄归档建立离线语料，按轮次比较声明与原名。"""

from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from .declarations import DECLARATION, FIELDS, Key, read_rows
from .event_plugin import EventPlugin

_ARCHIVE = re.compile(r"([A-Za-z0-9][A-Za-z0-9_.-]*)-([a-z]{2}_[A-Z]{2})\.csv")
_NAMES = ("内部名", "事件原名", "首次来源")
Names = dict[tuple[str, str], str]


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _seed(root: Path, actors: set[str], history: Names) -> dict[str, Any]:
    """借参考 ID 只关联本批范围的历史原名，不从旧文件推测版本或声明。"""
    from ruamel.yaml.error import YAMLError

    from .event_plugin_build import SCHEMA_VERSION, read_yaml

    files: dict[str, Path] = {}
    for path in (root / "reference/champions").glob("*.yaml"):
        if path.stem.casefold() in files:
            raise ValueError(f"英雄参考内部名有歧义：{path.stem}")
        files[path.stem.casefold()] = path
    sources: dict[str, str] = {}
    missing: list[str] = []
    for actor in sorted(actors):
        ref = files.get(actor.casefold())
        if ref is None:
            missing.append(actor)
            continue
        reference_digest = _digest(ref)
        try:
            document = read_yaml(ref)
            entity = document["entity"]
            identifier = entity["id"]
            if (
                document["schema_version"] != SCHEMA_VERSION
                or (entity["type"], entity["alias"]) != ("champion", ref.stem)
                or type(identifier) is not int
                or identifier <= 0
                or _digest(ref) != reference_digest
            ):
                raise ValueError(f"{ref.name} 英雄身份不符")
        except (KeyError, TypeError, YAMLError) as exc:
            raise ValueError(f"{ref.name} 无法核实英雄 ID") from exc
        raw = root / f"raw/events/champions/{identifier}.txt"
        if not raw.is_file():
            missing.append(actor)
            continue
        source = raw.relative_to(root).as_posix()
        if source in sources:
            raise ValueError(f"不同英雄指向相同的历史原名文件：{source}")
        content = raw.read_bytes()
        sources[ref.relative_to(root).as_posix()] = reference_digest
        sources[source] = hashlib.sha256(content).hexdigest()
        for name in content.decode("utf-8-sig").splitlines():
            if "tft" in name.lower():
                raise ValueError(f"{raw.name} 含已排除的事件")
            if name:
                history[actor, name] = source
    if not history:
        raise ValueError("找不到对应英雄的历史原名，请检查 knowledge 目录")
    return {"files": sources, "names": len(history), "unmapped": missing}


def _restore(root: Path, history: Names) -> tuple[dict[str, Any], Counter[Key]]:
    """只有两份用于增量计算的文件仍与上一轮摘要相符时才继续。"""
    try:
        manifest = json.loads((root / "summary.json").read_bytes())
    except ValueError as exc:
        raise ValueError("上一轮语料的 summary.json 无法读取") from exc
    if not isinstance(manifest, dict) or manifest.get("schema_version") != 1 or manifest.get("scope") != "champion":
        raise ValueError("上一轮语料格式或范围不符")
    files = manifest.get("files")
    sources = manifest.get("sources")
    if (
        not isinstance(files, dict)
        or not isinstance(sources, dict)
        or not isinstance(manifest.get("source"), str)
        or manifest["source"] not in sources
    ):
        raise ValueError("上一轮语料缺少文件或来源记录")
    for name in ("rows.csv", "names.csv"):
        if files.get(name) != _digest(root / name):
            raise ValueError(f"上一轮 {name} 与记录摘要不符")
    with (root / "names.csv").open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        if next(reader, []) != list(_NAMES):
            raise ValueError("上一轮原名表缺少必要列")
        for actor, name, origin in reader:
            history[actor, name] = origin
    previous = Counter(key for key, _, _ in read_rows(root / "rows.csv"))
    return manifest, previous


def _pattern(actor: str, name: str) -> str:
    """仅把独立的英雄主体段折叠为占位符。召唤物、组合词和所有动作后缀原样保留。"""
    parts = name.split("_", 3)
    if len(parts) == 4 and parts[0] in {"Play", "Stop"} and parts[1] in {"sfx", "vo"}:
        subject = parts[2]
        if subject == actor or (subject.startswith(actor) and re.fullmatch(r"Skin[0-9]+", subject[len(actor) :])):
            parts[2] = "{英雄}"
    return "_".join(parts)


@dataclass
class _Review:
    """同一字面结构可跨英雄观察。举例回指原行，不据此推断语义相同。"""

    row: int = 0
    name: str = ""
    priority: tuple[bool, bool] = (False, False)
    rows: int = 0
    linked: int = 0
    new_names: int = 0
    actors: set[str] = field(default_factory=set)


def _changes(path: Path, before: Counter[Key], current: Counter[Key]) -> dict[str, int]:
    shared = current.keys() & before.keys()
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow((*DECLARATION, "上轮行数", "本轮行数"))
        for key in sorted(k for k in before.keys() | current.keys() if before[k] != current[k]):
            writer.writerow((*key, before[key], current[key]))
    return {
        "shared": len(shared),
        "added": len(current) - len(shared),
        "absent": len(before) - len(shared),
        "multiplicity_changed": sum(before[k] != current[k] for k in shared),
        "added_rows": (current - before).total(),
        "absent_rows": (before - current).total(),
    }


def _collect(
    source: Path, output: Path, history: Names, plugin: EventPlugin | None
) -> tuple[dict[str, int], Counter[Key]]:
    current: Counter[Key] = Counter()
    patterns: defaultdict[str, _Review] = defaultdict(_Review)
    hashes: dict[str, str] = {}
    collisions: set[str] = set()
    names: set[tuple[str, str]] = set()
    initial = len(history)
    linked = 0
    with (output / "rows.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow((*FIELDS, "复核结构"))
        for index, (key, group, row) in enumerate(read_rows(source), 1):
            actor, category, name, event_hash = key
            if any("tft" in value.lower() for value in (actor, category, name)):
                raise ValueError(f"{source.name} 第 {index} 条含 TFT，请先核对导出范围")
            if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", actor):
                raise ValueError(f"{source.name} 第 {index} 条不符合常规英雄内部名格式，请核对模式与来源")
            current[key] += 1
            linked += bool(group)
            if hashes.setdefault(event_hash, name) != name:
                collisions.add(event_hash)
            names.add((actor, name))
            first_seen = (actor, name) not in history
            new_name = history.setdefault((actor, name), source.name) == source.name
            pattern = ""
            # 无数据包时只查新出现的原名。提供包时以本次完整匹配为准，不信任归档中的旧译文。
            if plugin is None:
                review = new_name
            else:
                review = (
                    plugin.describe({"raw_event_name": name, "scope": {"kind": "champion", "alias": actor}}) is None
                )
            if review:
                pattern = _pattern(actor, name)
                item = patterns[pattern]
                priority = new_name, bool(group)
                if not item.row or priority > item.priority:
                    item.priority, item.row, item.name = priority, index, name
                item.rows += 1
                item.linked += bool(group)
                item.new_names += first_seen
                item.actors.add(actor)
            writer.writerow((*(row[k] for k in FIELDS), pattern))
    if not current:
        raise ValueError(f"{source.name} 没有英雄声明")
    with (output / "names.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(_NAMES)
        for pair, origin in sorted(history.items()):
            writer.writerow((*pair, origin))
    with (output / "review.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("复核结构", "新原名数", "英雄数", "关联媒体行", "浏览行", "示例行号", "事件原名"))
        for pattern, item in sorted(
            patterns.items(), key=lambda p: (not p[1].linked, -p[1].new_names, -p[1].linked, p[0])
        ):
            writer.writerow((pattern, item.new_names, len(item.actors), item.linked, item.rows, item.row, item.name))
    return {
        "rows": current.total(),
        "linked_rows": linked,
        "declarations": len(current),
        "hashes_with_multiple_names": len(collisions),
        "names": len(names),
        "new_names": len(history) - initial,
        "cumulative_names": len(history),
        "review_patterns": len(patterns),
        "review_rows": sum(item.rows for item in patterns.values()),
    }, current


def review_corpus(
    source: Path,
    output: Path,
    *,
    previous: Path | None = None,
    seed: Path | None = None,
    data: Path | None = None,
    expected_sha256: str | None = None,
) -> dict[str, Any]:
    """保留当前浏览行、按英雄累计原名，生成可供下一版复用的独立目录。"""
    match = _ARCHIVE.fullmatch(source.name)
    if not match:
        raise ValueError("请使用 <客户端构建号>-<语言>.csv 命名已核实的归档，例如 16.24.8476386-zh_CN.csv")
    if output.exists() or output.is_symlink():
        raise ValueError("输出已存在，请指定新的语料目录")
    if previous is not None and seed is not None:
        raise ValueError("只在首轮指定历史原名，后续请沿用上一轮目录")
    if any(output.resolve().is_relative_to(root.resolve()) for root in (seed, previous) if root is not None):
        raise ValueError("请将本轮输出放到历史原名与上一轮目录之外")
    digest = _digest(source)
    if expected_sha256 is not None and digest != expected_sha256.lower():
        raise ValueError(f"{source.name} 与给定的 SHA-256 不符")
    history: Names = {}
    prior: dict[str, Any] = {}
    before: Counter[Key] = Counter()
    if previous is not None:
        prior, before = _restore(previous, history)
    sources = prior.get("sources", {})
    if source.name in sources:
        raise ValueError("该归档名在此前轮次已使用，重算请从对应的上轮目录开始")
    sources[source.name] = digest
    summary: dict[str, Any] = {
        "schema_version": 1,
        "scope": "champion",
        "source": source.name,
        "build": match[1],
        "locale": match[2],
        "sources": sources,
        "seed": prior.get("seed"),
        "data_sha256": None,
    }
    if seed is not None:
        summary["seed"] = _seed(seed, {key[0] for key, _, _ in read_rows(source)}, history)
    plugin = None
    if data is not None:
        payload = data.read_bytes()
        try:
            plugin = EventPlugin(payload)
        except ValueError as exc:
            raise ValueError(f"增强数据包 {data.name} 无效：{exc}") from exc
        summary["data_sha256"] = hashlib.sha256(payload).hexdigest()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temporary:
        stage = Path(temporary) / "corpus"
        stage.mkdir()
        summary["counts"], current = _collect(source, stage, history, plugin)
        if _digest(source) != digest:
            raise ValueError(f"{source.name} 在采集期间发生变化")
        if previous is not None:
            summary["previous"] = prior["source"]
            summary["delta"] = _changes(stage / "changes.csv", before, current)
        summary["files"] = {p.name: _digest(p) for p in stage.iterdir()}
        (stage / "summary.json").write_bytes(
            (json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
        )
        stage.rename(output)
    return summary
