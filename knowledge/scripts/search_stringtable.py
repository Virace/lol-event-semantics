"""按关键词检索同一 GAME 的中英字符串表。"""

import argparse
import sys
from pathlib import Path

from lol_event_sources.rst_stringtable import live_pair, read_pair
from lol_event_sources.wad_source import DEFAULT_REGION


def main() -> int:
    """仅展示同键原文，不把关键词命中写回术语或生成包。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("keywords", nargs="+", help="中英文关键词，不区分大小写")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--online", action="store_true", help="按当前 GAME 和 LCU 解析双语来源")
    mode.add_argument("--localized-root", type=Path, help="已有双语原件目录，默认 dist/sources/stringtable")
    parser.add_argument("--region", help="在线采集区服，默认 OC1")
    parser.add_argument("--cache-root", type=Path, help="在线工作目录，默认 dist/collection")
    parser.add_argument("--limit", type=int, default=8, help="每个关键词最多列出的同键对照条数")
    args = parser.parse_args()
    if not args.online and (args.region or args.cache_root):
        parser.error("--region 和 --cache-root 仅供 --online 使用")
    if args.limit < 0 or any(not term.strip() for term in args.keywords):
        parser.error("关键词不能为空，--limit 不得为负")
    dist = Path(__file__).resolve().parents[2] / "dist"
    try:
        if args.online:
            root, tables = live_pair(args.cache_root or dist / "collection", args.region or DEFAULT_REGION)
        else:
            root = args.localized_root or dist / "sources/stringtable"
            tables = read_pair(root)
        zh, en = tables.chinese.entries, tables.english.entries
        version = f"GAME {tables.game_version} / {tables.game_id}" if tables.game_id else "无来源清单，请另核版本"
        print(f"{version}  中文 {len(zh):,}  英文 {len(en):,}  共有键 {len(zh.keys() & en.keys()):,}")
        print(root)
        for term in args.keywords:
            zh_count, en_count, keys = tables.lookup(term)
            print(f"{term}  中文命中 {zh_count}  英文命中 {en_count}")
            for key in keys[: args.limit]:
                print(f"  {key:010x}  {zh.get(key, '〈缺键〉')!r} / {en.get(key, '〈缺键〉')!r}")
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"字符串表核对失败，{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
