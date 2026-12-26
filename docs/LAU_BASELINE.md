# 切换内核前如何对照 LAU

[项目定位](PROJECT_DIRECTION.md) · [详细插件的独立实测](EVENT_PLUGIN_RESULTS.md)

**最低要求是关闭详细增强后，现有 LAU 的有效行为仍然保留。** 同一客户端、同一批声明和同一组操作下，原先能分清的声音仍能分清，原先能找到的条目仍能找到，原名、所属来源、试听和交付结果不变。详细包补回来的结果不能算通过基础验收。增加一千条正确解释也不能抵消一条已有正确结果的丢失。

这里记录的是 LAU 原行为、双绑定对照和未来切换条件。基线取自 `lol-audio-unpack` 的 `v4-pre@c7a04b96a3af46e87759da10a0dacaf40761f032`。实际切换前再核对当时主仓，纳入此后修复的有效行为，不要只对着旧快照实现。

## 从主仓哪些地方开始读

下表链接按两个 Python 仓库并列放置的维护环境编写，路径均相对 LAU 主仓的 `lol_audio_unpack/`。实现和发行不依赖相邻仓库。对照时运行原函数作为参照，保留输入和结果，避免手抄一套简化规则充当预期。

| 现有入口 | 已有判断或调用关系 | 迁移要保住的结果 |
| --- | --- | --- |
| [lookup/labels.py](../../lol-audio-unpack/lol_audio_unpack/lookup/labels.py) 的 `classify`、`_map`、`group_id` | 英雄和地图走不同分支。先看技能边界，再看主体与完整动作段，最后解释细节和对象。地图优先区分 HUD、播报、装备及系统范围 | 一级标签、细节、候选对象、英雄或地图分组，含空值和未知值 |
| [lookup/search.py](../../lol-audio-unpack/lol_audio_unpack/lookup/search.py) 的 `skill_marker`、`search` | [目录查询](../../lol-audio-unpack/lol_audio_unpack/lookup/query.py)和[集合查询](../../lol-audio-unpack/lol_audio_unpack/app/collection.py)共用技能标记。关键词可解析成槽位，原名还要满足技能结构 | 槽位、技能段、主体、命中集合，区分关键词未知和已识别但无匹配 |
| [web/browse.py](../../lol-audio-unpack/lol_audio_unpack/web/browse.py) 的 `_events` → [web/interactions.py](../../lol-audio-unpack/lol_audio_unpack/web/interactions.py) 的 `annotate` | 先关联媒体与合并应合并的声明，再按主体和名单校正标签与关联对象。经典模式涉及 `prime_alias`。最后计算分组 | 最终 `tag/group/detail/slot/subjects`，含关联对象类型、名称、编号及多对象。不能改变关系、顺序或合并边界 |
| [web/library_search.py](../../lol-audio-unpack/lol_audio_unpack/web/library_search.py) 的 `event_terms` → [web/library_index.py](../../lol-audio-unpack/lol_audio_unpack/web/library_index.py) | 根据原名、分类、英雄及真实媒体类型生成离线检索词。`music_sfx` 有独立处理 | 离线检索命中、原始事件及默认说明。无需在线游戏目录或增强包 |
| [app/layout.py](../../lol-audio-unpack/lol_audio_unpack/app/layout.py) 的 `_description`、`_stem` | 已有标题、大厅类型、首选事件、命名语言和同号来源都会影响输出 | 原有命名语言、文件名、相对路径与重试结果。详细解释不写入旧任务 |
| [lookup/labels.json](../../lol-audio-unpack/lol_audio_unpack/lookup/labels.json)、[lookup/skill_terms.json](../../lol-audio-unpack/lol_audio_unpack/lookup/skill_terms.json) 与 [web/resources.py](../../lol-audio-unpack/lol_audio_unpack/web/resources.py) | 现有词表及工作台资源由 LAU 提供。旧数据可能保存中文标签 | 稳定标识、旧标签还原、界面语言和游戏资料语言各自的行为。不要把译名当事件标识 |

共用内核负责可以独立判断的结构和类别。名册、媒体类型、离线快照、选中范围和输出路径仍由宿主掌握。入口的输入和用途不同，要各自与切换前对比，不能要求所有入口命中完全相同的集合。

## 已复核的基础结果

2026-12-26 另取 EUW1 Windows 16.24 的两份 GAME BIN 声明表对照 0.1.0 正式包。Python 和 Web/WASM 都符合事先记录的 16 条预期。阿卡丽皮肤 102 的 9 条初遇保留完整对象，`SonaSkin06` 的编号仍为 `06`。亚索原皮的 7 条中，W、R 各有两次声明，`Stop_sfx_Yasuo_YasuoQ3W_OnBuffDeactivate` 的技能标记为 `YasuoQ`，`Play_sfx_Yasuo_YasuoDashWrapper_cast` 为普通 `other`。这些声明均未排除。另验 28 条[共享样例](../core/tests/fixtures/baseline.json)，包含 5 条 TFT 排除。此处只验证分类和技能标记，不从声明推断播放位置。

使用现有两份常规英雄归档。下表按原 CSV 顺序保留所有浏览行，包括未关联媒体的声明，与[项目定位中的关联媒体统计](PROJECT_DIRECTION.md#在现有归档上分别调用两种判断)口径不同。各列可重叠。

| 归档 | 全部行 | 有关联媒体 | 非 other | 有细节 | target 非空 | 分类给出技能槽 | 匹配技能标记 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 16.22.8348910 en_US | 101,534 | 86,282 | 84,766 | 31,877 | 9,511 | 37,485 | 36,749 |
| 16.24.8476386 zh_CN | 102,006 | 86,637 | 85,186 | 31,984 | 9,533 | 37,720 | 36,982 |

这里比较 `classify` 和 `skill_marker` 两个入口。对象段还没有查名单，分类标签还没有经过 `annotate` 校正。两版各有 18 行初始标签为 `other` 但带有对象段。提前丢弃这些线索会影响后续的对话识别。

### 名单确认、技能检索与地图排除

2026-12-23 用补充接口后的 0.1.0 双包复核。两份英雄归档的基础字段摘要不变，排除均为 0，普通 other 分别有 16,768 和 16,820 行。逐条核对 Python 和 Web 轻量技能证据，均与完整结果及 LAU 原函数一致。

| 版本 | 带对象段 | 内核给出候选 | 当前资料确认 | 其中指定主款 | 其中多英雄 | other 可提升为对话 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 16.22 en_US | 9,511 | 8,243 | 8,188 | 1,610 | 17 | 4 |
| 16.24 zh_CN | 9,533 | 8,263 | 8,212 | 1,614 | 17 | 4 |

每版由 LAU Catalog 读取 173 个常规英雄。分别将 1,091 种完整对象段交给两端，候选逐行相同。按规范英雄名和原编号用同版资料确认对象，静态类型取稳定键，与原 `interactions._names` 对完整词给出的对象及顺序一致。按声明重数回填，多英雄的一行只计一次。两版各有 55、51 行虽有候选但未获确认。不能据此把指定主款改成普通英雄。

16.24 按英雄分组对照 LAU `search`，R、被动、Q、未知词分别命中 8,836、4,292、9,323、0 行，检索结果和证据一致。将已读入的事件按英雄分批，交错计时 6 轮，包含检索证据构造。R 检索中位数为原 LAU 98.52 ms、完整解析 129.69 ms、轻量接口 58.55 ms。亚索单英雄 50 轮分别为 1.23、1.79、0.65 ms。未计磁盘读取或应用启动。

| 客户端 | 六个地图范围 | 排除行 | 其中地图 22 | 普通 other | 排除外的分类差异 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 16.22 en_US | 34,345 | 16,182 | 16,180 | 30 | 0 |
| 16.24 zh_CN | 34,510 | 16,205 | 16,203 | 30 | 0 |

按 LAU `discover → read_units → declarations` 读取公共资源 0 和地图 11、12、22、30、453 的真实 BIN，保留分类、bank、原名、哈希和声明顺序。双端对照所有行，非排除行另与 LAU 的 tag、group、detail 和 target 对照。两版除地图 22 外，地图 12 和 453 各有一条排除。两版地图 22 又各有 60 条排除行的分类不以 MODE_TFT 开头。全部排除行的旧分类或分组会在直接覆盖时发生变化，须按 `excluded` 回退整行。仅普通 other 不触发该回退。

### 可复算的对照方法

输入是本地 `dist/plugin-reports/` 下的两份原始 CSV，不使用 `current/` 里的派生报告。原始归档不进 Git，正常构建和运行无需这些文件。对照时不需要生成新数据集。

1. 按 UTF-8 读取，允许表头有 BOM。保留原名大小写、空串、原始行序和重复项。读取 `内部名`、`原始分类`、`事件原名` 和 `事件哈希` 四列，哈希按原始字符串处理。
2. 对每行调用 `hint = classify(name, category, alias)`、`group = group_id(hint.tag, alias)` 和 `match = skill_marker(name, alias)`。`slot` 仅在 `hint.tag` 为 P、Q、W、E、R 时取该值，其他为空字符串。`marker` 为原始 `match.groupdict()` 或 `null`。
3. 逐行比较 `[alias, category, name, hash, hint.tag, hint.detail, hint.target, group, slot, marker]`。保留尚未确认的对象代号。与新内核比较时通过适配还原同一组字段，不用翻译后的标题代替。相同键出现多次时逐次对应。
4. 可用下面的摘要核对是否拿到了同一份输入和原输出。每行上述数组使用 Python `json.dumps`，设置 `ensure_ascii=False`、`sort_keys=True`、`separators=(",", ":")`，追加一个 LF，编码 UTF-8 后按顺序累计 SHA-256。摘要不同就查看逐行差异，切换以行为核验为准。

| 文件 | 源文件 SHA-256 | 基线字段序列 SHA-256 |
| --- | --- | --- |
| `16.22.8348910-en_US.csv` | `ad2539a7b136922620697b7e15ea6309e31dda1c63fbe2e8162dfae5e895106d` | `b4eb4b16d2c27b096e6821c164e7b1934177a4fe6ba4fb2e3f5bf1a9322f3d88` |
| `16.24.8476386-zh_CN.csv` | `390ea983da4bdf5ce45c0c2518e48edf931417b13c766636fe9bb8cf0336e802` | `bb8ff3b3a8eccec9bed3158e74ea5cb261c73f954df4450eeb6d9a2af60500cd` |

### 容易在重写时丢掉的判断

| 原名或输入 | 当前行为 | 如果只做简单字符串匹配 |
| --- | --- | --- |
| `Play_vo_Annie_Spell3DPCast` | 分类为 P，`skill_marker` 未命中。与下面一条一起查“被动”，LAU 的 `search` 只命中下一条 | 直接拿分类槽位代替技能检索会改变结果。16.24 有 738 行、16.22 有 736 行存在这种差别 |
| `Play_sfx_Annie_AnniePassivePrimed_OnBuffActivate` | 槽位 P，标记为 `AnniePassive` | 只取一个字母会丢失命中依据 |
| `Play_sfx_Fizz_FizzPiercingStrike_hit` | P 属于单词，不能判成被动 | 单字母前缀会误报 |
| `Stop_sfx_Annie_AnnieE_OnBuffActivate` | 能识别 E 标记。播放和停止仍由事件图决定 | 技能标记本身不能证明有可播放声音 |
| `Play_vo_Yasuo_Move2DFirstEnemyYone` | `movement / first_move_enemy`，候选 `Yone` | 只保留移动会丢失首次、敌方和对象 |
| `Play_vo_Ekko_EkkoVOCaitlyn_OnBuffCast` | 初判 `other`，保留 `Caitlyn`。当前名单确认是英雄后才可按对话分组 | 把所有 `other` 直接输出原名会跳过名单校验 |
| `Play_vo_AkaliSkin102_FirstEncounter3DEvelynnSkin65` | 保留初遇和目标皮肤 65 的候选。主体皮肤 102 与目标皮肤不能混用 | 找不到目标皮肤时不能拿原皮或炫彩替代 |
| `Play_mus_map11_location_baron`，分类 `MUS_Map11` | 地图组 `scene`，标签 `music`。给离线检索传入不同媒体类型时，SFX 分支为 `music_sfx`，MUS 分支为 `music` | 按名字猜容器会改变离线筛选 |
| `Play_sfx_DoomBots_Gameplay_HUD_timer_complete`，分类 `MODE_Ruby_Global_SFX` | `ui_alerts / interface` | 先按模式匹配会丢掉 HUD 提示 |
| `Play_item_3073_buffactivate`，分类 `ITEMS_Global` | `gameplay / item` | 只接受英雄事件会漏掉装备 |

最后三例已用明确输入单独复核 LAU 原函数，不计入上面的英雄 CSV。媒体类型分支是对同一个名字分别传参，不能据此断言该事件实际有两种媒体。

## 什么时候可以切换

1. **保留旧实现作对照。** 在相同版本、范围、语言和来源下分别调用原 LAU、新内核的 Python 绑定和 Web/WASM 绑定。先彻底移除增强包并断网，再核对上述基础字段、无媒体行、歧义和重复声明。新旧结果可以并行比对，不要求用户安装两套后端。
2. **沿原有入口验收。** 目录中复核最终对象和分类。分别用“初遇 易”“击杀 永恩”、技能名、原名和媒体 ID 比对工作台命中及来源。CLI、离线库按各自原行为对照。检查切换语言、目录缺资料、同号多来源、控制事件和预加载片段。独立核对地图、装备及已支持的特殊模式，未迁移的范围继续使用原路径。
3. **比对实际交付。** 已选事件、媒体 ID、来源、顺序与重数不变。核对描述式和默认命名、语言、预览路径、实际文件与历史重试。例如安妮普攻 2 的中文 `_description` 是“普攻 · Play_sfx_Annie_AnnieBasicAttack2_OnHit”，启用详细说明后也不能悄悄变成“普攻2 · 命中”。记录目录加载和交互等待，明显变慢须查明原因再切换。
4. **再装增强包。** 对同一批输入启用、禁用、换包、换回旧包，覆盖缺失、损坏、冲突和未匹配。只允许已约定的解释变化。最后用未参与规则设计的新客户端复核，特别检查新英雄和新皮肤。
5. **逐项处置差异。** 原有正确结果丢失、错误归类、候选或来源被吞、原名无法找回、命名或交付意外改变时，保留旧路径。原规则确实有误时，列出原输入、新旧结果、独立依据和影响范围，单独确认更正。相同输入下两套绑定也要一致。没有解释清楚的差异不能靠总数、增强命中或更新预期放行。

## 补充接口前的 Core 0.1.0 本地接入验证

2026-12-23 再次核对主仓 c7a04b9。使用当时的 0.1.0 双包，包括 Windows x64 的 cp310-abi3 wheel 和本地 npm 包里的 WASM，后者在 Node 中实例化。未加载增强或游戏数据。按[安装后复核](../core/README.md#安装后复核)逐条比较原函数、Python、WASM。两个源文件及两组输出摘要都与上表相同。

| 归档 | 比较行 | 只有槽位、无检索标记 | LAU 基础字段差异 | 双绑定差异 | Web 原有非 other 全部保留 | Web 原 other 新分类 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 16.22 | 101,534 | 736 | 0 | 0 | 36,791 | 47,975 |
| 16.24 | 102,006 | 738 | 0 | 0 | 37,056 | 48,130 |

- [共享样例](../core/tests/fixtures/baseline.json)还覆盖地图音乐、HUD 优先级、装备、播报、符文、召唤师技能、虚构新英雄、显式目标皮肤和未知原名。另取 knowledge/raw/events/maps 下 8,713 行非空原名，分别给空分类、MISC_Gameplay_SFX、MODE_Ruby_Global_SFX、ANNOUNCER_Global、NPC_Minions、ENV_Buildings、HUD_voicechat、MODE_Ultimates 和 ITEMS_Global。78,417 组初判和分组与原函数一致，两个绑定输出相同。这是构造的分类上下文，不能证明客户端实际归属。
- Python 入口另做一次只读对照。在进程内将初判和技能匹配替换为 wheel 结果后，用相同归档分批调用 search、annotate、event_terms 和中英文 _description。输入按英雄分组，检索 Q/W/E/R、被动和未知词。两次结果一致。另对照非 TFT 的稳定标签和未知值，英雄与地图共 76 组，两个绑定的重新分组结果均与主仓一致。对象校正使用 11 个代号的精简名单、空皮肤表和示例位置，另核对地图同名 SFX/MUS 分支。没有验证真实客户端全量名单。
- Web 参照当时本地尚无提交的 src/game/events.ts。把每行作为不同未加载 bank 的声明传入 relations，原有非 other 的 tag、group 和 slot 全部保留。新增分类只表示相对原 Web 入口的差异。另用下游现有 Vite 8.4.4 验证 ES 模块与 WASM 静态资源的构建。未解析音频图或加载真实媒体。
- 原始归档均参与了规则发现。未在真实工作台切换，也未验收完整文件路径、历史重试、试听、保存及新客户端泛化。继续按[分端切换清单](MIGRATION.md)复核。

## 本地 0.1.1 的结构解析与旧结果

用 [0.1.1 的 Windows wheel 和 Web 安装包](../core/README.md#安装后复核)对照 LAU c7a04b9。16.22 的 101,534 行与 16.24 的 102,006 行基础字段摘要仍与上表一致。两端逐行返回相同的分类、独立技能标记与可选结构。22 条[结构样例](../core/tests/fixtures/structures.json)包含真实正反例和一条故意更换尾部皮肤编号的反例，另复用既有 TFT 排除样例。

| 声明 | 16.22 | 16.24 |
| --- | ---: | ---: |
| 可提取结构 | 48,958 | 49,151 |
| 其中有关联媒体 | 48,630 | 48,822 |
| 结构与增强均有结果 | 46,441 | 46,630 |

[历史索引](V1_INVENTORY.md)中的 37 条动作和 48 条技能在两份归档上都可提取结构，逐项对照了动作、已有条件、槽位和阶段。阿狸的两个 `hit3DSkin04` 样本要求主体也为 Skin04，保留各自的飞弹组件。这里核对的是名字中的结构，旧工程的参数角色、批准范围与译文没有随之改变。

余下 6 条沿用基础解析。凯特琳的 `WSnare` 有模式限制，泽丽两条 `QPassiveReady_OnBuffActivate` 同时含就绪和激活，斯莫德的 `RMomMissileSweetspot` 和纳亚菲利两条 `PVFXMissile` 含专属组件。按槽位截断会抹去这些差别。

### 与已发布 0.1.0 同机比较

Windows x64 上用 CPython 3.15.3 和 Node 26.15.1 分别在同一进程加载两版安装产物。采用下文同一份 102,006 行输入及批量大小。每项预热两轮，再交替顺序各计十轮，表中为中位数。只有请求结构时才执行该项解析。

| 指标 | 发布版 0.1.0 | 本地 0.1.1 |
| --- | ---: | ---: |
| Python 单条遍历 / 批量，毫秒 | 150.72 / 105.35 | 149.36 / 103.19 |
| Web 单条遍历 / 批量，毫秒 | 94.35 / 108.59 | 98.24 / 103.25 |
| Python / Web 技能标记，毫秒 | 48.09 / 58.55 | 46.07 / 61.33 |
| Python / Web 结构，毫秒 | 无 | 69.67 / 87.92 |
| Windows wheel 字节 | 148,263 | 162,371 |
| WASM / JS 字节 | 26,384 / 3,424 | 46,155 / 3,988 |
| 分别 gzip 后合计字节 | 13,982 | 22,688 |
| 分别 Brotli 后合计字节 | 12,168 | 19,353 |

Python 批量分类十轮分别为 94.15–141.08 和 94.12–134.45 ms，Web 为 94.47–132.36 和 80.40–128.78 ms。机器负载波动较大，不能据此断言提速。Web 即使不调用新接口，随包加载的两项资源也多 7,185 字节（Brotli）。未测浏览器首屏或实际播放。

## 性能与体积

用 `core/tests/benchmark.py` 对相同输入复测，命令见[安装后复核](../core/README.md#安装后复核)。以下为 0.1.0 补充接口前后的同机数据。

使用 16.24.8476386 zh_CN 全部 102,006 条声明，保留同名、无媒体和未识别项。Windows x64、CPython 3.15.3、Node 26.15.1、Rust 1.100.1。先读完 CSV，单条逐一调用，批量每次最多 1,024 条。每种模式先预热一次，再计五次取中位数。计时包含两端公开 API 的结果构造，排除 CSV 读取、进程传输和实例初始化。时间越小越好。

| 指标 | 补充接口前同机复测 | 补充接口后 |
| --- | ---: | ---: |
| Python 单条遍历 / 批量，毫秒 | 96.97 / 91.32 | 89.60 / 89.12 |
| Web 单条遍历 / 批量，毫秒 | 75.56 / 72.47 | 76.55 / 74.17 |
| Python / Web 仅取技能证据，毫秒 | 无独立接口 | 33.42 / 45.37 |
| Python / Web 解析 1,091 种对象，毫秒 | 无独立接口 | 0.60 / 3.53 |
| Windows wheel 字节 | 121,344 | 147,701 |
| WASM / JS 字节 | 20,325 / 2,424 | 26,384 / 3,404 |
| 两个资源各自 gzip 后合计字节 | 10,763 | 13,970 |
| 两个资源各自 Brotli 后合计字节 | 9,482 | 12,157 |

此次批量完整解析五次范围为 Python 87.59–89.93 ms、Web 73.88–75.26 ms。轻量检索分别为 32.02–33.80 和 44.69–45.77 ms。对象按 CSV 中 173 个内部名和不同的非空 target 一次传入，分别为 0.56–0.64 和 3.22–4.90 ms，不含读取名单、确认主款或翻译。只沿能完整匹配的后缀扩展，减少未知词重复扫描。两端运行时增加对象词、拆分和接口代码，Brotli 合计多 2,675 字节。许可文件只影响安装包体积。小幅耗时变化随机器负载波动，Node 结果不代表浏览器首屏。
