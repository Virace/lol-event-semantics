# 贡献指引

先按[项目定位](docs/PROJECT_DIRECTION.md)判断改动归属。能从完整原名与已知范围独立判断的通用结构归基础内核。依赖具体英雄、历史 ID 或译名的解释归语义增强。提交例子时保留完整原名、范围、现有显示和应当区分的反例。

贡献前请确认有权按 [AGPL-3.0-only](LICENSE) 提供该内容。保留第三方来源及许可说明，不提交游戏资产、凭据或本地安装路径。项目的 [NO CLAUDE 请求](NOTICE) 不增加授权条件。

## 修改通用分类

先核对[原行为与切换条件](docs/LAU_BASELINE.md)。在 core/src 改判断，保留反例、原名和适用范围。改动前后分别检查分类与技能标记，再按[双端复核](core/README.md#安装后复核)消费安装包。规则变化会影响筛选或命名时，列出受影响的完整声明和旧结果。

跨英雄、跨版本的结构在增强中反复出现时，也可以提议增加内核大类。先用共享语料列出命中和不该命中的样本。判断是否仅凭三项输入就能稳定区分，记录标签及分组变化，按[性能复核](docs/LAU_BASELINE.md#性能与体积)比较双端时间和传输体积。无需让消费者安装语料。

## 给可选翻译插件贡献规律

从一组容易混淆的真实声音开始。提供完整原名、所在英雄或其他范围、希望分清的差别，以及能独立证明含义的资料。再找一个外形相近但不能这样解释的例子。不要提交客户端路径、游戏文件或大批导出。

例如可以对照安妮本人的普攻和提伯斯的普攻。给安妮的规则加一个宽松前缀会把两者混在一起。若没有独立的提伯斯规则，第二条保留原名。已有规律只是多命中新皮肤时无需提交。只遇到一个无法解释的工程名也无需补词。

优先核对[整名判定](PROJECT_DESIGN.md#事件翻译插件)和[调用示例](docs/EVENT_PLUGIN.md)。[插件选词文件](enhancement/data/event-plugin.yaml)限定可用的动作、组件、阶段、条件、对象、对话和历史别名。修改后用 `uv run --python 3.15 enhancement/scripts/build_event_plugin.py` 重新构建，再跑 `uv run --project enhancement --locked python -m pytest enhancement/tests/test_event_plugin.py -q`。有常规英雄归档时[复查同名项和旧结果](docs/EVENT_PLUGIN.md#验证一次更新)，优先看「失去区分」「不再增强」和「含义或用词变化」。不要手改生成物、把 V1 候选当作正确答案，或给每个未翻译事件建立审核任务。

### 什么时候可以固定一条规律

1. 先写清适用的主体、完整写法、能解释的字段、拒绝边界和中文依据。交叉检查不同英雄或皮肤，保留至少一个能推翻过宽规则的近似例子。英雄特例只在它有证据的范围内使用。
2. 固定规则后，用未参与归纳的真实补丁输入复查。分别记下能复现该写法的独立构建、英雄数、皮肤数、冲突和未解释的尾部。重复采集、同版多语言、累计语料中的历史重复项不增加独立补丁数。新版本没有出现该写法时记为无样本。
3. 只有跨补丁复现、含义有依据、反例仍被拒绝、必要差异都保留的写法才进入常用包。维护者复核一次规则及影响范围。新增命中不继承 V1 的审核标签，也不要求逐条人工确认。

### 下一次更新要看什么

| 对照 | 发现什么 | 怎么处理 |
|---|---|---|
| 同一套规则读新旧声明 | 新皮肤和已有写法 | 复用，不改规则 |
| 同一批声明分别用新旧规则 | 旧含义改变、条件丢失、同名标题增多 | 回到完整原名核对受影响的一组规则 |
| 同一完整 ID 出现互斥槽位 | 解释不再唯一 | 局部停止增强，保留证据，不改其他英雄 |
| 多条难以分辨的声音共用新写法 | 可能值得新增通用规则 | 按实际用途和可证明的差异排序 |
| 零散工程词 | 当前无可靠解释 | 不处理，原名长期有效 |

## 更新语料和参考

按[现场采集](docs/COLLECTION.md)取得当版原名，用[浏览归档](docs/CORPUS.md)核对同名声明和未关联的事件。查游戏内用词或更新双语数据见[参考更新](docs/REFERENCE.md)。候选写到 `dist/`，保留现有来源和审核决定。

## V1 历史维护参考

以下命令仅用于历史复核。先[取回固定快照](docs/V1_INVENTORY.md#取回旧工程)，按照快照中的 `v1/README.md` 准备目录，从该快照的 `v1/` 运行。双包交付无须执行旧刷新。

背景知识（流水线怎么运转、新版本怎么被消化）见
[docs/UPDATE_WORKFLOW.md](docs/UPDATE_WORKFLOW.md)。

## 你可以扩充什么（按常见程度排序）

### 1. 展示词表 `rules/display_labels.yaml`

所有中文展示词条的单一来源，按分节组织：

| 分节 | 内容 | 例子 |
|---|---|---|
| `phase` | 相位/阶段词 | `leadin: 引入`、`rankone: 1级` |
| `action` | 皮肤动作词 | `dance: 舞蹈`、`recall: 回城` |
| `counterpart` | 交互对象官方译名（地区/野怪/皮肤系列…） | `Zaun: 祖安`、`Elderwood: 永恒之森` |
| `announcer.event / team / subject / mode` | 播报事件词干/队伍/主体/语音包 | `PentaKill: 五杀`、`HeroEnemyTeam: 敌方英雄` |
| `shop.action / subject` | 商店老板动作词与对象（装备名/条件） | `SpiritVisage: 振奋盔甲` |
| `maps` | 地图 id → 中文名 | `12: 嚎哭深渊` |

**门禁设计：表外词条不会出错误文案，只会回落 legacy 展示。** 所以补词条
的收益是覆盖率，风险是译名错误——因此有硬性核验要求（见下）。

### 2. 英雄规则分片 `rules/contextual/champions/<英雄>.yaml`

当某英雄的事件名用了非标准 token（技能内部代号、缩写、彩蛋名），需要
一个分片告诉拆解层它的语义。参考现有 120+ 分片的写法（如 `Ashe.yaml`
的 `VolleyRank2`＝W 技能等级语音）。

### 3. 俗名兜底 `overrides/champion_nicknames.yaml`

官方三数据源都没有的社区俗称（如 Irelia=刀妹）放这里，纯数据可扩展。

### 4. 代表样例 `tests/fixtures/normalized_translation_cases.json`

每条样例锁定一个事件名应产出的 frame 结构（`expected_frame_type` 与
`required_roles`）；`zh_cn_*` 与 `notes` 字段记录当时核验过的文案与依据，
仅作文档参考，测试不逐字回归文案——修订词条不会挂测试。

## 核验要求（硬性）

**每个中文词条必须有一手来源，禁止凭记忆或社区惯称直填。** 来源优先级：

1. **国服客户端字符串表**（CommunityDragon 镜像，中英同键对照）——播报
   词、玩法术语的首选；
2. **Data Dragon** `zh_CN`/`en_US` 同版本同 id 成对数据——装备名、英雄/
   皮肤名；已删除的老装备可回溯历史版本（如 `8.24.1`、`7.24.2`）；
3. 官方公告/官网——上面两者覆盖不到时。

社区惯称与官方词不一致的真实案例（都已进词表注释，供警惕）：
Godlike=接近神（非「超神」）、Rampage=接近暴走（非「暴走」）、
Brawl=神木之门（非「乱斗」）、Rakan=洛（非「拉坎」）、
Anima Squad=幻灵战队。

**语义没证实的词不要猜。** 表外回落是安全的，错词条是有害的。仓库里
有一批刻意留白的例子（Shopkeeper 的 `CountSeven`、播报 `Shutdown` 三态
的主体方向），都在等更硬的证据。

## 提交 PR 前的验证

```powershell
# 1. 默认静态与类型门禁
uv run ruff check src scripts tests
uv run mypy

# 2. 全量重建 + 校验 + 棘轮（任一步失败即停）
uv run python scripts/run_full_refresh.py `
  --raw-root raw\events --reference-root ../knowledge/reference `
  --runs-root dist\runs --baseline data\quality-baseline.json

# 3. 全量测试
uv run python -m pytest

# 4. 抽查你影响到的事件
uv run lookup-normalized-event --event <事件名> --mode main
```

复核历史生成链时，按原版要求检查静态分析、类型检查和 pytest 结果，确认校验无错误、质量棘轮未退化，并抽查文案是否自然、无歧义。
只改历史文档或不影响生成数据的工具配置时，可按快照内 `PROJECT_STANDARD.md` 的分层门禁省略完整刷新并说明原因。

## 什么不建议在 PR 里改

- **拆解/翻译层代码**（`src/lol_event_semantics/`）——除非你在实现新的
  frame 类型并且先开 issue 讨论过设计；
- **`raw/events/`**——原始语料是不可变源数据，由更新流水线维护；
- **`data/quality-baseline.json`**——基线由维护者在指标改善后收紧；
- 绕过词表门禁往文案里塞英文 fallback——这是设计上明确禁止的。
