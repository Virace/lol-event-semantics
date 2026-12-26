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
    argparse.ArgumentParser(description=__doc__).parse_args()
    # 独立运行只安装 YAML 解析器，从脚本所在仓库取源码，不要求安装 V1 项目。
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "src"))
    from lol_event_enhancement.event_plugin_build import build_plugin

    try:
        path = build_plugin(root)
    except (OSError, ValueError) as exc:
        print(f"插件构建失败，请检查源文件与输出目录（{exc}）", file=sys.stderr)
        return 1
    print(f"已生成 dist/plugin/{path.name}（{path.stat().st_size:,} 字节）、修订清单与独立读取器 event_plugin.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
