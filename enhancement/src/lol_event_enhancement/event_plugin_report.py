"""用已核实的常规英雄明细离线比较插件结果、同名分组和两批声明。"""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from .event_plugin import Description, EventPlugin

_DECLARATION = ("内部名", "原始分类", "事件原名", "事件哈希")
_GROUP = ("内部名", "原始分类", "声明皮肤序号", "媒体类型", "基础分类", "基础说明", "已有对象")
_REQUIRED = {*_DECLARATION, *_GROUP, "关联位置数"}
_DETAIL = (
    "插件中文",
    "动作",
    "技能",
    "阶段",
    "变体",
    "阵营",
    "对象",
    "皮肤标记",
    "组件",
    "条件",
    "分段",
    "维度",
    "对象类型",
    "技能编号",
    "阶段编号",
    "对话搭档",
    "距离",
    "对话动作",
    "动作编号",
    "对话编号",
    "对话变体",
)
_COLUMNS = (
    "英雄",
    "内部名",
    "媒体类型",
    "基础分类",
    "基础说明",
    "已有对象",
    "基础标题",
    "基准中文",
    "插件中文",
    "组合预览",
    "变化",
    "区分效果",
    "事件原名",
    *_DETAIL[1:],
    "客户端技能槽",
    "客户端技能名",
    "两版声明",
    "原始分类",
    "事件哈希",
    "关联位置数",
    "声明皮肤序号",
)
Key = tuple[str, ...]
Row = dict[str, str]


def _rows(path: Path) -> Iterator[tuple[Key, Key, Row]]:
    """按原顺序逐行读取，空列、重复列和截断行不能悄悄改变比较口径。"""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        fields = reader.fieldnames or []
        if len(fields) != len(set(fields)) or not _REQUIRED.issubset(fields):
            raise ValueError(f"{path.name} 缺少必要列或列名重复，请检查常规英雄明细表头")
        for row in reader:
            if None in row or None in row.values() or not all(row[k] for k in _DECLARATION):
                raise ValueError(f"{path.name} 第 {reader.line_num} 行的声明或列数不完整")
            if not row["关联位置数"].isascii() or not row["关联位置数"].isdigit():
                raise ValueError(f"{path.name} 第 {reader.line_num} 行的关联位置数无效")
            key = tuple(row[k] for k in _DECLARATION)
            group = tuple(row[k] for k in _GROUP) if int(row["关联位置数"]) else ()
            yield key, group, row


def _detail(result: Description | None) -> Row:
    """只投影派生字段，保留目标类型和作用域内的所有差别。"""
    if result is None:
        return dict.fromkeys(_DETAIL, "")
    target = result.get("target", {})
    dialogue = result.get("dialogue", {})
    return {
        "插件中文": " · ".join(result["parts"]),
        "动作": result["action"],
        "技能": result.get("slot", ""),
        "阶段": result.get("phase", ""),
        "变体": result.get("variant", ""),
        "阵营": result.get("side", ""),
        "对象": target.get("alias", ""),
        "皮肤标记": result.get("skin_token", ""),
        "组件": result.get("component", ""),
        "条件": result.get("condition", ""),
        "分段": result.get("segment", ""),
        "维度": result.get("dimension", ""),
        "对象类型": target.get("kind", ""),
        "技能编号": result.get("spell_variant", ""),
        "阶段编号": result.get("phase_variant", ""),
        "对话搭档": dialogue.get("partner", ""),
        "距离": dialogue.get("distance", ""),
        "对话动作": dialogue.get("cue", ""),
        "动作编号": dialogue.get("cue_id", ""),
        "对话编号": dialogue.get("chat_id", ""),
        "对话变体": dialogue.get("take", ""),
    }


def _change(source: Row, current: Row) -> str:
    """基准可以是格式 1 的旧表、上一轮报告或完全不带翻译的宿主导出。"""
    if not source.get("插件中文"):
        return "新增" if current["插件中文"] else "未增强"
    if not current["插件中文"]:
        return "不再增强"
    if any(current[key] != source[key] for key in _DETAIL if key in source):
        return "含义或用词变化"
    return "保留"


def _base_title(row: Row) -> str:
    """使用存档中能复原的三个显示字段，保留其语言和顺序。"""
    return " · ".join(row[k] for k in ("基础分类", "基础说明", "已有对象") if row[k])


def _extra(label: str, base: str) -> str:
    """重复宿主已有的标题与未增强的行在显示上不能分开。"""
    return label if label != base else ""


@dataclass
class _Batch:
    """声明去重仅用于版本对照，浏览行的重数和顺序留在原表。"""

    path: Path
    digest: str
    results: dict[Key, Description | None] = field(default_factory=dict)
    linked: set[Key] = field(default_factory=set)
    names: dict[tuple[str, str], set[str]] = field(default_factory=lambda: defaultdict(set))
    groups: Counter[Key] = field(default_factory=Counter)
    before: Counter[Key] = field(default_factory=Counter)
    after: Counter[Key] = field(default_factory=Counter)

    def separate(self, group: Key, prior: str, current: str, counts: Counter[str]) -> str:
        """只计算原先重名的组，未增强的行不靠同组其他行消失而冒领收益。"""
        if self.groups[group] < 2:
            return ""
        counts["base_shared"] += 1
        old = self.before[(*group, prior)]
        new = self.after[(*group, current)]
        if prior and old == 1:
            counts["previous_distinct"] += 1
        if current and new == 1:
            counts["distinct"] += 1
        if prior and old == 1 and (not current or new > 1):
            counts["lost_distinction"] += 1
            return "失去区分"
        if current and new == 1 and old > 1:
            counts["newly_distinct"] += 1
            return "新分开"
        if current:
            return "组内唯一" if new == 1 else "仍同名"
        return ""


def _scan(path: Path, plugin: EventPlugin) -> _Batch:
    """实测每一行，分开保存声明身份、位置关联和前后标题的重数。"""
    batch = _Batch(path, hashlib.sha256(path.read_bytes()).hexdigest())
    for key, group, row in _rows(path):
        actor, _, name, _ = key
        result = plugin.describe({"raw_event_name": name, "scope": {"kind": "champion", "alias": actor}})
        if result and (result["raw_event_name"] != name or result["actor"] != actor):
            raise ValueError("插件返回了不属于当前声明的解释")
        if batch.results.setdefault(key, result) != result:
            raise ValueError("同一声明的解释不一致")
        client_slot = row.get("客户端技能槽", row.get("技能", ""))
        if client_slot in {"P", "Q", "W", "E", "R"} and row.get("客户端技能名"):
            batch.names[actor, client_slot].add(row["客户端技能名"])
        if group:
            batch.linked.add(key)
            batch.groups[group] += 1
            base = _base_title(row)
            batch.before[(*group, _extra(row.get("插件中文", ""), base))] += 1
            batch.after[(*group, _extra(" · ".join(result["parts"]) if result else "", base))] += 1
    if not batch.results:
        raise ValueError(f"{path.name} 没有英雄声明")
    return batch


def _write_rows(path: Path, batch: _Batch, shared: set[Key] | None) -> dict[str, Any]:
    """再次按输入顺序写出派生明细。预览只拼接本批资料内无冲突的客户端技能名。"""
    counts = Counter[str](
        rows=0,
        linked_rows=0,
        previous_hits=0,
        hits=0,
        matches_base_label=0,
        with_phase=0,
        base_shared=0,
        previous_distinct=0,
        distinct=0,
        newly_distinct=0,
        newly_distinct_with_phase=0,
        lost_distinction=0,
        slot_disagreements=0,
    )
    changes: Counter[str] = Counter()
    actions: Counter[str] = Counter()
    phases: Counter[str] = Counter()
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=_COLUMNS)
        writer.writeheader()
        for key, group, source in _rows(batch.path):
            result = batch.results[key]
            detail = _detail(result)
            prior = source.get("插件中文", "")
            current = detail["插件中文"]
            change = _change(source, detail)
            row = {k: source.get(k, "") for k in _COLUMNS}
            row.update(detail)
            base = _base_title(source)
            row["基础标题"] = base
            if row["客户端技能名"]:
                row["客户端技能槽"] = source.get("客户端技能槽", source.get("技能", ""))
            row["基准中文"] = prior
            row["变化"] = change
            row["两版声明"] = "" if shared is None else ("共有" if key in shared else "本版独有")
            effect = batch.separate(group, _extra(prior, base), _extra(current, base), counts) if group else ""
            row["区分效果"] = effect or ("与基础相同" if group and current and current == base else "")
            mismatch = row["基础分类"] in {"P", "Q", "W", "E", "R"} and row["基础分类"] != row["技能"]
            names = batch.names.get((key[0], row["技能"]))
            skill = next(iter(names)) if names and len(names) == 1 else ""
            row["组合预览"] = (current if not mismatch else "") or base or row["事件原名"]
            if skill and result and not mismatch:
                first, *rest = result["parts"]
                row["组合预览"] = " · ".join([first, skill, *rest])
            writer.writerow(row)
            counts["rows"] += 1
            if not group:
                continue
            counts["linked_rows"] += 1
            counts["previous_hits"] += bool(prior)
            changes[change] += 1
            if result:
                counts["hits"] += 1
                counts["matches_base_label"] += current == base
                actions[row["动作"]] += 1
                if row["阶段"]:
                    counts["with_phase"] += 1
                    counts["newly_distinct_with_phase"] += row["区分效果"] == "新分开"
                    phases[row["阶段"]] += 1
                if mismatch:
                    counts["slot_disagreements"] += 1
    if hashlib.sha256(batch.path.read_bytes()).hexdigest() != batch.digest:
        raise ValueError(f"{batch.path.name} 在比较期间发生变化，请用同一份明细重试")
    report: dict[str, Any] = {
        "source": batch.path.name,
        "sha256": batch.digest,
        "champions": len({key[0] for key in batch.results}),
        "declarations": len(batch.results),
        "matched_declarations": sum(bool(value) for value in batch.results.values()),
        "media": counts,
        "changes": changes,
        "actions": actions,
        "phases": phases,
    }
    if shared is not None:
        only = batch.results.keys() - shared
        report["exclusive"] = {
            "declarations": len(only),
            "hits": sum(bool(batch.results[k]) for k in only),
            "linked": len(only & batch.linked),
            "linked_hits": sum(bool(batch.results[k]) for k in only & batch.linked),
        }
    return report


def report_plugin(data: Path, sources: list[Path], output: Path) -> dict[str, Any]:
    """对一份或两份常规英雄归档生成对照，不改输入文件或宿主。

    Args:
        data: 已构建的独立 JSON 包。
        sources: 一份或两份经调用方确认范围的明细 CSV。
        output: 报告专用目录，不能覆盖原始归档。

    Returns:
        与 summary.json 一致的摘要。

    Raises:
        ValueError: 输入或输出路径不合法、数据包或明细不符合约定。
        OSError: 读写失败。
    """
    if len(sources) not in (1, 2) or len({p.name.casefold() for p in sources}) != len(sources):
        raise ValueError("请指定一份或两份文件名不同的常规英雄 CSV")
    if any(p.suffix.lower() != ".csv" for p in sources):
        raise ValueError("事件明细必须是 CSV 文件")
    destinations = [output / p.name for p in sources] + [output / "summary.json"]
    if {p.resolve() for p in destinations} & {p.resolve() for p in [data, *sources]}:
        raise ValueError("报告不能覆盖输入，请换用其他输出目录")
    payload = data.read_bytes()
    plugin = EventPlugin(payload)
    batches = [_scan(p, plugin) for p in sources]
    result: dict[str, Any] = {"data_sha256": hashlib.sha256(payload).hexdigest(), "data_bytes": len(payload)}
    shared = None
    if len(batches) == 2:
        left, right = (b.results for b in batches)
        shared = left.keys() & right.keys()
        result["shared"] = {"declarations": len(shared), "different_results": sum(left[k] != right[k] for k in shared)}
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as staging:
        root = Path(staging)
        result["sources"] = [_write_rows(root / b.path.name, b, shared) for b in batches]
        (root / "summary.json").write_bytes(
            (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
        )
        for dest in destinations:
            (root / dest.name).replace(dest)
    return result
