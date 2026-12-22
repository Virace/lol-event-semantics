"""将冻结工程的逻辑目录接到仓库内唯一的知识库和交付目录。"""

import os
from pathlib import Path


def prepare() -> None:
    """核对全部目标后只补缺少的目录链接，绝不替换已有文件。"""
    root = Path(__file__).resolve().parent
    repo = root.parent
    sources = {key: repo / "knowledge" / key for key in ("raw", "rules", "reference", "overrides")}
    sources["dist"] = repo / "dist"
    pending = []
    for key, source in sources.items():
        if source.resolve() != source or (key != "dist" and not source.is_dir()):
            raise ValueError(f"请检查实际目录 {source}")
        link = root / key
        if link.is_symlink() or link.is_junction() or link.exists():
            if not link.is_dir() or link.resolve() != source:
                raise ValueError(f"请核实已有路径 {link}，预期指向 {source}")
        else:
            pending.append((link, source))

    sources["dist"].mkdir(exist_ok=True)
    for link, source in pending:
        if os.name == "nt":
            # CPython 的目录联接不要求开启 Windows 开发者模式。
            import _winapi

            _winapi.CreateJunction(str(source), str(link))
        else:
            link.symlink_to(os.path.relpath(source, root), target_is_directory=True)
        if link.resolve(strict=True) != source:
            raise OSError(f"目录链接未生效 {link}")


if __name__ == "__main__":
    prepare()
