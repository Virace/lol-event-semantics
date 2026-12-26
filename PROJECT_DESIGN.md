# lol-event-semantics 项目设计

## 共用内核与增强

[项目定位与交付边界](docs/PROJECT_DIRECTION.md)定义目标架构。Python 与 Web/WASM 绑定复用一份基础内核。宿主提供原始声明和已核实的范围，负责按当前资料确认对象、关联媒体并保存原名。可选增强保留整名判定，即使基础标签未知也能给出独立解释。两部分可分别升级。

显示顺序为详细语义、基础语义、完整原名。基础结果无需等待详细包。工作台保留原名与解释，不能用标题反推声明或播放位置。各模块按[迁移清单](docs/MIGRATION.md)分开构建与验收。

```text
当前声明 + 范围 ──→ core (Rust) ──→ Python / Web WASM ──→ 宿主核实名单、检索、交付
       └────────→ 可选读取器 ←── enhancement ←── knowledge
                        └──────→ 仅更新同一声明的解释
```

- `core/` 是独立 Cargo 工作区。根 crate 维护输入输出、主体边界、技能标记、英雄动作、对象线索、地图和分组。python 和 web 仅封装批量转换、错误与版本。构建及运行均不需要知识库。内核版本和协议号来自共享 Rust crate。Python 扩展从自己的 Cargo 清单读取包号，Web 构建时将 npm 包号写入 JS，运行时从 WASM 读取内核版本。
- Python 由 PyO3 直接借用字符串，原名随结果返回。Web 由 TypeScript 负责输入编码和字段还原，单线程 WASM 实例复用线性内存。每次同步调用后立即读取静态标签和原名片段，扩容后重建视图。Rust 的 JSON 功能用于原生样例对照，两个安装包都不需要在调用时序列化整批。
- 协议 1 一行对应一条声明。输入完整 raw_event_name、category 与 scope。champion 显式给 alias，map 用系统分类，unknown 保留原名。输出带原名、excluded、tag、group、detail、slot、marker、target 和可分离的目标皮肤线索。TFT/TFTM 用 excluded 指示宿主保留既有分类和分组。普通未知结果用 other、空串及 null 表达。完整解析与轻量检索共用技能判定，保留原始大小写和可空主体，不能由分类反推。
- [可选结构](core/README.md#可选的结构解析)用相同输入单独解析。只有完整结构成立时返回动作、主体及能区分的阶段、编号、组件、条件或对象片段。技能、组件、阶段各自的编号分别保留。只解析某一段成功时整条返回空，原分类与技能检索不受影响。
- 对象解析单独接收完整 target 序列和当前名单。静态标记按整词匹配。姓名优先完整匹配，连写只取唯一完整拆法，歧义留空。按名单下标回传内部名，显式主款编号保持原串。宿主负责验证主款，生成关联对象和本地化显示。
- `knowledge/` 保持原始路径层次。增强构建只读取英雄参考、contextual/champions、phases、display_labels 和 normalization，以及自己的选词。累计原名可用于离线核验。V1 的精确决定和未批准数据不参与构建。
- 内核行为修订需复核两端，破坏性协议变化另起协议号。插件格式和内容修订独立。宿主锁定各自已验版本，支持逐端回退。兼容期内原有描述、检索和交付保持原义。

### 语料和规则怎样进入下一版

维护者从共享语料核对结构、语义及反例。依赖具体对象和语言的知识留在 enhancement，可用输入三字段稳定识别的通用规律经复核写进 core/src。分类可以扩展，变化按[迁移清单](docs/MIGRATION.md)列明新旧结果、兼容性与成本。工作流只从 core 构建软件包。没有词库到运行时的自动导入路径。

[独立采集](docs/COLLECTION.md)保存按实体去重的原名，保留版本身份、容器与来源。需要比较同名出现次数和媒体关联时查[逐行归档](docs/CORPUS.md)。[累计参考候选](docs/REFERENCE.md)可在隔离目录试构建，未确认的候选不会改变当前增强包。旧判断按[固定快照和历史索引](docs/V1_INVENTORY.md)追溯。下文 V1 设计用于查阅历史行为。

## 事件翻译插件

本地程序可在已有事件上增加一条可核对的说明。沿用本仓库的语料和语言知识，无需另建游戏资料库。[输入、结果、数据包和判定规则](docs/EVENT_PLUGIN.md)是跨程序约定。已实现独立构建、读取和离线对照，V4 接入仍为设计。

```text
维护时   原始声明 + 参考 ID + 已核实规则
             ├─ 整理词表和冲突 → 生成一份候选 JSON
             └─ 真实声明与反例 → 用同一个读取器核对候选 → 本地可选数据

使用时   宿主取得声明 → 原有分类、对象、声音和基础标题（始终保留）
             └─ 已加载翻译数据 → 完整原名 + 可信范围 → 可选描述 → 增强标题
```

### 职责与依赖

| 职责 | 输入与输出 | 边界 |
|---|---|---|
| 构建 | 已核实的术语、完整技能标识及适用范围 → `dist/plugin/zh_CN.json` | 在维护环境使用已有 YAML 能力。对外只交付数据，不分发完整原名表和审计库 |
| 读取 | 文件内容 → 只读索引，原名与范围 → 描述或空结果 | Python 调用、命令行和 `--jsonl` 共用同一判定，仅依赖标准库 |
| [复核](enhancement/src/lol_event_enhancement/event_plugin_report.py) | 一至两份常规英雄明细和同一读取器 → 新旧解释、同名分组和版本差异 | 保留浏览行，按声明键比较版本。报告供维护者核对，运行时无需报告 |
| 宿主适配 | 已有列表项和可选描述 → 展示标题 | 由各调用方负责。V4 的游戏目录、离线库和 CLI 复用一个读取器，不在前端重写判定 |

[构建模块](enhancement/src/lol_event_enhancement/event_plugin_build.py)按[选词范围](enhancement/data/event-plugin.yaml)从参考与规则中提取少量数据。[入口脚本](enhancement/scripts/build_event_plugin.py)让 uv 只安装 YAML 解析依赖。格式 3 为专属组件保留事件前缀、英雄、完整拼写和可用尾部，兼容读取格式 1、2。整名有冲突时本条不增强。

构建先用[独立读取器](enhancement/src/lol_event_enhancement/event_plugin.py)校验完整字节，按摘要保存数据与清单，再更新常用文件，清单最后写入。宿主内置可信读取器，按[修订清单](docs/EVENT_PLUGIN.md#加载更新与卸载)核实整包后再切换。旧的单文件加载仍可使用。

### 怎样从旧仓库取出有用的部分

以下来源路径相对 [knowledge](knowledge/README.md)。

1. **用声明验证写法。** `raw/events/` 是历史样本。来自 V4 的单轮记录保留来源版本、范围、对象、原始分类、原名及声明标识，单独计数。按浏览行衡量区分效果，按不同原名衡量新增写法，按独立构建衡量复现范围。不能将累计集合当作当前游戏清单。
2. **建立完整词条。** 从 `reference/champions/` 读取常规英雄与技能 ID，按英雄和完整 ID 收集槽位集合。多种来源支持同一结论时合并证据。结论互斥时输出禁止推断的空值，保留来源供复核。单个参考里有记录只说明存在对应关系，仍需验证它在该事件位置的用途。
3. **限制特例的范围。** 从 `rules/contextual/`、`rules/spell_match_constraints.yaml` 和 `overrides/` 中选取有独立依据的条目。只在整词映射成立且适用范围能被包格式完整表达时纳入。限定某模式、皮肤或语音类型的规则不能扩大到整个英雄。不能自动采用所有 V1 生成文案、单字母残余白名单或低可信整句。
4. **对照表达。** 优先复用 `rules/phases.yaml`、`rules/display_labels.yaml` 中核实过的语义。保留动作与阶段的组合，例如攻击的 `OnCast` 是出手。展示只隐藏宿主已明确提供的主体，不吞掉目标、条件、变体和非本人主体。
5. **按需更新文件。** 从长期源生成，固定键序与 UTF-8 字节，排除路径、时间、无关样本计数。候选在隔离位置完成加载和复核后再替换可用文件。构建失败保留上一份可用文件。连续两次生成相同字节时不需要下游更新。

本地包的数据与 V1 的 `normalized/`、`web/software/lookup` 格式隔离。两者可以复用事实来源。已有 V1 的 approved-local、精确审核、录入和发布程序不承担插件安装，也不从插件反写原名和批准状态。

### 为什么不先分词再翻译

`Play_vo_AnnieQ_cast3D` 可以同时标记 Annie、AnnieQ 和 Q 三个重叠区间。单个 Q 没有独立证明力。先看哪种整名结构成立，再检验完整 ID 是否属于当前主体、尾部是否有遗漏、对象是否唯一。删除 Annie 会丢掉用于查证的 `AnnieQ`。同理，`OlafRecklessStrike` 必须整体查到 E，不能把 R 当作槽位。

确定性来自各项必需证据同时成立。命中量不能代替证据，也不使用猜测的置信度阈值。读取器只需尝试有限的几种结构和查表。区间、未决候选、来源和冲突可以在离线复核时展开，无须为每条成功结果保存整棵分析树。

数字跟随它所在的部分判定。`AkshanE3` 里的 3 紧跟完整技能 ID，`KaisaQLeftMissile6` 的 6 属于左侧飞弹，`NeekoQ_hit3` 的 3 属于命中阶段。不同位置不能合并为同一个编号。语音对话还要同时核对主体、搭档、距离和完整动作，不把对话中的动作单独当成事件。

### 先看改动能否减少用户辨认成本

首批对照安妮六条普攻、璐璐 W 的阵营、奥拉夫的完整技能词、菲兹的历史别名、纳亚菲利的冲突和提伯斯的独立主体。先检验关闭时原行为不变，再检验启用时同一选择内能分清哪些声音。新结构按实际区分收益和误导风险安排。地图、复杂对话、借用技能和多对象组合各自需要独立依据，不能套用本人技能规则。

## V1 顶层目录职责

以下路径相对[历史快照中的 v1](https://github.com/Virace/lol-event-semantics/blob/1a161615acee0fe611fcec6a7c85aee9e876e978/v1/README.md)，其中 raw、reference、rules、overrides 对应 [knowledge](knowledge/README.md) 的实体目录。dist 对应该快照的交付根。

| 路径 | 职责 |
| --- | --- |
| `src/lol_event_semantics/` | 共享 Python 模块：来源适配、更新、拆解、翻译、生成、校验和查询 |
| `scripts/` | 参数解析与任务编排薄入口 |
| `raw/events/` | 不可变、累计的事件名源语料 |
| `rules/` | 可复用的归一化规则、词典、模板和上下文分片 |
| `overrides/` | 人工审阅后的精确覆盖、兼容别名和归属决策 |
| `reference/` | 从外部来源收敛出的累计精简实体参考 |
| `data/` | 小型 schema、代表样例和质量基线；`16.16` 仅作为本轮冻结验收 profile |
| `tests/` | 确定性行为、contract 与文件系统集成测试 |
| `dist/` | 被忽略的隔离 runs、生成数据、报告、review site 和中间工作目录 |

## 关键模块边界

- 来源边界：`http_fetch.py`、`online_sources.py`、`game_manifest*.py`、`game_wad_events.py`、`data_dragon_source.py`、`tencent_hero_list_source.py` 负责获取并校验外部数据，不解释事件语义。
- live 采集边界：`collection_sources.py` 获取固定提交的最小大厅目录及英雄详情，核验摘要、主版本与精确 LCU manifest；`collection_discovery.py` 将目录声明的皮肤/炫彩和当前地图根 BIN 与 WAD 索引核对；`collection.py` 按实体保存进度、校验并复用内容缓存，只输出独立 raw round 与来源证据，不写累计 raw/reference 或批准状态。请求范围不等于任意 WAD 内 BIN 的穷举。
- 累积更新边界：`reference_ingestion.py`、`reference_collection.py`、`raw_update.py`、`source_sync.py`、`source_manifest.py`、`update_pipeline.py` 把外部输入转换为仓库内 reference/raw，并负责可移植来源身份、差集、游标、staging frozen preflight 和失败恢复；online 入口必须在网络准备前验证同轮 portable remote manifest 与 frozen profile。
- 语义边界：`decomposition_*.py`、`rules.py`、`model.py`、`match_audit.py` 读取 raw/reference/rules/overrides，输出保留来源、置信度和未知项的结构化拆解。
- 审计输出边界：`normalized_contract.py` 负责版本化 record/event identity、来源身份与 additive support/render/review 视图；`normalized_translation_*.py`、`normalized_output.py`、`normalized_validation.py`、`tiered_quality.py`、`quality_metrics.py`、`display_labels.py` 把拆解记录转换为完整 normalized 审计合同。`tiered_quality.py` 拥有稳定支持绝对门禁、已接受样本集和 support diff，并对带未解析 residual 的单字母技能键启发式 fail-closed；旧 `quality_metrics.py` 只保留全局趋势棘轮。champions/maps 分片中的等价拆解记录先合并 provenance；若最终 canonical identity 仍冲突则 fail-closed。
- 实体与身份边界：`entity_attribution.py` 使用来源资产、reference 索引和已审规则确定逻辑实体，保留 attribution 与冲突原因；人工 `keep` / `downgrade` 只限制低证据回退，不能覆写强来源。来源容器、模式上下文和独立实体分别保留。`record_id` 包含来源集合，`event_id` 只绑定原名与逻辑实体；`identity_migration.py` 比较记录身份、事件身份与原名/来源重叠，对有证据的一对一迁移给出报告，歧义不自动合并。
- 消费投影边界：`consumption.py` 从完整 normalized 生成 web/software/lookup 独立合同。中文复用正式 renderer，只省略有结构化证据的主体上下文；紧凑词典、分片与路由保留原名、多候选、状态和源定位。每个 profile 有确定性 manifest、文件摘要及独立客户端，源投影验证重新生成并逐条比较消费内容；不能为减小网页体积删除 normalized 审计字段。格式与命令见 `CONSUMPTION.md`。
- 数据集身份边界：`dataset_identity.py` 对冻结 profile 做版本/计数预检，对来源模式、GAME/LCU 版本、同轮 LCU 证据以及可用的 manifest 身份连同 raw、reference、rules、overrides、契约资产和生成器源码计算规范化摘要，并从有序 payload 文件摘要派生 `content_digest`/`dataset_id`；运行时间与路径只属于后续 run metadata。
- 运行与提升边界：`dataset_runs.py` 独占创建 `.staging` run，固化 success/failure 终态，
  以 completed run + 小型 `approved-local.json` pointer 代替目录覆盖；promotion 在锁内执行
  clean/attestation/report/payload/CAS 门禁与原子替换。`product_review.py` 生成候选绑定的
  产品审阅站/bundle，`review_decisions.py` 校验版本化决定，以 OS advisory lock + 可恢复 journal 原子应用长期源并为最终数据集
  approval 提供 fail-closed attestation。长期 source target 只哈希稳定支持模式/corpus/scope 的稳定语义合同；
  baseline-relative support diff、逐 pattern/label 样例计数和诊断分布保留为页面证据并继续绑定最终数据集批准；
  冻结的稳定支持模式 数、ID digest 与总记录数仍在 source hash 内。目标集合或哈希变化
  回到源审阅，决定/corpus 结构或事务摘要损坏仍硬失败。默认 lookup 只经 pointer 解析。
- 模式报告边界：`pattern_catalog.py` 从 semantic frame 汇总 Pattern Catalog inventory，并仅把精确审阅已接受且结构合格的 pattern 投影为稳定支持；它保留 pattern 的全部非实体中文标签变体，供 Product Review 检查语义漂移。`scripts/report_translation_patterns.py` 只是把 JSON/Markdown 写入调用方指定的被忽略报告路径，不反向修改规则源。
- 演示投影边界：`demo_site.py` 只读同一标准 dataset run 的 normalized、validator 报告与 reference，验证 payload/content identity、同 run 报告及 reference 摘要，并要求 `entity.attribution`。V3 按英雄、装备、地图、模式实体、公共系统、未知实体统一分片；分类与“全部 / 已确定 / 待反馈”独立筛选。中文复用消费层投影，已确定表示已渲染且无记录警告、校验问题或归属问题，与稳定支持和人工批准无关。基础英雄归组只使用显式关系，地图上下文只投影结构化槽位。入口不含全量事件，实体片按需加载；dataset、validation、schema 和 generator 摘要共同确定 `demo_id`，用于缓存隔离。它不写回 Review 决定、不参与 promotion；英雄和皮肤图片只引用 Data Dragon。
- 入口边界：`full_refresh.py` 提供可注入 runner 的编排逻辑；`scripts/run_full_refresh.py`、下载/导入/构建/查询/模式报告脚本和 `normalized_lookup_cli.py` 负责 CLI 适配。

`scripts/` 可以依赖共享模块，共享模块不得依赖脚本。来源适配器不得直接写最终 normalized；拆解层不得依赖 `dist/` 中的上次生成结果；展示渲染不得改写 raw 或 reference。

## 核心数据流

```text
外部 GAME/LCU/Data Dragon/官网来源
  -> 当轮 live 下载与来源校验（collector 写 dist/collection/rounds/<digest>/）
  -> 对应版本 profile / 来源审查与显式累计更新
  -> raw/events/ + reference/

raw/events/ + reference/ + rules/ + overrides/
  -> decomposition records + match audit
  -> normalized translation builder
  -> dist/runs/.staging/<run>/{normalized,reports,work}
  -> dist/runs/completed/<run>/ or dist/runs/failed/<run>/
  -> reports/review-site/{review-bundle.json,index.html}
     (稳定支持/试验支持置信度、英文残留、qualifier 覆盖、非实体标签变体)
  -> dist/runs/approved-local.json (promotion only)
  -> global validator +稳定支持quality gates/support diff + trend metrics/ratchet

semantic frame + rules/translation_patterns.yaml
  -> read-only Pattern Catalog report (稳定支持exact scope +试验支持pending/deferred)

canonical normalized rows + committed data/schema + data/examples
  -> normalized-events.jsonl + pattern-catalog.json + compatibility by-entity/
  -> deterministic manifest content identity + payload file digests

explicit candidate or approved-local normalized + same-run validation + reference
  -> dist/demo-site/{index.html,hosting metadata,data/index.json,data/entities/*.json}

complete normalized audit contract
  -> consumption projection + source validation
  -> dist/consumption/<export-id>/{web,software,lookup}/
```

更新链先在临时位置准备变更，确认差集和输入有效后再替换累计数据与游标。解释链把所有 contextual 分片聚合为一个 RuleBook，避免按当前 owner 局部加载而丢失跨实体命中。消费者链从统一 frame 注册表派生必需角色和模板，减少 builder、validator 与 renderer 之间的重复定义。

## 入口与组合方式

- `uv run python scripts/collect_raw_events.py --output-root dist/collection --champions all --maps all`：独立采集当前 live。成功轮次包含 raw、来源、计划、报告，`latest.json.run` 只在全轮成功后更新；失败来源保留 `raw-bins=pending`。缓存以 WAD 内容、BIN 计划和解析器身份为键，按摘要校验后跨轮复用。
- `uv run python scripts/download_sources.py`：字符串表、大厅 JSON、RST hash 与本地下载兼容入口；旧 raw-bins 的 `range(100)` 探测不承担完整 raw 采集。
- `uv run python scripts/update_raw_events.py`：合并 raw/reference 并写更新报告。
- `uv run python scripts/run_full_refresh.py`：在单个隔离 run 内依次执行 decompose、build、validate、quality、review、metrics、ratchet；quality 阶段以冻结的 decision/pattern-set/record-count 检查稳定支持绝对范围，并将所有 support-level 新增、移除、晋级和降级写入结构化 diff（稳定支持降级阻断）；review 阶段生成与候选身份绑定的静态页面和 bundle。稳定支持/global/support-diff 任一自动门禁失败即固化 failed，成功固化已完成候选，但人工审阅前不自动 promotion。
- `uv run python scripts/manage_review.py`：构建、校验并应用版本化人工决定；源审阅仅允许全接受时同时替换 decision source 与已接受样本集，其他 action fail-closed。
- `uv run python scripts/promote_dataset_run.py`：对带正式门禁 attestation 的 clean completed run 做 lock/CAS/payload 复核；当候选等待人工审核时还必须验证 `--decisions` 指向的数据集批准，再原子替换批准指针。
- `uv run lookup-normalized-event`：按事件名查询生成的 normalized 记录并渲染指定上下文。
- `uv run python scripts/build_demo_site.py`：从 approved-local 或显式 normalized candidate 生成被忽略的 V3 静态 Demo；显式候选必须配对同 run `--validation-json`，六类实体与全部/已确定/待反馈独立筛选。
- `uv run python scripts/build_consumption.py` / `validate_consumption.py`：导出 web/software/lookup，并复核单个 profile 的文件闭包及可选源投影。
- `uv run python scripts/compare_event_identity.py`：显式比较前后 normalized，输出身份连续性、迁移与歧义报告。
- `uv run python scripts/report_translation_patterns.py`：只读生成 Pattern Catalog JSON/Markdown 报告；默认规则输入为 `rules/translation_patterns.yaml`，输出路径必须由 `--output-json` 与 `--output-md` 显式指定。
- `.github/workflows/deploy-demo-pages.yml.disabled`：已停用的静态 Demo 部署模板，保留从冻结输入完成完整 refresh、构建和 Pages artifact 部署的定义，不复用或提升本地 candidate。
- `.github/workflows/update-raw-events.yml.disabled`：已停用的 frozen V1 更新模板，保留 Python 3.13、同 producer run 的 raw/来源、staging preflight、隔离 full refresh、门禁通过后才 push 及成功候选/失败诊断分离的定义；不自动 promotion，不接纳未建立新 profile 的 live 版本。

V1 没有可执行的 GitHub workflow。旧采集与完整验证直接运行本地或云电脑 CLI。[Python](.github/workflows/python-release.yml) 和 [Web](.github/workflows/core-release.yml) 分开构建、试装和发布，均使用共享的语义样例。
本地完整流程验证通过且正式发布后，才另行决定是否恢复上述模板；文件保留不构成执行授权。

## 错误模型

- 外部输入在来源边界报告 HTTP、版本、长度、格式或缺失文件错误；不合格输入不得进入累计源数据。
- 领域模型和规则加载对无效类型或内容抛出明确异常；拆解无法确定的 token 进入 unknown/ambiguous 与审计报告，而不是伪造成成功翻译。
- normalized validator 区分硬错误和质量告警；硬错误阻断发布，告警进入报告并由质量棘轮决定是否允许。
- full refresh 记录每步 argv、退出码和阻断属性，返回第一个阻断失败；仅明确标记为 non-blocking 的步骤可以失败后继续。

## 重要外部与下游契约

- 外部来源包括 Riot GAME/LCU manifest 与 CDN、lol-game-data-snapshot、Data Dragon、腾讯英雄列表和 CommunityDragon RST hash；来源权威度和用途见 README。
- `raw/events/**/*.txt` 与 `raw/update-state.json` 是累计更新输入和成功游标。
- `rules/**/*.yaml`、`overrides/**/*.yaml`、`reference/**/*.yaml` 是长期可审阅源。
- 批准指针指向的 `normalized/manifest.json`、`normalized-events.jsonl`、`pattern-catalog.json`、`quality-summary.json`、schemas/examples、兼容分片及记录内 `translation` 是下游数据 contract。V2 manifest 的文件摘要与内容身份由 validator 复算，任一 payload 漂移均为硬错误。
- `TRANSLATION_SCHEMA_VERSION`、`FRAME_VERSION`、frame registry 和 required roles 共同约束 renderer/validator；变更时必须同步 builder、validator、测试和文档。`Stop/Mute/UnMute` 等 playback control 是附加结构角色，已解析 phase 仍保留在 frame；renderer 只用共享谓词抑制与 playback 冲突的冗余 phase 展示，validator 仅对同一谓词证明的有意省略放行。`system_sfx_event` 只接收完整已审路径，或 reference 能证明装备身份的生命周期；装备余段必须命中 `display_labels.system_sfx.item_action` 的“装备 ID/动作词干”精确组合，并合入既有 effect，不新增 frame role。其他地图、模式与装备工程 cue 保持试验支持／待审阅。
- 英雄攻击事件的正整数 `attack_variant` 同时保留在 semantic slot 与 `translation.arguments.attack.variant`，并必须出现在中文 attack label 和最终 display；展示使用原始变体后缀（如“普通攻击2”），不得在没有额外证据时解释为攻击次序。人工别名已含同号时不得重复追加。
- 技能释放或命中阶段后的对象、皮肤及条件保存在 `semantic_slots.spell_context` 与同名翻译角色中，渲染为括号后缀，公共模式模板同时声明该角色。英雄和皮肤依靠 reference 解析，封闭条件由展示词表解释；其余尾部保留原文、未知项和回退信号。新增角色形成新模式，不能沿用旧精确审阅决定；稳定支持门禁独立拒绝遗漏条件的旧结构。
- 模式增益借用英雄技能时，`borrowed_ability` 保存参考确认的英雄、技能键、分段及内部组件；使用模式增益 frame，同时展示增益和借用技能来源，不能以模式名充当英雄。参考已解析的分段进入 `ability_stage`，不再当作未知组件重复显示；未知组件继续回退并待审阅。
- `zh_CN` 是当前正式渲染 locale；VO 优先支持，SFX 不删除但按稳定支持、试验支持、暂不支持区分能力边界。
- `16.16` 是本轮 frozen acceptance profile，不参与未来 live 版本的默认选择。正式消费者 Pattern Catalog schema、本地 promotion 机制、分层绝对门禁 attestation、全接受源审阅 importer 与首个 approved-local 数据集已实现；非 accept 决定的产品修复和远端稳定发布仍是后续工作。当前 inventory 仍使用独立的报告 schema。

当前没有在线服务、数据库或跨进程消息协议。若未来引入这些边界，必须先明确数据所有权、版本兼容、失败恢复和部署环境，再更新本设计与项目约束。
