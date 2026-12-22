# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""在一份或两份常规英雄事件明细上复核翻译和同名区分效果。"""

import argparse
import csv
import sys
from pathlib import Path


def main() -> int:
    """只使用本地读取器和明细表，成功后显示各版的实际变化。"""
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path, nargs="+", help="已确认常规英雄范围的 CSV，最多两份")
    parser.add_argument("--data", type=Path, default=root.parent / "dist/plugin/zh_CN.json", help="待测中文包")
    parser.add_argument("--output-dir", type=Path, default=root.parent / "dist/plugin-reports/current", help="报告目录")
    args = parser.parse_args()
    sys.path.insert(0, str(root / "src"))
    from lol_event_enhancement.event_plugin_report import report_plugin

    try:
        result = report_plugin(args.data, args.sources, args.output_dir)
    except (OSError, csv.Error, ValueError) as exc:
        print(f"复核失败，请检查输入和报告目录（{exc}）", file=sys.stderr)
        return 1
    for item in result["sources"]:
        counts = item["media"]
        print(
            f"{item['source']}  关联媒体行 {counts['linked_rows']:,}，有说明 {counts['hits']:,}，"
            f"新分开 {counts['newly_distinct']:,}，失去区分 {counts['lost_distinction']:,}，"
            f"与基础槽位不一致 {counts['slot_disagreements']:,}"
        )
    if shared := result.get("shared"):
        print(f"共有声明 {shared['declarations']:,}，结果不一致 {shared['different_results']:,}")
    print(args.output_dir / "summary.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
