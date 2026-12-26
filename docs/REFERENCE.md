# 更新累计参考资料

从仓库根目录运行 [import_reference_data.py](../knowledge/scripts/import_reference_data.py)。
脚本读取 [knowledge/reference](../knowledge/reference/manifest.yaml) 的五类累计实体和
[人工昵称表](../knowledge/overrides/champion_nicknames.yaml)，生成独立的 schema 2 候选。
默认输出到 `dist/reference/<主版本>`。可用 `--reference-root` 和 `--overrides-root` 指定其它只读输入。
`--output-root` 必须指向新目录。命令不会合并回累计源，也不会调整事件分类或增强包。

## 用本轮在线来源更新

把示例中的 `16.24` 换成目标 GAME 主版本。默认使用 OC1，也可以传 `--region EUW1`。
在线模式自动选择 Data Dragon 版本表中首个同主版本条目。如需固定补丁，加
`--data-dragon-version 16.24.1`，找不到该版本会停止。

```powershell
uv run --project knowledge --locked --extra download python knowledge/scripts/import_reference_data.py `
  --online --game-version 16.24
```

脚本与事件采集共用 GAME / LCU 清单配对和大厅 JSON 读取逻辑。
在线工作目录默认为 `dist/collection`，可用 `--cache-root` 改到其它目录。
同一工作目录的采集与参考更新互斥。缓存位于其 `cache/` 子目录。
成功时会打印 GAME、Data Dragon 和腾讯英雄表的本地路径，留作离线回读。

默认取英文和简体中文。只更新英文时传 `--languages en_US`，跳过腾讯表，保留历史中文。
双语在线更新要求腾讯表与 GAME 属于同一主版本。若腾讯尚未同步，可先保留已有缓存，
按下节的离线方式只导入已有同版来源。

[旧大厅镜像](https://github.com/Virace/lol-game-data-snapshot#旧版大厅数据)停更于 16.24。
复核历史版本时，给在线命令加 `--snapshot-revision` 和对应完整提交 SHA，
例如 `9a852dedf5c072340f39af78c6648ad5e7190597`。这只固定大厅来源，
Data Dragon 仍需同版，腾讯端点仍返回它的当前版本。若已有本地原件，直接用离线模式。

## 用本地原件更新

下面以 16.24 为例。把三个来源路径换成在线命令输出的目录，或相同布局的本地资料。
离线模式无需安装下载依赖。uv 的 `--offline` 要求本机已有环境或所需依赖缓存。

```powershell
uv run --project knowledge --locked --offline python knowledge/scripts/import_reference_data.py `
  --game-version 16.24 --data-dragon-version 16.24.1 `
  --game-data-root <GAME目录> --data-dragon-root <Data-Dragon目录> `
  --hero-list-root <腾讯表目录> --output-root dist/reference/16.24-review
```

| 参数 | 目录内容与校验 |
| --- | --- |
| `--game-data-root` | 根目录下有 `metadata.json` 和 `global/{default,zh_CN}/v1/`。按清单校验版本、LCU manifest ID、文件长度和 SHA-256。可读取旧的 `zh_cn` 目录名。旧缓存须配套同一份清单并保留原始字节。 |
| `--data-dragon-root` | `<版本>/data/{en_US,zh_CN}/champion.json` 与 `champion/<代号>.json`。文件内必须声明所选精确版本，各语言摘要和详情的英雄 ID 必须一致。 |
| `--hero-list-root` | 可选，目录中放同主版本的 `hero_list.json`。省略时保留此前已有的腾讯来源记录。 |

GAME 目录使用 `champion-summary.json`、`maps.json`、`items.json`、`skinlines.json` 和
`champions/<ID>.json`。英文摘要和地图表是必需项。旧资料未收录的可选目录、
中文或英雄详情可由 Data Dragon 补充相应英雄信息，已列入清单的文件缺失或损坏会停止。

## 核对候选

用下面的命令核对来源、实体总数与差异。Git 在有差异时返回 1。
`needs_review` 也包含以往的待核实项，按差异确定本轮新增内容。

```powershell
Get-Content dist/reference/16.24-review/manifest.yaml
git diff --no-index --stat -- knowledge/reference dist/reference/16.24-review
rg -l 'review_status: needs_review' dist/reference/16.24-review/champions
```

- `manifest.yaml` 中的 `entities` 是累计数量。GAME 记录 LCU 标识和原始元数据摘要，
  同一来源的重复命中按 `first_seen` 与 `last_seen` 合并。没有参与本轮的来源保留上次记录。
- 英雄按 ID 与代号核对，允许大小写差异。中文本名、称号、俗称、拼音分开记录。
  同一技能的不同名称和 ID 保留各自来源。任务皮肤中有独立 ID 的阶段单独收录。
- 描述原文按 SHA-256 核对。沿用旧合集的相似度规则，低于 0.97 的不同描述新增待审快照。
  旧 YAML 折行丢失的空格仅在原件精确命中原摘要时恢复。
- 全部文件写入并回读成功后，脚本才把同级临时目录重命名为候选目录。
  写出失败时，`.<目录名>.pending-*` 仅供排查。重复运行时请使用新的输出目录。

## 用候选试构建增强包

同时指定参考候选和新的输出目录。规则、人工别名和选词仍来自当前仓库。试构建只切换英雄参考，不触碰 `knowledge`、`dist/plugin` 或旧报告。

```powershell
uv run --python 3.15 enhancement/scripts/build_event_plugin.py `
  --reference-root dist/reference/16.24 --output-dir dist/plugin-previews/16.24
uv run --python 3.15 enhancement/scripts/report_event_plugin.py `
  dist/plugin-reports/16.22.8348910-en_US.csv dist/plugin-reports/16.24.8476386-zh_CN.csv `
  --data dist/plugin-previews/16.24/zh_CN.json --output-dir dist/plugin-reports/preview-16.24
```

先比对[修订清单](EVENT_PLUGIN.md#加载更新与卸载)中的内容摘要，再用同一批输入复查解释和区分变化。新一轮导入可将已复查的候选传给 `--reference-root`，继续保留原始来源。普通构建始终读取 `knowledge/reference`。

16.24 的一次实测使用 EUW1 大厅清单 `02E01938AE89B069`、Data Dragon 16.24.1 和同补丁腾讯表。英中两个目录共 530 份大厅 JSON。候选有 281 个英雄实体、9 张地图、229 个皮肤系列、9,641 款皮肤、870 件装备。包含模式实体，常规英雄只有 173 名。将候选再作为输入离线导入同一批原件，11,031 份 YAML 逐字节不变。三个旧描述按原摘要恢复了折行丢失的空格。格式 3 试构建与当前包内容相同，两版报告的逐行 CSV 也相同。

## 查游戏内中英用词

[字符串表检索](../knowledge/scripts/search_stringtable.py)从同一 GAME 的语言 WAD 提取两份 RST 原件。只下载表所需的数据片段，保留在 `dist/collection/cache/stringtables/<GAME ID>-<LCU ID>/`。用 `--cache-root` 指定其他工作目录。以后查询可直接传入命令打印的原件目录。

```powershell
uv run --project knowledge --locked --extra download python knowledge/scripts/search_stringtable.py `
  --online --region EUW1 "first blood" 厄塔汗 --limit 3
uv run --project knowledge --locked --offline python knowledge/scripts/search_stringtable.py `
  --localized-root dist/collection/cache/stringtables/71598DE0893FA296-02E01938AE89B069 第一滴血
```

工具按两种语言分别统计命中数，以键值对齐原文。空串显示为 `''`，仅一侧有键时另一侧显示 `〈缺键〉`。同一词可以出现在多个键下。GAME `16.24.8469498` 的两份 RST 5 均为 38 位键，139,954 个共有键，另有 26 个仅见于英文。出现同一词并不能证明它指向某条事件或某个对象。

在线缓存按 `stringtables.json` 复查来源和原件摘要。离线也能查只有 `Global.zh_CN-lol.stringtable` 和 `Global.en_US-lol.stringtable` 的历史目录，缺少清单会提示另核版本。默认旧目录为 `dist/sources/stringtable`。工具只查词，不写入规则或增强包。
