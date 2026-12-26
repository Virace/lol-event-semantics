"""将本轮常规英雄原名对照浏览归档，不把累计历史当成本版声明。"""

from __future__ import annotations

import csv
import hashlib
import re
from collections import Counter
from io import BytesIO, TextIOWrapper
from pathlib import Path
from typing import Any

from .collection import file_digest, read_object

type Collected = dict[str, tuple[str, set[str]]]


def compare_corpus(root: Path, collected: Collected, output: Path) -> dict[str, Any]:
    """只比较两边都见到的英雄，原名逐字匹配，保留归档重数和单边范围。"""
    summary = read_object(root / "summary.json")
    try:
        source = summary["source"]
        digest = summary["sources"][source]
        rows_digest = summary["files"]["rows.csv"]
        counts = summary["counts"]
        if (
            summary["schema_version"] != 1
            or summary["scope"] != "champion"
            or not isinstance(source, str)
            or not re.fullmatch(r"[0-9a-f]{64}", digest)
            or not isinstance(counts, dict)
        ):
            raise ValueError("需要常规英雄语料的完整来源记录")
    except (KeyError, TypeError) as exc:
        raise ValueError("无法核实语料来源，请指定 review_corpus.py 的输出目录") from exc

    # 同一份字节既用于校验也用于计数，拒绝将旧摘要与变化后的内容拼在一起。
    payload = (root / "rows.csv").read_bytes()
    if hashlib.sha256(payload).hexdigest() != rows_digest:
        raise ValueError("归档声明与语料摘要不符")
    archive: dict[str, Counter[str]] = {}
    try:
        with TextIOWrapper(BytesIO(payload), encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            fields = reader.fieldnames or []
            if len(set(fields)) != len(fields) or not {"内部名", "事件原名"}.issubset(fields):
                raise ValueError("归档缺少内部名、事件原名或表头重复")
            for row in reader:
                actor, name = row["内部名"], row["事件原名"]
                if (
                    None in row
                    or None in row.values()
                    or not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", actor)
                    or not name
                    or "tft" in actor.lower()
                    or "tft" in name.lower()
                ):
                    raise ValueError(f"归档第 {reader.line_num} 行的身份或范围无效")
                if actor not in archive:
                    archive[actor] = Counter()
                archive[actor][name] += 1
    except csv.Error as exc:
        raise ValueError("语料声明表已损坏") from exc
    if sum(items.total() for items in archive.values()) != counts.get("rows") or sum(
        len(items) for items in archive.values()
    ) != counts.get("names"):
        raise ValueError("归档声明或原名数量与语料记录不符")

    observed = {alias.lower(): alias for alias in collected}
    archived = {alias.lower(): alias for alias in archive}
    if len(observed) != len(collected) or len(archived) != len(archive):
        raise ValueError("忽略大小写后英雄内部名有歧义")
    shared = observed.keys() & archived.keys()
    if not shared:
        raise ValueError("采集和归档没有可对照的常规英雄，请核对范围")
    result: dict[str, dict[str, Any]] = {}
    with output.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("英雄 ID", "采集内部名", "归档内部名", "事件原名", "采集可见", "归档行数"))
        for key in sorted(shared):
            actor, alias = observed[key], archived[key]
            identifier, names = collected[actor]
            rows = archive[alias]
            result[identifier] = {
                "alias": actor,
                "archive_alias": alias,
                "archive_rows": rows.total(),
                "shared": len(names & rows.keys()),
                "collection_only": len(names - rows.keys()),
                "archive_only": len(rows.keys() - names),
            }
            for name in sorted(names ^ rows.keys()):
                writer.writerow((identifier, actor, alias, name, "是" if name in names else "否", rows[name]))
    return {
        "source": source,
        "source_sha256": digest,
        "rows_sha256": rows_digest,
        "differences_sha256": file_digest(output),
        "entities": result,
        "collection_only_actors": sorted(observed[key] for key in observed.keys() - shared),
        "archive_only_actors": sorted(archived[key] for key in archived.keys() - shared),
        "counts": {
            field: sum(row[field] for row in result.values())
            for field in ("archive_rows", "shared", "collection_only", "archive_only")
        },
    }
