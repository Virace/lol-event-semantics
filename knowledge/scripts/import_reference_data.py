"""导入参考资料到新的候选目录。"""

from pathlib import Path

from lol_event_sources.reference_update import main

if __name__ == "__main__":
    raise SystemExit(main(Path(__file__).resolve().parents[1]))
