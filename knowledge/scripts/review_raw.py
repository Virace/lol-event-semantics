"""离线复核一轮采集并生成累计原名候选。"""

import argparse
import sys
from pathlib import Path

from lol_event_sources.raw_update import review_raw


def main() -> int:
    """只把结果写到新的候选目录。"""
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("round", type=Path, help="collect_raw_events.py 输出的 rounds/<轮次 ID>")
    parser.add_argument("--base", type=Path, default=root / "knowledge/raw", help="累计原名目录或上轮候选")
    parser.add_argument("--corpus", type=Path, help="用 review_corpus.py 的逐行归档对照本轮常规英雄原名")
    parser.add_argument("--output-dir", type=Path, help="默认 dist/raw-review/<轮次 ID>")
    args = parser.parse_args()
    output = args.output_dir or root / "dist/raw-review" / args.round.resolve().name
    try:
        result = review_raw(args.round, args.base, output, corpus=args.corpus)
    except (OSError, ValueError) as exc:
        print(f"原名复核失败，{exc}", file=sys.stderr)
        return 1
    print(f"按实体统计，本轮 {result['observed']}，新增 {result['added']}，累计 {result['cumulative']}")
    if comparison := result.get("comparison"):
        counts = comparison["counts"]
        print(
            f"对照 {comparison['source']} 的 {len(comparison['entities'])} 名英雄，"
            f"共有原名 {counts['shared']}，仅采集 {counts['collection_only']}，仅归档 {counts['archive_only']}"
        )
    print(f"候选目录 {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
