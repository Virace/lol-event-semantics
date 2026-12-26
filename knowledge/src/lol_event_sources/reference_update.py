"""参考候选的离线与在线更新入口。"""

from __future__ import annotations

import argparse
import sys
from contextlib import ExitStack
from pathlib import Path

from .advisory_lock import advisory_file_lock
from .online_sources import prepare_online_reference_sources
from .reference_ingestion import import_local_reference
from .reference_source import SUPPORTED_LANGUAGES, main_version
from .wad_source import DEFAULT_REGION


def parse_args(knowledge: Path, argv: list[str] | None) -> argparse.Namespace:
    """相对路径由调用方指定，默认输出和采集缓存位于仓库 dist。"""

    parser = argparse.ArgumentParser(description="从核验后的来源生成独立 reference 候选，累计源只读。")
    parser.add_argument("--reference-root", type=Path, default=knowledge / "reference", help="只读累计合集")
    parser.add_argument("--output-root", type=Path, help="不存在的新候选目录，默认 dist/reference/<主版本>")
    parser.add_argument("--game-version", required=True, help="目标 GAME 主版本，例如 16.24")
    parser.add_argument("--data-dragon-version", help="Data Dragon 精确版本，例如 16.24.1")
    parser.add_argument("--languages", nargs="+", choices=SUPPORTED_LANGUAGES, default=SUPPORTED_LANGUAGES)
    parser.add_argument("--overrides-root", type=Path, default=knowledge / "overrides", help="人工昵称表目录")
    parser.add_argument("--game-data-root", type=Path, help="含 metadata.json 和 global 的本地快照")
    parser.add_argument("--data-dragon-root", type=Path, help="包含版本目录的 Data Dragon 缓存")
    parser.add_argument("--hero-list-root", type=Path, help="含 hero_list.json 的可选本地目录")
    parser.add_argument("--online", action="store_true", help="在线获取本轮双语来源")
    parser.add_argument("--cache-root", type=Path, help="在线采集工作目录，默认共用 dist/collection 下的 cache")
    parser.add_argument("--snapshot-revision", help="在线读取历史大厅快照的完整提交 SHA")
    parser.add_argument("--region", help="在线解析 GAME 与 LCU 的区服，默认 OC1")
    args = parser.parse_args(argv)
    if "en_US" not in args.languages:
        parser.error("--languages 必须包括 en_US")
    if args.online:
        if args.game_data_root or args.data_dragon_root or args.hero_list_root:
            parser.error("--online 不能同时指定本地来源")
        if args.region and args.snapshot_revision:
            parser.error("历史快照不解析 live 区服，请单独指定 --snapshot-revision")
    else:
        if args.cache_root or args.snapshot_revision or args.region:
            parser.error("--cache-root、--snapshot-revision 和 --region 需要 --online")
        if not args.game_data_root or not args.data_dragon_root or not args.data_dragon_version:
            parser.error("离线模式需要 --game-data-root、--data-dragon-root 和 --data-dragon-version")
    return args


def _check_destination(path: Path, inputs: list[Path]) -> None:
    """输出、在线缓存与各输入目录不能互相包含。"""

    target = path.resolve()
    for source in inputs:
        base = source.resolve()
        if target.is_relative_to(base) or base.is_relative_to(target):
            raise ValueError(f"输出或缓存目录与只读输入重叠：{path}，{source}")


def main(knowledge: Path, argv: list[str] | None = None) -> int:
    """只发布一个完整新候选，保留已验证的在线缓存供离线复核。"""

    args = parse_args(knowledge, argv)
    try:
        series = main_version(args.game_version)
        if args.game_version != series:
            raise ValueError("--game-version 需使用主版本，例如 16.24")
        dist = knowledge.parent / "dist"
        target = args.output_root or dist / "reference" / series
        sources = [knowledge, args.reference_root, args.overrides_root]
        sources.extend(p for p in (args.game_data_root, args.data_dragon_root, args.hero_list_root) if p is not None)
        _check_destination(target, sources)
        if target.exists() or target.is_symlink():
            raise FileExistsError(f"候选目录已存在，请指定新的 --output-root：{target}")
        if not (args.reference_root / "manifest.yaml").is_file():
            raise ValueError(f"找不到累计参考清单：{args.reference_root}")
        languages = tuple(language for language in SUPPORTED_LANGUAGES if language in args.languages)
        with ExitStack() as stack:
            if args.online:
                work = args.cache_root or dist / "collection"
                _check_destination(work, [*sources, target])
                _check_destination(work / "cache", [*sources, target])
                work.mkdir(parents=True, exist_ok=True)
                stack.enter_context(advisory_file_lock(work / ".collection.lock"))
                online = prepare_online_reference_sources(
                    cache_root=work / "cache",
                    game_version=series,
                    data_dragon_version=args.data_dragon_version,
                    languages=languages,
                    region=args.region or DEFAULT_REGION,
                    snapshot_revision=args.snapshot_revision,
                )
                args.game_data_root = online.game_data_root
                args.data_dragon_root = online.data_dragon_root
                args.data_dragon_version = online.data_dragon_version
                args.hero_list_root = online.hero_list_root
                print(f"GAME {online.game_data_root}")
                print(f"Data Dragon {online.data_dragon_version} {online.data_dragon_root}")
                if online.hero_list_root:
                    print(f"腾讯 {online.hero_list_version} {online.hero_list_root}")
            collection = import_local_reference(
                reference_root=args.reference_root,
                game_data_root=args.game_data_root,
                data_dragon_root=args.data_dragon_root,
                game_version=series,
                data_dragon_version=args.data_dragon_version,
                languages=languages,
                hero_list_root=args.hero_list_root,
                overrides_root=args.overrides_root,
            )
        collection.write(target)
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
        print(f"参考更新失败：{exc}", file=sys.stderr)
        return 1
    print(f"候选目录 {target}")
    print(" ".join(f"{group}={count}" for group, count in collection.entity_counts().items()))
    return 0
