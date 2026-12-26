# 长期语义增强

从[共享语料](../knowledge/README.md)核实具体语义，逐步承接旧工程中有用的解释能力。验证通用结构时保留反例，按[内核演进规则](../docs/PROJECT_DIRECTION.md#从增强中发现新的大类)提出分类变更。插件本身只补充解释，独立更新，基础解析不必加载它。

以下命令从仓库根目录运行。

## 单独构建与复核事件翻译插件

```powershell
uv run --python 3.15 enhancement/scripts/build_event_plugin.py
```

脚本用内联依赖声明单独加载 `ruamel.yaml`。构建时从本地参考和[选词文件](data/event-plugin.yaml)生成 `dist/plugin/zh_CN.json`、`zh_CN.manifest.json` 和可独立运行的 `event_plugin.py`。数据与清单按内容摘要保存在 `dist/plugin/revisions/`。[使用方法](../docs/EVENT_PLUGIN.md#加载更新与卸载)说明如何核对新包并回退到已知可用的修订。

需要核对新参考时，按[候选试构建](../docs/REFERENCE.md#用候选试构建增强包)同时指定 `--reference-root` 和 `--output-dir`。当前包保持不变。

有一份或两份常规英雄明细时，使用 [report_event_plugin.py](scripts/report_event_plugin.py) 复查旧标题、阶段和同名分组。只需标准库和已经构建的数据。以下使用本机留存的原始归档。

```powershell
uv run --python 3.15 enhancement/scripts/report_event_plugin.py dist/plugin-reports/16.22.8348910-en_US.csv dist/plugin-reports/16.24.8476386-zh_CN.csv
```

默认生成 `dist/plugin-reports/current/summary.json` 和同名 CSV。也可以用 `--data` 指定测试包，用 `--output-dir` 另存结果。[输入列与比较方法](../docs/EVENT_PLUGIN.md#验证一次更新)说明了如何保留基准明细。

## 复核新一版语料

用 [review_corpus.py](scripts/review_corpus.py) 保留原始声明和未关联媒体的行，按英雄累计原名。提供上一轮目录可查新增、未再见及重数变化的声明。再传入待测包即可核对仍未解释的整名结构。命令和两份归档的对照数字见[语料复核](../docs/CORPUS.md)。
