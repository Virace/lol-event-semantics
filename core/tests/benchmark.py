"""按原始 CSV 顺序比较安装包的单条、批量调用和 Web 实际资源大小。"""

import csv
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

import lol_audio_event_semantics as core


def main() -> None:
    """先载入输入再计时。每轮完整构造结果，不计 CSV 和进程间传输。"""
    archive = Path(sys.argv[1])
    with archive.open(encoding="utf-8-sig", newline="") as stream:
        events = [
            {
                "raw_event_name": row["事件原名"],
                "category": row["原始分类"],
                "scope": {"kind": "champion", "alias": row["内部名"]},
            }
            for row in csv.DictReader(stream)
        ]
    if not events:
        raise ValueError("归档为空")
    batches = [events[i : i + 1024] for i in range(0, len(events), 1024)]
    print(
        archive.name, len(events), sys.version.split()[0], core.__version__, flush=True
    )
    aliases = list(dict.fromkeys(event["scope"]["alias"] for event in events))
    tokens = list(
        dict.fromkeys(
            row["target"]
            for batch in batches
            for row in core.parse_many(batch)
            if row["target"]
        )
    )
    print("targets", len(tokens), "aliases", len(aliases), flush=True)
    modes = ["single", "batch"]
    if hasattr(core, "skill_markers"):
        modes.extend(["markers", "targets"])
    if hasattr(core, "parse_structures"):
        modes.append("structures")
    for mode in modes:
        durations = []
        for _ in range(6):
            start = time.perf_counter()
            if mode == "single":
                for event in events:
                    core.parse(event)
            elif mode == "targets":
                core.resolve_targets(tokens, aliases)
            elif mode == "structures":
                for batch in batches:
                    core.parse_structures(batch)
            else:
                parse = core.parse_many if mode == "batch" else core.skill_markers
                for batch in batches:
                    parse(batch)
            durations.append((time.perf_counter() - start) * 1000)
        print(
            "Python",
            mode,
            round(statistics.median(durations[1:]), 2),
            "ms",
            [round(x, 2) for x in durations[1:]],
            flush=True,
        )
    subprocess.run(
        ["node", str(Path(__file__).with_suffix(".mjs")), *sys.argv[2:]],
        input=json.dumps([events, tokens, aliases], ensure_ascii=False).encode(),
        check=True,
    )


if __name__ == "__main__":
    main()
