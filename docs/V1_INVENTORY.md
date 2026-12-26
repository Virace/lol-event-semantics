# V1 迁出与退出清单

[迁移顺序](MIGRATION.md#v1-退出条件) · [共享语料](../knowledge/README.md) · [91 条样本索引](../knowledge/history/v1-samples.csv)

四棵源目录、现场采集、参考更新和游戏内查词已迁出。旧数据工程已在 `b0d675e0` 移除。核对原名、历史判断和审核出处可以脱离 V1 工程。旧数据集的查询与消费仍需使用对应版本的工具和原始产物。

## 取回旧工程

V1 目录首次入库于 [169ea66e](https://github.com/Virace/lol-event-semantics/commit/169ea66ef83ff1be728790a568f2a6e93bfd9d7b)。该提交、[首发快照](https://github.com/Virace/lol-event-semantics/tree/1a161615acee0fe611fcec6a7c85aee9e876e978/v1)和迁出核验点 `ac29606b` 的 `v1` 目录树均为 `eb7bb5633bf62bcc7985b163189e752cf609dea6`。远端标签 `python-v0.1.0` 和 `web-v0.1.0` 都指向同一首发快照。这两个标签标识首发内核包，V1 从未发包。

只查一个文件时可用 `git show 1a161615:v1/README.md`。要恢复旧工程和当时配套的资料，在仓库根目录导出到新目录。操作无需切换当前分支，也不沿本机旧目录链接复制。

```powershell
$rev = '1a161615acee0fe611fcec6a7c85aee9e876e978'
git rev-parse "${rev}:v1"
(git ls-tree -r --name-only $rev -- v1 | Measure-Object).Count
$dest = '.temp/v1-1a161615'
if (Test-Path -LiteralPath $dest) { throw '请换一个新目录' }
New-Item -ItemType Directory -Path $dest | Out-Null
git archive --format=zip --output="$dest/source.zip" $rev
if ($LASTEXITCODE -ne 0) { throw '请检查本地是否包含首发快照' }
Expand-Archive -LiteralPath "$dest/source.zip" -DestinationPath "$dest/source"
```

前两条 Git 查询应分别得到上面的目录树 ID 和 `180`。按[旧工程说明](https://github.com/Virace/lol-event-semantics/blob/1a161615acee0fe611fcec6a7c85aee9e876e978/v1/README.md)在导出的 `source/v1` 中准备目录。只需跟踪历史时查看导出的文件即可。导出物没有 Git 工作树身份，不能据此补造历史批准状态。

## 查一条旧判断

[固定快照](https://github.com/Virace/lol-event-semantics/tree/1a161615acee0fe611fcec6a7c85aee9e876e978)同时对应 `python-v0.1.0` 和 `web-v0.1.0`。V1 数据统计、旧工程路径与原名行号均按这次提交核对。无需切换分支、准备目录链接或安装旧工程。浅检出缺少该提交时，可直接查看固定快照内的[代表样本](https://github.com/Virace/lol-event-semantics/blob/1a161615acee0fe611fcec6a7c85aee9e876e978/v1/data/accepted-corpus.v1.json)与[决定原文](https://github.com/Virace/lol-event-semantics/blob/1a161615acee0fe611fcec6a7c85aee9e876e978/knowledge/rules/review-decisions.v1.json)。

从当前仓库根目录按完整原名查找。索引的 `raw_path` 相对仓库根，`raw_line` 从 1 开始。`ability_slot`、`phase`、`action`、`qualifier` 摘自历史签名，空栏表示缺失或 null。索引只用于回查，不参与构建或审核。

```powershell
$rev = '1a161615acee0fe611fcec6a7c85aee9e876e978'
$row = Import-Csv 'knowledge/history/v1-samples.csv' |
    Where-Object raw_event_name -CEQ 'Play_vo_Caitlyn_CaitlynWSnare_hit3D'
(git show "${rev}:$($row.raw_path)")[[int]$row.raw_line - 1]
$corpus = git show "${rev}:v1/data/accepted-corpus.v1.json" | ConvertFrom-Json
$corpus.entries | Where-Object pattern_id -CEQ $row.pattern_id
$reviews = git show "${rev}:knowledge/rules/review-decisions.v1.json" | ConvertFrom-Json
$reviews.decisions | Where-Object decision_id -CEQ $row.review_decision_id
```

这个例子的旧记录确认了 VO 的 W 命中。[英雄规则](../knowledge/rules/contextual/champions/Caitlyn.yaml)还给出模式、组件和尾部依据。把 `WSnare` 单独当成通用 W 别名会扩到 `Play_sfx_Caitlyn_CaitlynWSnare_OnBuffActivate`，使它和 `Play_sfx_Caitlyn_CaitlynW_buffactivate` 共用“W · 效果激活”。迁出时应保留适用条件，证据不足的声明继续沿用基础显示。

用[两版原始 CSV](LAU_BASELINE.md#可复算的对照方法)按原名回查，91 个样本在 16.22、16.24 各出现一次，33 个英雄的内部名对应的参考 ID 均与 raw 文件号相符。两版中的原始分类和事件哈希逐条一致。每版有 85 行关联媒体，另 6 行（含 `Play_vo_Irelia_Spell3DPEnd_01`）没有关联位置。核对语义时保留这些声明，不能推定可播。

### 样本、来源审阅与数据集批准

- [历史策略](../knowledge/rules/translation_patterns.yaml)的 `promotion_decisions.approved_pattern_ids` 对应 91 个不同的签名。索引覆盖全部 91 条代表样本，其中 54 条技能、37 条动作，全部是 VO。每个原名在冻结 raw 中恰有一处。历史记录的参数角色和中文结果保留在原 JSON 中。
- 样本的 `review_decision_id` 关联 [92 条接受决定](../knowledge/rules/review-decisions.v1.json)中的 91 条 `pattern`，其 `target_id` 必须等于该样本的 `pattern_id`。另 1 条 `support` 决定绑定 `stable-scope:v1-semantic-fix-2026-08-11`，记录旧范围的 4,127 条。审阅者字段为 `codex-*`，不能据此声称逐条人工验收。
- 已独立复算签名、模式集合和决定摘要。将每个 `signature` 以 UTF-8、键排序、无额外空白的 JSON 求 SHA-256，前置 `pattern-v1-` 后逐条吻合。排序后的 ID 数组摘要为 `978aa170afcdfab84833a88fc14efcc32bab63f0de85cba6e2851d886971e9e7`。[决定身份算法](https://github.com/Virace/lol-event-semantics/blob/1a161615acee0fe611fcec6a7c85aee9e876e978/v1/src/lol_event_semantics/dataset_identity.py#L362-L374)复算为 `36be401fe55be0b8c3d10b0e5c28a56f350c0201407796d4b80746eee35ccaea`，与样本及决定集两处记录一致。
- 源审阅只覆盖当时的精确范围。批准数据集还需绑定对应候选的 `dataset_id`、`content_digest` 与最终决定。[原刷新记录](MIGRATION.md#迁移核对)中两条阿狸样本仍有差异。不要用新包的表现重写历史决定，也不要把未批准的生成文本作为新包的答案。

## 已迁出的资料

对照冻结点 `f5c0741ab4a9c064f11db861f5831e55d404db97` 的根目录和固定快照的 `knowledge/`，下列 Git tree ID 逐一相等。执行 `git rev-parse f5c0741a:raw 1a161615:knowledge/raw` 可核对第一项，替换两处 `raw` 可查其他目录。

| 目录 | 跟踪文件 | Git tree ID | 使用边界 |
| --- | ---: | --- | --- |
| [raw](../knowledge/raw/) | 200 | `449478524e872ea21a45a329f9ebd34833a10da4` | 191 份英雄和 7 份地图文本共 108,657 行，106,926 个不同原名。1,446 个原名出现在多个文件中。保留各来源，不能据此还原某版声明次数 |
| [reference](../knowledge/reference/manifest.yaml) | 10,647 | `1d02ead07b067ba53be247a1bf95f49f8102c59a` | 256 个英雄实体、9 张地图、227 个皮肤系列、9,287 款皮肤、867 件装备。包含模式实体，不能当作当前常规英雄名单 |
| [rules](../knowledge/rules/) | 160 | `e4bce889811908b00e2a6bb9146369599abbea5f` | 按旧 RuleBook 规格比较，`contextual_aliases.yaml` 与 147 个上下文分片的 710 项同键同义，其中英雄 630、SFX 78、模式 2。只算一次。另保留 41 项单字母技能约束、12 项低可信整名与审阅决定 |
| [overrides](../knowledge/overrides/) | 4 | `71ed1e274401b5224f259b0aafe142bd454229a9` | 76 个历史别名、4 项归属决定和 1 个英雄的补充俗称。保留适用范围及理由 |

例如 `Play_vo_Announcer_Female1_AceBlue` 同时见于 `maps/11.txt`、`maps/12.txt`、`maps/21.txt`。只按名字留一行会丢失两份来源。旧 raw 在每个实体内已经去重，无法恢复同一 BIN 内的重复声明。

[冻结档案和来源清单](https://github.com/Virace/lol-event-semantics/tree/1a161615acee0fe611fcec6a7c85aee9e876e978/v1/data)中的 `frozen-profile.v1.json` 和 `frozen-sources-manifest.v1.json` 与冻结点的 `data/` 同名文件逐字节相同。它们记录累计范围 `v1-frozen-16.16`、GAME `16.16.8050442` 和大厅清单 `24C2E5A086AFFB82`。LCU 版本为空是该档案的显式例外。不能拿它证明新一轮采集完整。旧质量基线、消费 schema、示例、运行工具与锁文件同样留在快照。

## 旧入口如何处置

固定快照的 [v1](https://github.com/Virace/lol-event-semantics/tree/1a161615acee0fe611fcec6a7c85aee9e876e978/v1) 有 180 个跟踪文件。下表覆盖 `v1/scripts/` 下的 30 个 Python 入口，脚本名省略 `.py`。复核历史实现时在固定快照的 `v1/src/lol_event_semantics/` 查对应模块。

| 用途与入口 | 迁出或保留理由 |
| --- | --- |
| 现场采集 · `collect_raw_events`、`extract_raw_events_from_game`、`download_sources`、`prepare_source_manifest` | [独立采集器](COLLECTION.md)校验同一轮 GAME、LCU、目录、WAD 和 BIN，支持显式范围、缓存与续跑。当前大厅直接从配对的 LCU 读取。旧本机安装目录解包、散件下载和冻结来源拼装仍按快照复核 |
| 累计与参考 · `check_raw_update`、`update_raw_events`、`extract_game_data_json`、`import_reference_data`、`search_stringtable` | [原名复核](COLLECTION.md#复核和续跑)按实体累计，用[浏览归档](CORPUS.md)保留声明重数。[双语参考](REFERENCE.md)支持在线更新、原件重放、游戏内同键查词和试构建。写入新候选，不推进冻结指针 |
| 结构与语义 · `decompose_events`、`report_translation_patterns`、`build_review_site` | [可选结构](../core/README.md#可选的结构解析)保留跨英雄判据，[格式 3](EVENT_PLUGIN.md#格式-3)限定专属组件，[归档增量](CORPUS.md)找出待查结构和反例。旧的分解记录、审核站和词典投影按历史保留 |
| 旧候选与批准 · `run_full_refresh`、`build_normalized_outputs`、`validate_normalized_outputs`、`check_tiered_quality`、`report_quality_metrics`、`check_quality_ratchet`、`manage_review`、`promote_dataset_run` | 随旧数据集留档。`check_tiered_quality` 会以已有批准版作比较，`manage_review` 可改写源决定与语料，`promote_dataset_run` 才能提升批准指针。新流程不调用这些写入口 |
| 消费与对照 · `lookup_normalized_event`、`build_demo_site`、`build_consumption`、`validate_consumption`、`compare_event_identity` | 见下节。保留历史数据对应的查询、验证与读取说明，不能用新插件包直接打开旧分片 |
| 兼容与一次迁移 · `export_raw_events`、`translate_events`、`build_translation_preview`、`build_entity_db`、`migrate_contextual_aliases` | 未发现当前内核、增强或发布工作流依赖。可随旧目录停用，保留 Git 记录。不要拿旧单文件重建或覆盖新分片 |

## 脱离旧工程复核

将本仓的 `core`、`enhancement`、`knowledge` 与根下的许可文件和 README 导出到新目录，不包含 `v1` 或任何目录链接。外部只提供待核的原始输入、已知版本和对照实现。2026-12-27 本机验证如下。

- 重新构建 Windows wheel、Python 源码包和 Web 归档。两个 CPython 版本和 Node 的基础与结构样例通过。两版 203,540 行的基础字段及两端结构见[逐行对照](LAU_BASELINE.md#本地-011-的结构解析与旧结果)。
- [独立采集与归档对照](COLLECTION.md#1624-对照实例)覆盖 266 个实体。无下载依赖时用同一批输入复算，累计候选、增量、差异与摘要共 414 个文件逐字节相同。历史索引只需从固定快照取出代表样本 JSON，就能复核 91 条索引与 92 条决定的对应关系。
- [参考更新](REFERENCE.md)从同一批原件独立生成 11,030 份相同的实体文件。清单只有生成时间变化。使用候选和累计原参考分别构建的插件内容相同。两轮语料、两版逐行报告与增强修订均可复现。

## 旧数据消费与移除条件

`lookup-normalized-event` 及其包装脚本、Demo 和消费包构建器默认解析 `dist/runs/approved-local.json`。显式 `--normalized-root` 可读取候选。保留原 `normalized-events.jsonl`、`by-entity/` 兼容视图、manifest 和同次验证报告。旧 [web、software、lookup](https://github.com/Virace/lol-event-semantics/blob/1a161615acee0fe611fcec6a7c85aee9e876e978/CONSUMPTION.md) 均有独立的 `consumer.py`，网页包另有 `client.mjs`。历史数据使用者还需要原目录与客户端，Git 快照只能恢复跟踪文件。

对本仓 `4aad5c1e` 和三个下游的本地 Git 提交核查了旧包导入名、批准指针、单流、查询命令和消费路径。内核、增强和发布工作流未发现旧入口。LAU `ffc3ae42` 的 `lookup/labels.py`、`lookup/search.py` 使用 Python 内核，Web `1915c852` 的 `src/game/semantics.ts` 使用 Web 内核，工作台 `09f0de1f` 的 `src/shell/Project.tsx` 仅链接本项目。这只说明上述代码快照的依赖，不能证明已发布的应用行为或仓外消费者已全部停用。

2026-12-27，维护者确认仓外旧入口停用并执行移除。提交 `b0d675e0` 相对父提交 `3c43f9fb` 只删除 `v1/` 的 180 个跟踪文件，包含旧源码、脚本、测试、工具配置、审核样本与两个停用的工作流模板。移除前逐个核过工作区、索引、Git 对象和首发快照导出的 ZIP，名称和全部 3,406,778 字节一致。移除后复核了删除清单、当前源码树与索引。四棵源目录的 11,011 份文件仍与首发快照逐字节一致。

## 处理旧工作区

2026-12-27 在维护者工作区复核，根目录的 `.venv`、整个 `v1/`（含旧环境和五个联接）、已识别的 V1 缓存和本轮迁移临时目录均已清除。当前终端已找不到 `lookup-normalized-event`。来源工具和增强仍能在各自的环境中独立加载，四棵源目录的内容未变。

其他工作区拉取移除提交后，仍可能留有本机环境、缓存和链接。分别用 `git ls-tree -r --name-only HEAD -- v1` 和 `git ls-files -- v1` 核对当前提交和索引，移除后两者均应无输出。复核历史时另用上面的快照，避免在当前工作区重建旧目录。

- 早期根目录的 `.venv` 和 `v1/.venv` 可能都注册过 `lookup-normalized-event`，对应的是旧包 `lol_event_semantics`。若旧环境仍在激活，退出该环境或重新打开终端。当前维护命令分别使用 `uv run --project knowledge` 和 `uv run --project enhancement`，保留这两个工程的环境。
- 旧 `prepare.py` 创建的五个链接中，四个指向 `knowledge/` 下的真实源目录，另一个指向根 `dist/`。先核对链接本身和目标，只解除联接。禁止沿链接递归清理。旧目录中若有额外文件，先核实并另存。
- 共享资料、审核决定和根 `dist/` 不属于旧环境。此次工作区没有 `dist/runs/approved-local.json`，其他工作区的历史消费数据和批准指针仍需单独保存。
