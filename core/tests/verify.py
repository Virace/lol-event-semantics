"""从已安装的双绑定逐行核对样例，可选用接入前的 LAU 和原始英雄归档作独立对照。"""

import argparse
import csv
import hashlib
import json
import subprocess
import sys
from collections.abc import Callable
from importlib.metadata import distribution
from pathlib import Path
from typing import Any

import lol_audio_event_semantics as core

HERE = Path(__file__).resolve().parent


def verify_distribution() -> None:
    """从实际安装的 wheel 检查许可元数据和正文，包括从 sdist 重建的 wheel。"""
    package = distribution("lol-audio-event-semantics")
    assert package.version == core.__version__
    assert package.metadata["License-Expression"] == "AGPL-3.0-only"
    readme = (HERE.parent / "python/README.md").read_text(encoding="utf-8")
    # 不同 CPython 对 Description 的映射不同，直接比较 METADATA 空行后的原文。
    metadata = package.read_text("METADATA")
    assert metadata and metadata.partition("\n\n")[2].strip() == readme.strip()
    notices = {
        path.name: path
        for path in package.files or []
        if path.parent.name == "licenses"
    }
    for name in ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES"):
        source = (
            HERE.parents[1] if name != "THIRD_PARTY_NOTICES" else HERE.parent / "python"
        )
        assert notices[name].read_text(encoding="utf-8") == (source / name).read_text(
            encoding="utf-8"
        ), name


def verify_archive(path: Path, web: Callable[[object], Any]) -> None:
    """按原始顺序比对基础字段，包括未关联媒体、同名和空标记。"""
    from itertools import batched

    from lol_audio_unpack.lookup.labels import classify, group_id
    from lol_audio_unpack.lookup.search import skill_marker

    digest = hashlib.sha256()
    count = without_marker = excluded = other = 0
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for batch in batched(csv.DictReader(stream), 1024):
            events: list[core.Event] = [
                {
                    "raw_event_name": row["事件原名"],
                    "category": row["原始分类"],
                    "scope": {"kind": "champion", "alias": row["内部名"]},
                }
                for row in batch
            ]
            results = core.parse_many(events)
            browser = web(events)
            markers = [result["marker"] for result in results]
            assert markers == core.skill_markers(events) == web({"markers": events})
            assert core.parse_structures(events) == web({"structures": events})
            for row, event, result, wasm in zip(
                batch, events, results, browser, strict=True
            ):
                count += 1
                alias, name, category = (
                    row["内部名"],
                    event["raw_event_name"],
                    event["category"],
                )
                hint = classify(name, category, alias)
                match = skill_marker(name, alias)
                slot = hint.tag if hint.tag in {"P", "Q", "W", "E", "R"} else ""
                fields = [
                    hint.tag,
                    hint.detail,
                    hint.target,
                    group_id(hint.tag, alias),
                    slot,
                    match.groupdict() if match else None,
                ]
                actual = [
                    result[key]
                    for key in ("tag", "detail", "target", "group", "slot", "marker")
                ]
                if (
                    name != result["raw_event_name"]
                    or fields != actual
                    or result != wasm
                ):
                    raise AssertionError((path.name, count, name, fields, result, wasm))
                without_marker += int(bool(slot) and not match)
                excluded += int(result["excluded"] is not None)
                other += int(result["tag"] == "other" and result["excluded"] is None)
                values = [alias, category, name, row["事件哈希"], *actual]
                digest.update(
                    (
                        json.dumps(
                            values,
                            ensure_ascii=False,
                            sort_keys=True,
                            separators=(",", ":"),
                        )
                        + "\n"
                    ).encode()
                )
    if not count:
        raise ValueError(f"{path.name} 没有声明")
    print(
        path.name,
        count,
        without_marker,
        digest.hexdigest(),
        "excluded",
        excluded,
        "other",
        other,
        flush=True,
    )


def verify_samples(web: Callable[[object], Any] | None = None) -> None:
    """按固定样例核对 Python，联合复核时逐项对照同一内核的 Web 包。"""
    fixtures = json.loads((HERE / "fixtures/baseline.json").read_bytes())
    events = [case["input"] for case in fixtures]
    expected = [
        dict(case["expected"], raw_event_name=case["input"]["raw_event_name"])
        for case in fixtures
    ]
    assert core.CORE_VERSION and core.PROTOCOL == 1
    groups = [("dialogue", True), ("item", True), ("item", False)]
    labels = [core.group_id(*pair) for pair in groups]
    assert labels == ["interaction", "match", "gameplay"]
    assert core.parse_many([]) == []
    assert core.parse(events[0]) == expected[0]
    assert core.parse_many(events) == expected
    assert core.skill_markers(events) == [row["marker"] for row in expected]
    structures = json.loads((HERE / "fixtures/structures.json").read_bytes())
    inputs = [row["input"] for row in structures]
    parsed = [
        dict(row["expected"], raw_event_name=row["input"]["raw_event_name"])
        if row["expected"] is not None
        else None
        for row in structures
    ]
    excluded = [event for event, row in zip(events, expected) if row["excluded"]]
    assert core.parse_structures(excluded) == [None] * len(excluded)
    assert core.parse_structures(inputs) == parsed
    if web:
        assert web({"structures": inputs}) == parsed
        assert web({"groups": groups}) == labels
        assert web([]) == []
        assert web(events[0]) == expected[0]
        assert web(events) == expected
        assert web({"markers": events}) == [row["marker"] for row in expected]
    for case in json.loads((HERE / "fixtures/targets.json").read_bytes()):
        actual = core.resolve_targets(case["tokens"], case["aliases"])
        assert actual == case["expected"], case
        if web:
            assert web({"tokens": case["tokens"], "aliases": case["aliases"]}) == actual
    # 扩容前后的原名、中文主体和标记必须逐字保留，旧结果不引用复用区。
    alias = "\ufeff测试🎧"
    event = {
        "raw_event_name": f"Play_vo_{alias}Skin01_{alias}QCast",
        "category": "测试",
        "scope": {"kind": "champion", "alias": alias},
    }
    long_name = "空\0🎧" * 40000
    long_row = dict(event, raw_event_name=long_name, scope={"kind": "unknown"})
    batch = [event, long_row, events[0], event]
    rows = core.parse_many(batch)
    markers = core.skill_markers(batch)
    assert markers == [row["marker"] for row in rows]
    if web:
        assert rows == web(batch)
        assert markers == web({"markers": batch})
    assert rows[0] == rows[-1] and rows[2] == expected[0]
    assert rows[0]["marker"] == {
        "action": "Play",
        "kind": "vo",
        "subject": alias + "Skin01",
        "marker": alias + "Q",
        "slot": "Q",
    }
    assert rows[1]["raw_event_name"] == long_name and rows[1]["marker"] is None
    for bad in (
        dict(event, extra=True),
        dict(event, scope={"kind": "map", "alias": alias}),
        dict(event, raw_event_name="\ud800"),
        dict(event, category=None),
        {"raw_event_name": "", "category": ""},
    ):
        invalid = [events[0], bad]
        for parse in (core.parse_many, core.parse_structures):
            try:
                parse(invalid)
            except (ValueError, TypeError):
                pass
            else:
                raise AssertionError(f"{parse.__name__} 未拒绝错误声明 {bad!r}")
        if web:
            assert web({"reject": invalid}) is True
    assert core.parse(events[0]) == expected[0]
    if web:
        assert web(events[0]) == expected[0]
    print(
        core.__version__,
        core.CORE_VERSION,
        core.PROTOCOL,
        len(events),
        "fixtures",
        len(structures),
        "structures",
        flush=True,
    )


def main() -> None:
    """只读核对安装包。归档对照使用仍有独立分类函数的 LAU 源码。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path, nargs="*")
    parser.add_argument(
        "--lau-source", type=Path, help="接入内核前的 LAU 源码根，含 lol_audio_unpack"
    )
    parser.add_argument(
        "--python-only", action="store_true", help="仅复核 Python 安装包"
    )
    args = parser.parse_args()
    if args.python_only and args.archives:
        parser.error("真实归档对照需要同时安装 Python 和 Web 包")
    if args.lau_source:
        if not (args.lau_source / "lol_audio_unpack/lookup/labels.py").is_file():
            parser.error("--lau-source 缺少 LAU 的独立分类实现")
        sys.path.insert(0, str(args.lau_source.resolve()))
    verify_distribution()
    if args.python_only:
        verify_samples()
        return
    with subprocess.Popen(
        ["node", str(HERE / "consumer.mjs")],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as proc:
        assert proc.stdin and proc.stdout
        writer, reader = proc.stdin, proc.stdout

        def web(data: object) -> Any:
            """在同一实例上分批调用，覆盖内存增长后的继续读取。"""
            writer.write(json.dumps(data).encode() + b"\n")
            writer.flush()
            return json.loads(reader.readline())

        assert json.loads(reader.readline()) == [core.CORE_VERSION, core.PROTOCOL]
        verify_samples(web)
        for path in args.archives:
            verify_archive(path, web)
    if proc.returncode:
        raise SystemExit(proc.returncode)


if __name__ == "__main__":
    main()
