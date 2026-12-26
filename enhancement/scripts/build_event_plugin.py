# /// script
# requires-python = ">=3.12"
# dependencies = ["ruamel.yaml==0.19.1"]
# ///
"""构建独立的中文事件翻译插件。"""

import argparse
import sys
from pathlib import Path


def main() -> int:
    """在当前仓库生成数据与读取器，输入有误时保留原有数据。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-root", type=Path, help="用本轮参考候选试构建，须同时指定 --output-dir")
    parser.add_argument("--output-dir", type=Path, help="新的试构建目录，须同时指定 --reference-root")
    args = parser.parse_args()
    if (args.reference_root is None) != (args.output_dir is None):
        parser.error("试构建需同时指定 --reference-root 和 --output-dir")
    # 独立运行只安装 YAML 解析器，从脚本所在仓库取源码，不要求安装 V1 项目。
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "src"))
    from lol_event_enhancement.event_plugin_build import build_plugin, preview_plugin

    try:
        if args.reference_root is None:
            path = build_plugin(root)
        else:
            path = preview_plugin(root, args.reference_root, args.output_dir)
    except (OSError, ValueError) as exc:
        print(f"插件构建失败，请检查源文件与输出目录（{exc}）", file=sys.stderr)
        return 1
    print(f"已生成 {path}（{path.stat().st_size:,} 字节）、修订清单与独立读取器 event_plugin.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
