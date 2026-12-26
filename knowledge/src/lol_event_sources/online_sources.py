"""将参考来源整理为可离线回读的文件。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .data_dragon_source import download_data_dragon_subset
from .game_data_source import GAME_LOCALES, GameDataSnapshot, download_game_data_snapshot_subset
from .http_fetch import fetch_bytes
from .reference_source import SUPPORTED_LANGUAGES, Fetcher, assert_main_versions_match, main_version
from .tencent_hero_list_source import download_hero_list
from .wad_source import DEFAULT_REGION, resolve_pair


@dataclass(frozen=True, slots=True)
class OnlineReferenceSources:
    """同一补丁下各来源的本地路径和实际版本。"""

    game_data_root: Path
    data_dragon_root: Path
    data_dragon_version: str
    hero_list_root: Path | None
    hero_list_version: str | None


def prepare_online_reference_sources(
    *,
    cache_root: Path,
    game_version: str,
    languages: tuple[str, ...] = SUPPORTED_LANGUAGES,
    region: str = DEFAULT_REGION,
    snapshot_revision: str | None = None,
    data_dragon_version: str | None = None,
    fetcher: Fetcher = fetch_bytes,
) -> OnlineReferenceSources:
    """现场模式复用采集器解析的 LCU 来源，旧快照只能显式指定完整提交。"""

    if data_dragon_version is not None:
        assert_main_versions_match(game_version, data_dragon_version)
    if snapshot_revision is None:
        from .lcu_catalog import prepare_lcu_catalog

        pair = resolve_pair(region, work_dir=cache_root / "resolver")
        assert_main_versions_match(game_version, pair.game_version, "live GAME")
        game_root = prepare_lcu_catalog(
            cache_root, pair, reference=True, locales=tuple(GAME_LOCALES[lang] for lang in languages)
        )
        snapshot = GameDataSnapshot.open(game_root, game_version)
        if not pair.lcu_id or snapshot.lcu_manifest_id != pair.lcu_id:
            raise ValueError("参考资料与本轮 LCU manifest 不一致")
    else:
        game_root = cache_root / "catalogs" / snapshot_revision
        download_game_data_snapshot_subset(
            output_root=game_root,
            game_version=game_version,
            revision=snapshot_revision,
            languages=languages,
            fetcher=fetcher,
        )

    dragon_root = cache_root / "data-dragon"
    selected = download_data_dragon_subset(
        output_root=dragon_root,
        game_version=game_version,
        version=data_dragon_version,
        languages=languages,
        fetcher=fetcher,
    )
    hero_root = None
    hero_version = None
    if "zh_CN" in languages:
        hero_root = cache_root / "hero-list" / main_version(game_version)
        hero_version = download_hero_list(output_root=hero_root, game_version=game_version, fetcher=fetcher)
    return OnlineReferenceSources(game_root, dragon_root, selected, hero_root, hero_version)
