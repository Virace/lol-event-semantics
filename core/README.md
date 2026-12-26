# 英雄联盟音频事件内核

在本地对一批音频事件做基础分类。**协议 1** 一条输入对应一条结果，保留原名、顺序与重复项。两套包都由本目录的 Rust 代码构建，不读取游戏、插件、联网资源或累计词典。

注册表安装示例使用已发布的 0.1.0。当前源码是本地 0.1.1，另提供[可选的结构解析](#可选的结构解析)。Python 和 Web 包独立发版。定位问题时分别记录安装包版本、共享规则所在的内核版本以及输入输出协议号。

| 含义 | Python | Web |
| --- | --- | --- |
| 当前安装包版本 | `__version__` | `version` |
| Rust 内核版本 | `CORE_VERSION` | `coreVersion` |
| 数据协议 | `PROTOCOL` | `protocol` |

精确比对字段的消费者需接纳 `excluded` 等新增键。JS 与 WASM 必须来自同一份 tgz。

## 下游接入

### Python

标准 CPython 3.10+，无 Python 运行时依赖。用 `uv add lol-audio-event-semantics==0.1.0` 从 [PyPI](https://pypi.org/project/lol-audio-event-semantics/) 安装，导入名为 `lol_audio_event_semantics`。本地联调用 `uv add <wheel 文件路径>` 安装对应平台的 wheel。也可以按后文命令一次性验证，不修改消费工程依赖。

0.1.0 预编译 wheel 覆盖 Windows x64、Linux manylinux2014 x86_64 和 aarch64、macOS 11 及以上的 Apple Silicon。若旧版锁文件尚未收录后补的 macOS wheel，可在使用方执行 `uv lock --no-cache --upgrade-package 'lol-audio-event-semantics==0.1.0'` 并检查变更。macOS Intel 从源码构建时需准备 Rust、Cargo 和 Xcode 命令行工具。

```python
from lol_audio_event_semantics import Event, parse_many, resolve_targets, skill_markers

events: list[Event] = [
    {"raw_event_name": "Play_vo_Annie_Spell3DPCast", "category": "Annie_Base_VO",
     "scope": {"kind": "champion", "alias": "Annie"}},
    {"raw_event_name": "Play_item_3073_buffactivate", "category": "ITEMS_Global",
     "scope": {"kind": "map"}},
]
first, second = parse_many(events)
# first["slot"] == "P"，first["marker"] is None
# second["tag"] == "item"，second["group"] == "gameplay"
assert skill_markers(events) == [first["marker"], second["marker"]]
assert resolve_targets(["Wukong", "EvelynnSkin065"], ["MonkeyKing", "Evelynn"]) == [
    [{"kind": "champion", "alias": "MonkeyKing"}],
    [{"kind": "specific_skin", "alias": "Evelynn", "skin": "065"}],
]
```

`parse(event)` 返回单条结果。用 `__version__` 与 `PROTOCOL` 记录运行版本。列表优先批量传递，按位置和宿主原声明关联，禁止按名字建单值索引。

### Web / TypeScript

用 `npm install lol-audio-event-semantics-web@0.1.0` 从 [npm](https://www.npmjs.com/package/lol-audio-event-semantics-web) 安装。本地联调用 `aube add <本地包路径>/lol-audio-event-semantics-web-0.1.1.tgz`。包导出 ES 模块、声明文件和 `lol-audio-event-semantics-web/core.wasm`。示例使用 Vite 的静态资源 URL，浏览器只需加载随应用交付的这一个 WASM 文件。

```ts
import { createCore } from 'lol-audio-event-semantics-web';
import url from 'lol-audio-event-semantics-web/core.wasm?url';

const response = await fetch(url);
if (!response.ok) throw new Error(String(response.status));
const core = await createCore(await response.arrayBuffer());
const [result] = core.parseMany([{
  raw_event_name: 'Play_vo_AkaliSkin102_FirstEncounter3DEvelynnSkin65',
  category: 'Akali_Skin102_VO',
  scope: { kind: 'champion', alias: 'Akali' },
}]);
// result.target === 'EvelynnSkin65'，result.target_skin === '65'
const [candidates] = core.resolveTargets([result.target], ['Evelynn']);
// [{ kind: 'specific_skin', alias: 'Evelynn', skin: '65' }]
```

也可直接传入本地字节或已编译的 WebAssembly.Module，见 [Node 消费示例](web/README.md)。初始化一次后同步调用 `parse` 或 `parseMany`，实例提供 `version` 和 `protocol`。初始化失败时宿主保留旧入口。切换来源时废弃上一来源的异步加载结果。

## 协议 1

| 输入 | 约定 |
| --- | --- |
| raw_event_name | 完整原始字符串，保留大小写、空白、编号、未知尾部 |
| category | 原声明分类字符串。无记录用空串。不能传媒体类型或翻译后的类别 |
| scope | `{kind: "champion", alias: "Annie"}` 使用已核实的内部名，经典模式由宿主提供 prime_alias。地图和公共系统传 `{kind: "map"}`，无法判定用 `{kind: "unknown"}` |

只传上述字段，哈希、来源、语言、媒体关系和声明身份留在调用方。缺字段、额外字段或错误类型属于协议错误，整批失败，Python 抛出 `TypeError` 或 `ValueError`，Web 抛出 `TypeError`。输入字符串须能无损编码为 UTF-8。合法未知名称仍有一行。TFT/TFTM 维持宿主原处理。空列表返回空列表。

| 输出 | 使用方式 |
| --- | --- |
| raw_event_name | 与输入一致，始终可复制、检索。没有可用说明时用它作标题 |
| excluded | Python 为 `Literal["tft"] \| None`，Web 为 `'tft' \| null`。原名、原始分类或英雄内部名含 TFT（含 TFTM，忽略 ASCII 大小写）时返回 `tft`。普通未命中或仅范围未知返回空值 |
| tag / group / detail | 初始分类、分组、细节。未分类为 other / other，缺细节用空串。标签翻译和旧标签还原仍由宿主负责 |
| slot | 分类中的 P、Q、W、E、R 之一或空串 |
| marker | 检索证据或 null。保留 action、kind、subject、marker、slot 原串。省略主体时 subject 为 null。Passive 的 slot 保留完整词。按 LAU 搜索时取 marker.slot 首字母，展示证据需要主体时可从 marker.marker 去掉完整槽位后缀 |
| target / target_alias / target_skin | 未经核实的完整候选、可分离的代号和显式编号。前两项缺失为空串，编号是保留前导零的字符串或 null。组合对象仍须按完整 target 核对，不能把代号直接当成英雄 ID |

**先看排除标记，再看分类。** 比如地图 12 上分类为 `MODE_Jade_SFX` 的 `Play_sfx_tft_item_swordofthedevine_cast` 仍会被排除。此时保留宿主原来的标签、分组和检索路径。用 `groupId` 重算 TFT 标签可能丢失 `mode` 分组。

### 对象与检索

| Python | Web | 返回值 |
| --- | --- | --- |
| `resolve_targets(tokens, champion_aliases)` | `core.resolveTargets(tokens, championAliases)` | `list[list[Candidate]]` / `Candidate[][]` |
| `skill_markers(events)` | `core.skillMarkers(events)` | `list[Marker \| None]` / `(Marker \| null)[]` |

Python 接收字符串序列或事件序列，Web 接收对应的只读数组。传完整 `Analysis.target` 和同一客户端核实的英雄内部名。名单项不能含 NUL。空串、歧义和未识别的对象都返回 `[]` 占位。重复输入保留重复行，单行多英雄按首次出现顺序去重。错误类型整批失败。候选有以下三种形状。

| 形状 | 判定与后续处理 |
| --- | --- |
| `{kind: "champion", alias}` | 忽略 ASCII 大小写，保留名单拼写。`Wukong`、`Mundo` 需名单支持 `MonkeyKing`、`DrMundo`。完整名优先。连写和 Or 需要唯一完整拆分，With…Near/Far 分别核实两侧 |
| `{kind: "specific_skin", alias, skin}` | 编号保留前导零，宿主核实该版主款。缺失时不替换成原皮、炫彩或普通英雄 |
| `{kind: "skin_line" \| "region" \| "monster", key}` | 仅按完整标记识别，如 KDA、Ionia、Herald。空名单也能返回稳定键。名称及译文由宿主提供 |

两端用[同一组输入和预期](tests/fixtures/targets.json)。例如 `ABC` 在名单 `A / BC / AB / C` 下有两种拆法，返回空行。名单另含 `Abc` 时直接返回该拼写。大批量调用可先按同一名单对非空词去重，按位置回填所有原声明。

只检索技能时直接传与完整解析相同的事件序列。每行结果等于该行 `marker`，无证据时保留空值。已拿到完整结果时直接复用其标记。

例如 `Play_vo_Ekko_EkkoVOCaitlyn_OnBuffCast` 初判为 other，仍有候选 Caitlyn。由宿主按同版本名单确认后才能改为 dialogue。此时 Python 用 `group_id("dialogue", True)`，Web 用 `core.groupId("dialogue", true)` 重算分组，均得到 interaction。第二个参数表示是否按英雄范围分组，地图传 false。调用前将历史中文标签还原为稳定标识。

不要按目标线索设置媒体 targets。基础分类不推断具体技能译名、媒体类型或播放关系。后续可独立用原声明请求[详细解释](../docs/EVENT_PLUGIN.md)。

### 可选的结构解析

从本地 0.1.1 开始，Python 的 `parse_structures(events)` 和 Web 的 `core.parseStructures(events)` 接收同一份协议 1 输入。只在需要额外区分时调用。每个位置返回一条 `Structure` 或 `None` / `null`。旧版调用方继续使用原来的 `parse`、`parse_many` / `parseMany` 和检索接口，返回键不变。

```python
from lol_audio_event_semantics import parse_structures

events = [
    {"raw_event_name": name, "category": "Annie_Base_SFX",
     "scope": {"kind": "champion", "alias": "Annie"}}
    for name in ("Play_sfx_Annie_AnnieBasicAttack2_OnHit",
                 "Play_sfx_AnnieTibbers_AnnieR_buffactivate_loop")
]
attack, summon = parse_structures(events)
assert attack and attack["phase"] == "hit" and attack["variant"] == "2"
assert summon is None
```

Web 同样可以写 `const [attack, summon] = core.parseStructures(events)`。[双端样例](tests/fixtures/structures.json)给出了不同结构的完整字段。命中行始终带 `raw_event_name`、`subject` 和 `action`。主体保留含皮肤标记的原串，短语音省略主体时为 null。其余字段只在有相应线索时返回，均为字符串。

| 可选字段 | 如何解读 |
| --- | --- |
| `phase`、`component`、`segment` | 区分阶段、组件和音效分段。例如攻击的 `attack_cast`、`missile_cast` 与 `missile_launch` 分开，舞蹈循环音的 `audio_start` 保留 `segment=loop` |
| `slot`、`variant`、`spell_variant`、`phase_variant` | 槽位是原名里的线索。动作或组件、技能、阶段的编号分别跟随自己的词。普攻 2、Q3 和命中 3 各有自己的字段。编号不表示实际发生顺序 |
| `dimension`、`condition`、`side` | 例如 3D、`self` 和 `ally`。只有同一原名内重复的皮肤编号逐字相同时才给 `speaker_skin` |
| `target`、`distance`、`cue`、`cue_id`、`chat_id`、`take` | 完整对象候选、远近、对话内的动作及不同位置的编号。保留前导零。对象交由宿主核实，对话中提及的动作不能升为本条分类 |

结构只处理可完整判定的英雄 `Play_vo_` 和 `Play_sfx_` 声明。地图、排除项、控制事件、主体不明或无法解释的尾部留空。结构槽位不覆盖分类与检索标记。任何空结果都保留该行原始声明，不能借此筛掉声音。

## 独立构建

从 `core/` 运行。两个包共用 Rust 2024 和 Cargo。[Python 工作流](../.github/workflows/python-release.yml) 通过 uv 在各目标平台用标准 CPython 3.10 和 3.15 试装 wheel，另用 3.10 从源码包重建并试装。[Web 工作流](../.github/workflows/core-release.yml) 用 wasm32-unknown-unknown、Node 24 和 Aube 2.13.0 构建，再用 npm 安装 tgz。

**Apple Silicon 构建与重试**

[macOS ARM64 工作流](../.github/workflows/macos-arm.yml)先请求 GitHub 机器。手动运行主工作流时，`arm_queue_minutes` 可设为 1 至 60，默认 5。只有首次排队超时、确认取消且从未分配机器时，才请求一次 Codemagic M2。两处执行同一份[构建脚本](../.github/scripts/arm_build.sh)。GitHub 核对提交、SHA-256、文件集合和 ARM64 架构后再归集。已开始的编译、测试或校验失败会停止发布。

启用时，默认分支须包含调度工作流。在 GitHub 设置环境 `macos-arm-retry` 的等待时间为 120 分钟。使用 M2 时，在 Codemagic 个人账户关联本仓的 [codemagic.yaml](../codemagic.yaml)，在 GitHub Actions 配置变量 `CODEMAGIC_APP_ID` 和密钥 `CODEMAGIC_API_TOKEN`。缺少令牌、免费分钟耗尽或 M2 排队 30 分钟仍未启动时，回到 GitHub，每隔至少两小时重试，最多三次。未配置等待时间时脚本拒绝提前重试。Codemagic 只负责编译和验证，上传权限仍在 GitHub。

Python 正式发布归集一个源码包和四个 wheel，覆盖 Windows x64、Linux x86_64 和 aarch64、macOS arm64。Apple Silicon 用 Python 3.10 与 3.15 分别运行 `core/tests/verify.py --python-only`。

```powershell
cargo fmt --all --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo clippy -p lol-event-core-web --target wasm32-unknown-unknown --profile web --locked -- -D warnings
cargo test --workspace --locked

uvx maturin@1.17.0 build --manifest-path python/Cargo.toml --locked --release --interpreter (uv python find 3.15) --out ../dist/core/python
uvx maturin@1.17.0 sdist --manifest-path python/Cargo.toml --out ../dist/core/python
aube -C web install --frozen-lockfile --ignore-scripts
aube -C web run pack:local
```

Cargo 的默认成员是 Rust 内核，单独运行 `cargo test --locked` 无需构建 Python 扩展。Aube 使用 `aube-lock.yaml`，从同一个 Cargo 工作区构建并压缩 WASM 与 JS。交付目录为仓库根下的 `dist/core/{python,web}/`。不要将工作区源码或临时依赖作为下游运行时依赖。

### 安装后复核

从对应发布标签的干净检出目录运行。在仓库根目录只执行目标端的 PowerShell 命令即可。

```powershell
# Web
$webVersion = (Get-Content -Raw core/web/package.json | ConvertFrom-Json).version
npm install --prefix core/tests --ignore-scripts --no-save --no-package-lock --no-audit --no-fund --registry=https://registry.npmjs.org "lol-audio-event-semantics-web@$webVersion"
node core/tests/consumer.mjs --verify

# Python
$packages = (cargo metadata --manifest-path core/Cargo.toml --locked --no-deps --format-version 1 | ConvertFrom-Json).packages
$pythonVersion = ($packages | Where-Object name -eq 'lol-event-core-python').version
uv run --no-project --isolated --python 3.15 --default-index https://pypi.org/simple --with "lol-audio-event-semantics==$pythonVersion" python -I -B core/tests/verify.py --python-only
```

本地构建的包按下面的 Windows x64 示例联合复核。联合检查要求内核版本和协议一致，允许包号不同。带归档的最后一组命令需要本机已有 LAU 的 Git 历史和两份原表。现行 LAU 已调用本包，独立对照使用接入前的原函数。

```powershell
$wheel = (Resolve-Path dist/core/python/lol_audio_event_semantics-0.1.1-cp310-abi3-win_amd64.whl).Path
$web = (Resolve-Path dist/core/web/lol-audio-event-semantics-web-0.1.1.tgz).Path
# 单独验证 npm 消费者能离线安装同一份 Aube 归档。无需 npm 锁文件
npm install --prefix core/tests --offline --ignore-scripts --no-save --no-package-lock --no-audit --no-fund $web
foreach ($py in '3.10','3.15') {
    uv run --no-project --isolated --python $py --with $wheel python -I -B core/tests/verify.py
}
# 有本地真实声明时测吞吐和压缩体积，有 LAU 时再逐行复核
uv run --no-project --isolated --python 3.15 --with $wheel python -I -B core/tests/benchmark.py dist/plugin-reports/16.24.8476386-zh_CN.csv
# PowerShell 7.4+ 可用二进制管道。首次提取到空目录，以后可直接指定同一份源码。
$reference = '.temp/lau-c7a04b9'
New-Item -ItemType Directory -Path $reference -ErrorAction Stop | Out-Null
git -C ../lol-audio-unpack archive c7a04b96a3af46e87759da10a0dacaf40761f032 -- `
    lol_audio_unpack/__init__.py lol_audio_unpack/messages.py lol_audio_unpack/lookup/__init__.py `
    lol_audio_unpack/lookup/labels.py lol_audio_unpack/lookup/labels.json `
    lol_audio_unpack/lookup/search.py lol_audio_unpack/lookup/skill_terms.json | tar -xf - -C $reference
uv run --no-project --isolated --python 3.15 --with $wheel python -I -B core/tests/verify.py --lau-source $reference dist/plugin-reports/16.22.8348910-en_US.csv dist/plugin-reports/16.24.8476386-zh_CN.csv
```

[共享样例](tests/fixtures/baseline.json)的基础字段来自 LAU c7a04b9 的原函数，另含新英雄、未知范围、TFT 排除和原名保留。安装检查另验许可元数据与正文、对象候选、Unicode、长原名扩容、批次复用和错误输入。归档核验按 1,024 行分批，保留无媒体行和重数。输出依次为文件、总行数、有分类槽位但无检索标记的行数、[基线字段摘要](../docs/LAU_BASELINE.md)、排除行数及普通 other 行数。真实工作台和文件交付按[迁移清单](../docs/MIGRATION.md)另验。

两个包均采用 [AGPL-3.0-only](../LICENSE)，来源与自愿请求见 [NOTICE](../NOTICE)。[Python 依赖声明](python/THIRD_PARTY_NOTICES)随 wheel 和源码包交付。
