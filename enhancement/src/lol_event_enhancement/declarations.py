"""常规英雄归档的声明身份、分组和逐行校验。"""

import csv
from collections.abc import Iterator
from pathlib import Path

DECLARATION = ("内部名", "原始分类", "事件原名", "事件哈希")
_DISPLAY = ("声明皮肤序号", "媒体类型", "基础分类", "基础说明", "已有对象")
_GROUP = ("内部名", "原始分类", *_DISPLAY)
FIELDS = (*DECLARATION, *_DISPLAY, "关联位置数")
Key = tuple[str, ...]
Row = dict[str, str]


def read_rows(path: Path) -> Iterator[tuple[Key, Key, Row]]:
    """按原顺序逐行读取，空列、重复列和截断行不能悄悄改变比较口径。"""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        fields = reader.fieldnames or []
        if len(fields) != len(set(fields)) or not set(FIELDS).issubset(fields):
            raise ValueError(f"{path.name} 缺少必要列或列名重复，请检查常规英雄明细表头")
        for row in reader:
            if None in row or None in row.values() or not all(row[k] for k in DECLARATION):
                raise ValueError(f"{path.name} 第 {reader.line_num} 行的声明或列数不完整")
            if not row["关联位置数"].isascii() or not row["关联位置数"].isdigit():
                raise ValueError(f"{path.name} 第 {reader.line_num} 行的关联位置数无效")
            key = tuple(row[k] for k in DECLARATION)
            group = tuple(row[k] for k in _GROUP) if int(row["关联位置数"]) else ()
            yield key, group, row
