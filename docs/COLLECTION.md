# 采集当前版本的事件原名

[采集器](../knowledge/scripts/collect_raw_events.py)按英雄或地图保存一轮原始声明，默认写到仓库根的 `dist/collection/`。它不改写[累计语料](../knowledge/README.md)，也不修改审核决定。

## 选择范围

在仓库根用 uv 和 Python 3.13 运行。先选一个英雄和公共地图即可核对整条链路。

```powershell
uv run --project knowledge --locked --extra download python knowledge/scripts/collect_raw_events.py --region EUW1 --champions Akali --maps Common
```

- 区服默认 `OC1`。英雄和地图各自默认 `all`。只采一类时，另一类必须显式填 `none`。
- `--champions Annie,84,60001` 可混用内部名和数字 ID。点名普通英雄只采该实体。模式安妮可单独用 `60001` 或 `Jade_Annie`。
- `--maps Common,11,Map12` 可混用地图名和数字 ID。公共地图用 `0`。采集排除地图 22、目录标为 TFT 的地图、TFT 英雄容器和原名中含 `tft` 的事件，不区分其大小写。
- `--output-root` 可指定其他独立目录。重复采集或断点续跑时保留原目录。

## 核实来源

采集器从同区 LCU 清单读取 `LeagueClient.exe` 的版本资源，选同一补丁内构建号不超过 LCU 的最新 GAME。大厅目录直接取自该 LCU 清单声明的插件 WAD。采集器只读取必要的文件头和数据片段，不安装或运行客户端。

`all` 包括独立英雄 WAD 和能核实身份的共享 WAD 实体。后者必须有同轮详情中的 `relatedPrimeItemId` 和 `relatedPrimeContentId` 同时指向基础英雄。采集器用模式自身的别名和皮肤编号查找 BIN，仍按模式自己的数字 ID 保存，计划中记录实际容器与关联身份。

普通皮肤、任务皮肤的独立形态和地图根 BIN 都要在 GAME 目录中找到。炫彩只采该 WAD 中实际存在的 BIN。这里按大厅声明查找路径，不穷举 WAD 中的任意文件。只读 bank unit 的 `events`，保留大小写和原始拼写，同一实体按原名去重、排序，跨实体分别保留。

旧的[大厅 JSON 镜像](https://github.com/Virace/lol-game-data-snapshot/blob/28a662eb8b2ba66728e6607e88b493596b1576ef/README.md#旧版大厅数据)已停止更新。仅在需要对照时传 `--snapshot-revision` 和完整的 40 位提交 SHA。仍会核对当前 GAME、LCU 的补丁及精确的 LCU 清单 ID，并按该提交的 `metadata.json` 验证每份文件的长度和 SHA-256。此参数只切换大厅目录来源，不能指定历史 GAME。

## 复核和续跑

成功时打印 `rounds/<轮次 ID>` 路径，并更新输出根的 `latest.json`。

| 轮次内文件 | 核对内容 |
| --- | --- |
| `collection-plan.json` | 来源、请求范围、解析器摘要、各实体的 WAD 和 BIN 路径 |
| `collection-report.json` | 完成状态、各实体的数量和摘要、缓存复用或失败位置 |
| `source-manifest.json` | 双清单身份、大厅目录摘要、完成状态与原名文件摘要 |
| `raw/champions/<id>.txt`、`raw/maps/<id>.txt` | 每行一个原名，UTF-8 编码 |

同一输出根一次只运行一个采集进程。来源解析或目录发现失败时可能尚无轮次。提取失败、中断或解析器报出告警时，本轮不更新成功指针。重新执行原命令时会核对当前来源和落盘结果。请求、来源或解析器变化会另开轮次。WAD 内容、目标路径和解析器都相同的实体，仍可按摘要复用 `cache/entities/` 中的结果。

用[离线复核入口](../knowledge/scripts/review_raw.py)对照成功轮次，默认生成 `dist/raw-review/<轮次 ID>/` 候选。只在采集命令成功后读取 `latest.json`，失败时它可能仍指向上一轮。已存在的候选不会被覆盖，可用 `--output-dir` 指定新目录。

```powershell
$run = (Get-Content -Raw dist/collection/latest.json | ConvertFrom-Json).run
uv run --project knowledge --locked python knowledge/scripts/review_raw.py "dist/collection/rounds/$run"
```

查看 `summary.json` 的来源、实体计数与 `additions/` 的新增原名。候选的 `events/` 保留此前已有但本轮没有出现的原名。首轮从 `knowledge/raw` 的计数与原名开始。下一轮可用 `--base` 指向复核过的上一轮候选，续接前会校验每份原名文件的摘要。

```powershell
uv run --project knowledge --locked --extra download python knowledge/scripts/collect_raw_events.py `
  --region EUW1 --champions 60001 --maps none
$next = (Get-Content -Raw dist/collection/latest.json | ConvertFrom-Json).run
uv run --project knowledge --locked python knowledge/scripts/review_raw.py `
  "dist/collection/rounds/$next" --base "dist/raw-review/$run"
```

例如 EUW1 GAME `16.24.8469498` 与 LCU `16.24.848.5056` 配对时，阿卡丽 110 份 BIN 给出 1,422 个原名，恰好等于 16.24 常规英雄归档中她的 1,442 行按原名去重后的集合。公共地图另有 1,956 个原名。一条历史原名本轮未见，仍保留在累计候选内。模式安妮借用安妮的 WAD，22 份 BIN 得到 198 个原名，按 `champions/60001.txt` 独立累计。

同一实体的原名集合不能还原浏览行数、媒体关系或声明哈希。需要这些信息时，用[常规英雄归档](CORPUS.md)逐行复查。

## 采集和浏览归档有哪些差异

准备好 [review_corpus.py 的结果](CORPUS.md#从两份归档开始)后，可以在复核时加 `--corpus`。下面采集默认的全部范围。命令成功后再取最新轮次，选择尚不存在的输出目录。

```powershell
uv run --project knowledge --locked --extra download python knowledge/scripts/collect_raw_events.py --region EUW1
$all = (Get-Content -Raw dist/collection/latest.json | ConvertFrom-Json).run
uv run --project knowledge --locked --offline python knowledge/scripts/review_raw.py `
  "dist/collection/rounds/$all" --corpus dist/corpus/16.24.8476386-zh_CN
```

工具校验语料的 `rows.csv` 摘要与行数，只比较采集和归档中共有的常规英雄。按内部名忽略大小写关联，按原名逐字比较。共享 WAD 的模式实体和地图不参与。两边的累计历史都不计入本次对照。

- `summary.json` 的 `comparison` 给出归档名、两份输入表的摘要、每个英雄的数量和只在一边出现的英雄名单。不同构建号与区服可以比较，不能据此推断两边代表同一批客户端数据。
- `differences.csv` 列出只在一边出现的原名和归档行数。采集一侧每个实体内按原名去重。归档一侧保留同名和未关联媒体的行。查具体声明、分类和哈希时回到原表。

### 16.24 对照实例

EUW1 GAME `16.24.8469498`（`71598DE0893FA296`）配对 LCU `16.24.848.5056`（`02E01938AE89B069`）。全量采集只取目录声明且在 WAD 索引中核实的 BIN。按实体累计各文件行数，跨实体的同名分别计入。

| 范围 | 实体 | BIN | 当版原名记录 |
| --- | ---: | ---: | ---: |
| 常规英雄 | 173 | 9,328 | 101,724 |
| 共用基础英雄 WAD 的模式实体 | 88 | 1,886 | 20,824 |
| 公共和地图 11、12、30、453 | 5 | 5 | 16,520 |
| 合计 | 266 | 11,219 | 139,068 |

跨实体去重后有 110,617 个不同原名。从[迁出时的历史资料](V1_INVENTORY.md#已迁出的资料)出发，按实体新增 33,678 条，累计 142,335 条。21 份只在历史输入中的实体文件仍保留。候选没有替换历史资料。

国服 `16.24.8476386-zh_CN` 的 102,006 行包含 101,286 组常规英雄与原名，均在本轮找到。本轮多出的 438 组都能在任务皮肤的独立形态中找到。单独读取了阿狸 86、卡莎 71、萨勒芬妮 2 和 3、崔丝塔娜 80 的 BIN，前两名英雄分别多出 98 和 147 组，萨勒芬妮两个形态合计 193 组，崔丝塔娜没有差额。这个对照只说明取材差异，无法证明原客户端漏播。

复查这 5 份 BIN 时，先按英雄 ID（18、103、145、147），再按形态序号升序读取。按文件顺序遍历 bank unit 和 events，保留原始分类、内部名、原名、十进制事件哈希及重复行。共 970 行，按[基础字段摘要](LAU_BASELINE.md#可复算的对照方法)核对 LAU `c7a04b9`、Python 与 Web，结果一致，摘要为 `220a7499969151217c7aeee4807f33cdfa5ddbb38b2879ea514a75553a82436f`。两端结构也逐行相同。

438 组原名在 16.22 归档中也未出现。其中 372 组可基础分类，190 组可提取结构。格式 2 和 3 各解释 194 组，逐项结果相同。基础分类和详细解释至少有一项命中的共 375 组。未检查这些原名的媒体关联或实际播放。
