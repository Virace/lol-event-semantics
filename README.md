# lol-event-semantics

把《英雄联盟》音频事件原名解析成可用于分类、检索和核实互动对象的结构化信息。比如 `Play_vo_AkaliSkin102_FirstEncounter3DEvelynnSkin65` 表示阿卡丽的一条初遇语音，候选对象是伊芙琳的 65 号皮肤。主款是否存在由当前客户端确认，阿卡丽自己的 102 号皮肤和目标编号分别保留。

Python 和 WebAssembly 共用一个 Rust 内核。基础解析离线运行，不需要游戏文件或词库。可选的[详细语义增强](docs/PROJECT_DIRECTION.md)能进一步解释动作、对象和阶段。显示时依次采用详细解释、基础分类和完整原名，原名始终可查。LAU 两端源码已使用 0.1.0，检索、试听与导出按[宿主入口](docs/MIGRATION.md#p4分端接入与回退)核实。线上增强尚未部署。

## 基础内核

[内核协议与示例](core/README.md) · [PyPI](https://pypi.org/project/lol-audio-event-semantics/) · [npm](https://www.npmjs.com/package/lol-audio-event-semantics-web)

| 平台 | 安装 0.1.0 | 接入方式 |
| --- | --- | --- |
| [Python](core/python/README.md) | `uv add lol-audio-event-semantics==0.1.0` | 标准 CPython 3.10+，导入 `lol_audio_event_semantics`，支持单条与批量调用 |
| [Web](core/web/README.md) | `npm install lol-audio-event-semantics-web@0.1.0` | `createCore` 加载随包 WASM，包含 ES 模块和 TypeScript 类型 |

Python 0.1.0 提供 Windows x64、Linux x86_64 和 aarch64、macOS Apple Silicon 的预编译 wheel。详见[安装说明](core/README.md#python)。

### 调用示例

```python
from lol_audio_event_semantics import parse, resolve_targets

event = {
    "raw_event_name": "Play_vo_AkaliSkin102_FirstEncounter3DEvelynnSkin65",
    "category": "Akali_Skin102_VO",
    "scope": {"kind": "champion", "alias": "Akali"},
}
row = parse(event)
print(resolve_targets([row["target"]], ["Akali", "Evelynn"]))
# [[{'kind': 'specific_skin', 'alias': 'Evelynn', 'skin': '65'}]]
```

| 需要什么 | Python | Web |
| --- | --- | --- |
| 逐行获取分类、分组、原名和对象线索 | `parse_many(events)` | `core.parseMany(events)` |
| 按当前英雄名单解析完整对象段 | `resolve_targets(tokens, aliases)` | `core.resolveTargets(tokens, aliases)` |
| 只取技能检索证据 | `skill_markers(events)` | `core.skillMarkers(events)` |

三种批量调用都保留顺序和重复行。遇到 `excluded == "tft"` 时沿用宿主原分类及分组。普通 `other` 仍可能带有待核实的对象。见[浏览器示例和字段说明](core/README.md#协议-1)。

本地源码 **0.1.1** 另提供[可选的结构解析](core/README.md#可选的结构解析)。Python 用 `parse_structures(events)`，Web 用 `core.parseStructures(events)`。例如 `Play_sfx_Annie_AnnieBasicAttack2_OnHit` 可以分别取到普通攻击、变体 `2` 和命中阶段。两端沿用协议 1 输入，已有分类、分组和检索方法返回值不变。新接口尚未发包。

### 本地构建

```powershell
# 仓库根目录。只验证 Rust 内核
cargo test --manifest-path core/Cargo.toml --locked

# 分别制作 Python 和 Web 安装包
uvx maturin@1.17.0 build --manifest-path core/python/Cargo.toml --locked --release --interpreter (uv python find 3.15) --out dist/core/python
uvx maturin@1.17.0 sdist --manifest-path core/python/Cargo.toml --out dist/core/python
aube -C core/web install --frozen-lockfile --ignore-scripts
aube -C core/web run pack:local
```

本地构建使用 uv、Cargo、`wasm32-unknown-unknown`、Node 和 Aube 2.13.0。用[安装后复核](core/README.md#安装后复核)验证独立安装包。维护者可查看[性能与体积](docs/LAU_BASELINE.md#性能与体积)。[Web](.github/workflows/core-release.yml) 和 [Python](.github/workflows/python-release.yml) 分别由 `web-vX.Y.Z` 和 `python-vX.Y.Z` 标签触发，包号独立，均可追溯到共享内核版本。

两版共 203,540 条英雄声明中，1,474 条只有分类槽位，没有技能检索标记。另有 68,855 条真实地图声明，其中 32,387 条明确排除。其余地图声明的基础分类与 LAU 一致。见[逐行复核](docs/LAU_BASELINE.md)与[分端迁移](docs/MIGRATION.md)。

| 模块 | 开发与交付 |
| --- | --- |
| [core](core/README.md) | Rust 规则和双绑定，安装包写入 `dist/core/` |
| [enhancement](enhancement/README.md) | 长期解释与选词，当前产物为 `dist/plugin/` |
| [knowledge](knowledge/README.md) | 共享源资料和独立采集工具，按轮次生成原名与参考候选 |
| [v1](v1/README.md) | 过渡期保留旧数据工程及审核记录，逐步退出 |

## 当前可用的独立插件

选中安妮时，`Play_sfx_Annie_AnnieBasicAttack2_OnHit` 可以读作「普攻2 · 命中」。换成提伯斯的攻击，不能再省掉提伯斯。原名始终可以核对和复制。

[独立事件翻译插件](docs/EVENT_PLUGIN.md)接收常规英雄内部名和完整事件名，返回中文短语和结构化字段。现阶段基础分类由宿主提供。没有文件、遇到歧义或不认识的写法，都沿用原来的显示。LAU 本体与 LAU Web 尚未接入。

### 先试两条

在本仓库根目录运行。脚本只需要一个 YAML 解析依赖，由 uv 准备。无需安装游戏、同步 V1 环境或安装本项目。这里选用 Python 3.15。

```powershell
uv run --python 3.15 enhancement/scripts/build_event_plugin.py
uv run --no-project --python 3.15 python -I -S -B dist/plugin/event_plugin.py Lulu Play_vo_Lulu_LuluW_cast3DAlly Play_vo_Lulu_LuluW_cast3DEnemy
```

结果为「W · 施放 · 友方」和「W · 施放 · 敌方」。加 `--json` 可以查看结构化结果。查询未命中时文字模式保留原名，JSON 模式输出 `null`。

将 `dist/plugin/` 中的 `event_plugin.py` 和 `zh_CN.json` 一起复制到另一程序，运行只需 Python 3.12+ 标准库。Python 可直接调用 `describe`，其他程序可用 [`--jsonl` 批量发送不同英雄的事件](docs/EVENT_PLUGIN.md#从其他程序批量查询)。升级格式 3 时先换读取器，仍可加载格式 1、2。需要[核对修订与回退](docs/EVENT_PLUGIN.md#加载更新与卸载)时一并保留同名清单和上次可用的整包。

在本机 16.24 的 86,637 行关联媒体事件中，格式 3 为 54,397 行给出中文解释。相对格式 2 新增 1,015 行，其中 1,011 行现在能从同名项中单独分出来，例如阿卡丽 E 的手里剑和二段攻击。[两版对照](docs/EVENT_PLUGIN_RESULTS.md)列出实测范围、未增强的情况和复核方法。

| 想了解什么 | 从这里开始 |
|---|---|
| 内核切换前要保住 LAU 的哪些行为 | [主仓规则、实测基线与切换条件](docs/LAU_BASELINE.md) |
| 程序怎样调用、如何处理无结果 | [插件输入输出与数据包示例](docs/EVENT_PLUGIN.md) |
| 本机两版能解释多少、哪些声音更好辨认 | [16.22 与 16.24 实测](docs/EVENT_PLUGIN_RESULTS.md) |
| 为什么不能把 Annie 从 AnnieQ 中先删掉 | [整名判定与实现边界](PROJECT_DESIGN.md#事件翻译插件) |
| 如何核查下一版的事件和资料 | [采集与累计原名](docs/COLLECTION.md) · [双语参考与查词](docs/REFERENCE.md) · [声明增量与待查结构](docs/CORPUS.md) |
| 什么值得翻译、什么时候可以不维护 | [产品目标](PRODUCT.md) · [贡献指引](CONTRIBUTING.md) |
| 如何复查旧数据集 | [V1 消费产物](CONSUMPTION.md) · [更新流程](docs/UPDATE_WORKFLOW.md) |

## V1 退出计划

原始资料、审核索引、现场采集和参考更新已迁到 [knowledge](knowledge/README.md)。内核和增强可以独立构建。旧数据集和仓外使用者按[退出清单](docs/V1_INVENTORY.md)核对，移除需另行核准。[旧操作手册](v1/README.md)用于追溯。

## 许可与来源

仓库原创代码、文档、原创数据贡献和两个发行包采用 [GNU AGPL v3 only](LICENSE)（`AGPL-3.0-only`）。[NOTICE](NOTICE) 记录 LAU 的规则来源和 **NO CLAUDE** 自愿请求。我们请求 Anthropic 及其代理方避免抓取本项目或将其用于训练、蒸馏和评测。该请求不增加许可条件，不限制使用者选择开发工具。

第三方依赖沿用各自许可，详见 [Python 随包声明](core/python/THIRD_PARTY_NOTICES)。游戏数据、名称和商标归各权利人所有，以上授权不涵盖 Riot Games 的资产。本项目由社区独立维护，与 Riot Games 无隶属或赞助关系。参见 [Riot Games 社区作品政策](https://www.riotgames.com/en/legal)。
