# /// script
# requires-python = ">=3.12"
# dependencies = ["ruamel.yaml==0.19.1"]
# ///
"""从已核实的常规英雄 CSV 收集本版声明，保留累计原名并汇总待复核结构。"""

import argparse
import csv
import sys
from pathlib import Path


def main() -> int:
    """成功后输出本轮统计与可供下次对照的目录。"""
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="常规英雄归档，名称为 <客户端构建号>-<语言>.csv")
    parser.add_argument("--sha256", help="来自原导出方的 CSV 摘要")
    prior = parser.add_mutually_exclusive_group()
    prior.add_argument("--previous", type=Path, help="上一轮已生成的语料目录")
    prior.add_argument("--seed", type=Path, help="首轮可从指定 knowledge 目录读取历史英雄原名")
    parser.add_argument("--data", type=Path, help="用此增强包查未解释的结构，省略时只查新增原名")
    parser.add_argument("--output-dir", type=Path, help="新的输出目录，默认 dist/corpus/<归档名>")
    args = parser.parse_args()
    output = args.output_dir or root.parent / "dist/corpus" / args.source.stem
    sys.path.insert(0, str(root / "src"))
    from lol_event_enhancement.corpus import review_corpus

    try:
        result = review_corpus(
            args.source, output, previous=args.previous, seed=args.seed, data=args.data, expected_sha256=args.sha256
        )
    except (OSError, csv.Error, ValueError) as exc:
        print(f"语料复核失败，请核对来源和目录（{exc}）", file=sys.stderr)
        return 1
    counts = result["counts"]
    print(
        f"{args.source.name}  浏览行 {counts['rows']:,}，声明 {counts['declarations']:,}，"
        f"新原名 {counts['new_names']:,}，累计原名 {counts['cumulative_names']:,}，待查结构 {counts['review_patterns']:,}"
    )
    if delta := result.get("delta"):
        print(
            f"共有声明 {delta['shared']:,}，新增 {delta['added']:,}，未再见 {delta['absent']:,}，"
            f"重数变化 {delta['multiplicity_changed']:,}"
        )
    print(output / "summary.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
