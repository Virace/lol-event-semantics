# 可选事件翻译插件

只需 [event_plugin.py](../enhancement/src/lol_event_enhancement/event_plugin.py) 和同目录的 `zh_CN.json` 即可离线解释英雄音频事件。支持 Python 调用、命令行和跨程序逐行查询。**当前生成格式 3，读取器兼容格式 1、2。V4 尚未接入。** [两版对照](EVENT_PLUGIN_RESULTS.md)使用本机两套客户端的归档。旧命令 `lookup-normalized-event` 只适用于[历史 V1 数据集](../CONSUMPTION.md)。

用户在安妮的列表中看到六条「普攻」。其中三条是出手、弹道发射、命中，另外三条属于变体 2。插件的工作就是把这些差别告诉用户，同时让他随时能复制完整原名。移除翻译文件后，列表恢复原有标题，六条声音仍在原处。

再看格雷福斯。这两条语音在两套真实客户端的 V4 基础分类里都叫「移动」。

| 事件原名 | 插件应如何处理 |
|---|---|
| [`Play_vo_Graves_GravesMove_cast3D`](../knowledge/raw/events/champions/104.txt#L342) | `GravesMove` 是[完整的 E 技能 ID](../knowledge/reference/champions/Graves.yaml#L78)。补充「E · 施放」，国服宿主可以带上「快速拔枪」 |
| [`Play_vo_Graves_Move2DStandard`](../knowledge/raw/events/champions/104.txt#L347) | 保留 V4 的「移动 · 常规」，不添加技能信息 |

若先删掉所有 Graves，两条都会留下以 Move 开头的词，完整技能 ID 就没法查了。

- [调用一次](#调用一次)
- [从其他程序批量查询](#从其他程序批量查询)
- [哪些信息可以显示](#哪些信息可以显示)
- [整名怎样匹配](#整名怎样匹配)
- [数据文件](#数据文件)
- [加载、更新与卸载](#加载更新与卸载)
- [以后怎样接入 V4](#接入-v4)
- [验证一次更新](#验证一次更新)

## 调用一次

在仓库根目录执行。构建脚本只用本地参考和规则，uv 首次运行可能需要准备解释器和 YAML 依赖。

```powershell
uv run --python 3.15 enhancement/scripts/build_event_plugin.py
uv run --no-project --python 3.15 python -I -S -B dist/plugin/event_plugin.py --json Graves Play_vo_Graves_GravesMove_cast3D Play_vo_Graves_Move2DStandard
```

第二条命令逐行输出一条 E 的说明和 `null`。去掉 `--json` 可看到「E · 施放」和完整的移动事件原名。默认读取脚本旁的 `zh_CN.json`，也可用 `--data 文件名` 指定数据。命令行用非零退出码报告整包不可用，便于排查配置。

### 从其他程序批量查询

程序可以只启动一次读取器。给标准输入写 UTF-8 JSON，每条请求占一行。读取器按原顺序逐行返回 UTF-8 JSON 并立即刷新。这样既能一问一答，也能一次发送多个英雄。用 PowerShell 可以直接试以下三条。

```powershell
@'
{"scope":{"kind":"champion","alias":"Annie"},"raw_event_name":"Play_sfx_Annie_AnnieE_OnBuffActivate"}
{"scope":{"kind":"champion","alias":"Naafiri"},"raw_event_name":"Play_vo_Naafiri_NaafiriR_cast3D"}
{"scope":{"kind":"champion","alias":"Xayah"},"raw_event_name":"Play_vo_Xayah_Chat3DRakanFar_Move2DStandard05_Chat4"}
'@ | uv run --no-project --python 3.15 python -I -S -B dist/plugin/event_plugin.py --jsonl
```

依次得到含「E · 效果激活」的对象、`null`、含「对话4 · 洛（远处） · 常规移动05」的对象。调用方按行对应自己的声明，同名声明也要留在原来的位置。大批量输入时要同步读取输出，或使用能同时收发标准流的进程接口。

| 退出码 | 调用方怎样处理 |
|---|---|
| `0` | 请求是 JSON 对象。范围不明、缺少字段、未命中或冲突的行返回 `null`，其余行照常可用 |
| `1` | 数据包不可读或不兼容，整批沿用原显示。诊断写入标准错误 |
| `2` | 参数错误，或输入含坏行。坏行包括空行、编码错误、重复键、非标准数字（如 `NaN`）、其他无效 JSON 和非对象，各占一行 `null`，结束时在标准错误汇总次数及首行号 |

标准输入只允许第一行有 UTF-8 BOM。`--jsonl` 不与命令行英雄名、事件名或 `--json` 混用。宿主应保留进程出错、输出提前结束时的基础显示。

### 在自己的程序里使用

把 `dist/plugin/event_plugin.py` 和 `dist/plugin/zh_CN.json` 放在自己的程序旁边。下面的程序可以在没有游戏、V4、V1 或第三方库的 Python 3.12+ 环境中执行。

```python
from pathlib import Path
from event_plugin import load_optional

plugin = load_optional(Path(__file__).with_name("zh_CN.json"), on_error=print)
event = {
    "raw_event_name": "Play_vo_Lulu_LuluW_cast3DAlly",
    "scope": {"kind": "champion", "alias": "Lulu"},
}
row = plugin.describe(event) if plugin else None
print(" · ".join(row["parts"]) if row else event["raw_event_name"])
```

宿主只在启用或替换时装入一次，然后按需对当前事件调用 `describe(event)`。未配置时传入 `None`。文件缺失、损坏或格式不符时，`load_optional` 返回 `None`，可选的 `on_error` 回调只收到一次诊断。已有基础标题的程序在两种空结果下都保留原来的标题。已有字节的调用方可直接用 `EventPlugin(data)`，由调用方处理无效包的 `ValueError`。

输入举例

```json
{
  "raw_event_name": "Play_vo_Lulu_LuluW_cast3DAlly",
  "scope": {"kind": "champion", "alias": "Lulu"}
}
```

命中时返回一份新的描述。普通程序将 `parts` 用「 · 」连接即可得到「W · 施放 · 友方」。

```json
{
  "raw_event_name": "Play_vo_Lulu_LuluW_cast3DAlly",
  "actor": "Lulu",
  "action": "spell",
  "slot": "W",
  "phase": "cast",
  "side": "ally",
  "parts": ["W", "施放", "友方"]
}
```

无法唯一确定完整含义时，返回 JSON 的 `null`。它只表示**这条没有可用的补充说明**。宿主自己的基础标签、媒体和错误提示都继续有效。插件不生成占位标题，也不要求用户提交反馈。

```text
基础显示 = 原有显示逻辑(事件)
如果读取器可用
    解释 = 读取器.describe({raw_event_name: 原名, scope: 已核实范围})
    如果解释与当前事件一致，且没有覆盖掉原有细节
        显示 = 合并已知名称和解释的显示片段
    否则沿用基础显示
完整原名和这条事件的媒体始终取自宿主
```

### 输入约定

| 字段 | 约定 |
|---|---|
| `raw_event_name` | 宿主从当前声明取得的完整原串。不得修剪、改大小写、去编号或预先删除英雄名 |
| `scope.kind` | 仅接受 `champion`，专指已核实的常规英雄来源。地图、经典模式、未知来源不得伪装成常规英雄 |
| `scope.alias` | 来源英雄的内部名，如 `Annie`。来自宿主资料，不能由本次猜测的技能或中文标题反推 |

只靠原名、来源范围和已载入的数据文件判定。只有原名而无可靠范围的程序先使用原名。界面语言、音频语言、媒体 ID、技能显示名和选中的皮肤都不作为判定凭据。共享皮肤可以引用其他皮肤的事件，不能用用户当前选中的皮肤号改写名字里的编号。

### 返回约定

| 字段 | 含义 |
|---|---|
| `raw_event_name`、`actor` | 必有。原名原样回传。确认主体符合范围后，沿用 `scope.alias` 的拼写 |
| `action`、`parts` | 必有。动作键如 `basic_attack`、`crit_attack`、`spell`、`kill`、`dialogue`。`parts` 是按顺序显示的非空纯文本短语列表，无需宿主自己翻译枚举 |
| `skin_token` | 主体明写的皮肤标记，如 `Skin08`。保留前导零，不代表用户选择或实际归属 |
| `slot`、`spell_variant` | 仅技能有 `slot`，取 `P/Q/W/E/R`。若为 `AkshanE3`，两项分别为 `E` 和字符串 `"3"`，显示「E3」 |
| `component`、`variant` | 组件如 `attack`、`left_missile`、`shuriken_flip_missile`。`variant` 保留攻击、待机或组件编号。`KaisaQLeftMissile6` 给出 `slot=Q`、`component=left_missile`、`variant="6"` |
| `phase`、`phase_variant` | 攻击、技能及分段音效返回阶段。`NeekoQ_hit3` 给出 `phase=hit` 和 `phase_variant="3"`。与 `spell_variant` 分开，不能读成 Q3 |
| `segment` | 音效有分段且还带起止时出现。`loop_buffactivate` 表示 `segment=loop` 和 `phase=audio_start` |
| `side`、`condition` | `side` 为 `ally` 或 `enemy`。`condition` 记录完整条件，例如 `minion`、`self`、`first_move`、`general`。不推断谁施放或谁收听 |
| `dimension` | 需要保留的显式 `2D` 或 `3D` 标记，如 `cast2D` 或信号语音。`cast3D` 仍用既有「施放」。字段省略时不得反推实际音源或播放方式 |
| `target` | 名称中明确的对象，如 `{"kind":"champion","alias":"Ahri"}`。另有 `group` 和 `monster`。不推断说话者、敌我或媒体归属 |
| `dialogue` | 搭档 `partner`、距离 `distance`、动作原词 `cue`，及有明确编号时的 `cue_id`、`chat_id` 和可选 `take`。所有编号都是保留原拼写的字符串 |

不适用的字段省略。没有条件不等于「通用」。编号不代表段数、等级、实际触发次数或对话顺序。`parts` 已省略与范围一致的主体，跨英雄混排时宿主应另行标明对应英雄。程序应按字段角色合并信息，勿依靠固定的短语数量、位置或中文子串猜含义。

## 哪些信息可以显示

同一个 `OnCast`，用于攻击时写「出手」，用于技能时写「施放」。下表用当前构建包和后文的格式 1 示例包都能复现。范围指调用方实际知道的来源。

| 范围 | 完整原名 | 结果或理由 |
|---|---|---|
| Annie | `Play_sfx_Annie_AnnieBasicAttack_OnCast` | 普攻 · 出手 |
| Annie | `Play_sfx_Annie_AnnieBasicAttack2_OnMissileLaunch` | 普攻2 · 弹道发射 |
| Annie | `Play_sfx_Annie_AnnieBasicAttack2_OnHit` | 普攻2 · 命中 |
| Annie | `Play_vo_AnnieQ_cast3D` | Q · 施放。完整 ID、施放尾部和英雄范围相符 |
| Annie | `Play_sfx_AnnieSkin08_AnnieQ_OnHit` | Q · 命中。保留 `skin_token=Skin08` |
| Olaf | `Play_vo_Olaf_OlafRecklessStrike_cast3D` | E · 施放。整词指向 E，不能把 Reckless 的 R 当大招 |
| Graves | `Play_vo_Graves_GravesMove_cast3D` | E · 施放。保留完整技能词 |
| Graves | `Play_vo_Graves_Move2DStandard` | 不增强。Move2DStandard 不等于 GravesMove |
| Fizz | `Play_sfx_Fizz_FizzPiercingStrike_OnCast` | Q · 施放。依据包内已核实的历史别名，缺少别名时不增强，不能取 P |
| Lulu | `Play_vo_Lulu_LuluW_cast3DEnemy` | W · 施放 · 敌方。与友方分开 |
| Urgot | `Play_vo_UrgotSkin41_FirstEncounter3DAhri` | 初遇 · 阿狸。保留 `skin_token=Skin41` 与 `target.alias=Ahri` |
| Naafiri | `Play_vo_Naafiri_NaafiriR_cast3D` | 不增强。完整 ID 仍有两个槽位解释 |
| Annie | `Play_sfx_AnnieTibbers_AnnieTibbersBasicAttack2_OnHit` | 不增强。提伯斯不能套用安妮本人的规则 |
| Urgot | `Play_sfx_UrgotSkin41_R_GrindersOut` | 不增强。不能只凭 R 忽略后面的工程词 |
| Annie | `Stop_sfx_Annie_AnnieQ_OnMissileLaunch` | 不增强。保持宿主的控制动作信息 |
| Kayle | `Play_vo_KayleSkin42_Chat3DMorgana_Move3DKayle01_Chat2` | 不增强。对话中引用了移动，不得截取为移动事件 |
| Lulu | `Play_vo_AnnieQ_cast3D` | 不增强。这是故意给错范围的反例 |

格式 2 还会保留原本容易混淆的编号、条件和阶段。下表用当前构建包复现。

| 范围 | 完整原名 | 插件中文 |
|---|---|---|
| Annie | `Play_sfx_Annie_AnnieE_OnBuffDeactivate` | E · 效果结束 |
| Caitlyn | `Play_sfx_Caitlyn_CaitlynBasicAttack_OnMissileCast` | 普攻 · 飞弹施放 |
| Akali | `Play_sfx_AkaliSkin02_AkaliBasicAttackPassiveMeleeMinion_OnHit` | 普攻 · 命中 · 被动近战（小兵） |
| Kaisa | `Play_sfx_KaisaSkin01_KaisaQRightMissile6_OnHit` | Q · 右侧飞弹6 · 命中 |
| Neeko | `Play_sfx_NeekoSkin01_NeekoQ_hit3` | Q · 命中3 |
| Aatrox | `Play_sfx_Aatrox_Dance3D_loop_buffactivate` | 舞蹈 · 循环 · 开始 |
| Zoe | `Play_vo_Zoe_Move2DFirstEnemyEzreal` | 首次移动 · 敌方 · 伊泽瑞尔 |
| Xayah | `Play_vo_Xayah_Chat3DRakanNear_Taunt3DGeneral01_Chat2_01` | 对话2 · 洛（近处） · 通用嘲讽01 · 变体01 |

格式 3 能区分同一技能里的专属组件。阿卡丽的两条 E 分别有[手里剑与二段攻击的依据](../knowledge/rules/contextual/champions/Akali.yaml#L4)。布兰德的 `firemark2_loop3` 同时含有组件编号 `variant="2"` 和阶段编号 `phase_variant="3"`。巴德的 `01` 只给出组件编号，不能据此补一个阶段。

| 范围 | 完整原名 | 结果或理由 |
|---|---|---|
| Akali | [`Play_sfx_Akali_AkaliEmis_OnMissileLaunch`](../knowledge/raw/events/champions/84.txt#L718) | E · 隼舞手里剑 · 弹道发射 |
| Akali | [`Play_sfx_Akali_AkaliEbattack_hit`](../knowledge/raw/events/champions/84.txt#L716) | E · 隼舞二段攻击 · 命中 |
| Brand | [`Play_sfx_Brand_P_firemark2_loop3`](../knowledge/raw/events/champions/63.txt#L464) | 被动 · 灼烧标记2 · 循环3 |
| Bard | [`Play_sfx_BardSkin08_P_Drone_01`](../knowledge/raw/events/champions/432.txt#L105) | 被动 · 木灵01 |
| Akali | [`Play_sfx_Akali_AkaliEmis_cloudhit`](../knowledge/raw/events/champions/84.txt#L719) | 不增强。`cloudhit` 与普通 `Hit` 并存，只取「命中」会丢掉区别 |
| Caitlyn | [`Play_sfx_Caitlyn_CaitlynWSnare_OnBuffActivate`](../knowledge/raw/events/champions/51.txt#L494) | 不增强。[`WSnare` 的依据](../knowledge/rules/contextual/champions/Caitlyn.yaml#L12)限于 Jade 模式，不能套用到常规英雄音效 |

## 整名怎样匹配

先保留完整输入，标记可能的区间，再验证每种读法。允许多个候选引用同一段字符。只有**整条解释成立**后，才决定标题可以省略什么。

以 [安妮的原名](../knowledge/raw/events/champions/1.txt#L311) 为例。下标从 0 开始，区间左闭右开。

```text
Play_vo_AnnieQ_cast3D
        Annie          [8, 13)  能匹配英雄
        AnnieQ         [8, 14)  同时可能是完整技能 ID
             Q        [13, 14)  一个字母，只是线索
               cast3D [15, 21)  完整的施放尾部
```

这里没有单独的英雄段。用 `scope.alias=Annie` 查 [Annie 的完整技能 ID](../knowledge/reference/champions/Annie.yaml#L206)，`AnnieQ` 唯一映射到 Q，再验证完整尾部。若从包中拿掉该 ID，即使 V4 自己已标记 Q，插件也必须返回空结果。

[纳亚菲利的参考数据](../knowledge/reference/champions/Naafiri.yaml#L243)提供了更强的反例。`NaafiriR` 在 game_data 的 R 和 data_dragon 的 W 下都有记录，`NaafiriW` 也有相反的两种指向。出现次数和规则加载顺序都无法消除这一冲突。

### 当前接受的结构

大括号代表一个整体，方括号表示可选的完整片段。只处理 ASCII 原名，前缀、大小写、分隔符和结尾都要符合结构。其他来源、TFT/TFTM 和控制动作直接留给宿主。

```text
前缀     Play_vo_ 或 Play_sfx_
主体段   {英雄内部名}[Skin{数字串}]
攻击     {前缀}{主体段}_{英雄内部名}{攻击整词}[变体]_{攻击尾部}
技能     {前缀}{主体段}_{完整技能ID}[技能编号 或 组件及其可选变体]_{技能尾部}
专属组件 {前缀}{主体段}_{核实的组件拼写}[组件编号]_{该组件允许的完整尾部}
短技能   Play_vo_{完整技能ID}_{单段技能尾部}
动作音效 Play_sfx_{主体段}_{音效动作}_{音效尾部}
语音     Play_vo_{主体段}_{语音整词 或 互动前缀及完整对象}
对话     Play_vo_{主体段}_Chat3D{搭档}{Near 或 Far}_{动作}[{两位编号}_Chat{编号}[_{两位变体}]]
```

1. 主体段必须完整等于当前英雄内部名加可选皮肤标记。仅英雄别名唯一对应时忽略 ASCII 大小写。皮肤数字串用 `[0-9]+`，攻击变体用 `[1-9][0-9]*`。完整技能 ID、动作和尾部逐字匹配。攻击词前的第二个英雄名也必须与范围一致。
2. 技能 ID 按当前英雄查表。短技能还要求 ID 以该英雄别名起始。`RellW_Dismount` 是[完整 ID](../knowledge/reference/champions/Rell.yaml#L325)，`hit_minion` 是完整尾部。读取器分别尝试单段、双段尾部，不能在首个下划线处提前结束。
3. 只有完整的「英雄内部名 + Q/W/E/R」技能 ID 与槽位一致，才允许追加选定的技能编号。通用组件还需验证左侧完整 ID、组件拼写、阶段和适用范围。`RecastMissile` 限厄加特 R，左右飞弹限卡莎 Q。专属组件另查英雄、事件前缀和整段拼写。布兰德音效里允许 `P_detonate4`，不能凭 `P` 接受 `P_OnCast`。
4. 尾部按动作分别查表。`cast3DAlly`、`cast3DEnemy` 和 `cast3D` 不能互相吞掉条件。带主体的语音技能可以在 `cast3D` 或 `hit3D` 后跟一个完整英雄或群体名。动作音效的 `buffactivate` 译作「开始」，技能的 `OnBuffActivate` 译作「效果激活」。
5. 互动要求前缀允许的一个完整对象。只给出群体名时不细分阵营、族群和地区。英雄后缀皮肤、多对象连写或词义有冲突时不截取前半段。对话只接受已核实的霞洛配对及距离各自允许的动作。`Move2DStandard` 在对话里可以描述底层动作，单独出现仍沿用宿主。
6. 两种完整解释涉及的角色、条件、编号等全部相同才可合并。存在禁用 ID、互相冲突的完整读法、未解释的前缀或尾部时，返回空结果。

### 面向维护者的量化

建议在离线诊断中记录以下事实。线上返回值保持简短，不把分数显示给用户。

| 检查 | 记录值 | 通过条件 |
|---|---|---|
| 完整性 | 未解释的原串区间，重叠区间只计一次 | 空集。技术前缀与分隔符也必须符合结构 |
| 主体 | 范围、主体段、动作主体的关系 | 一致，或短技能满足独立的完整 ID 规则 |
| 对象与技能 | 每个必需角色的候选集合 | 各有唯一解，无禁用映射 |
| 冲突 | 互斥解释、范围冲突、未允许的角色 | 零项 |
| 结果 | 去重后的完整语义元组数 | 恰好 1 个，且每个必要差异都体现在显示中 |

每个判断都能由一条反例推翻。匹配次数多、跨皮肤重复、最长字符串等可以帮助挑选值得研究的写法，不能抵消冲突。

## 数据文件

可选数据为单一 UTF-8 JSON 文件 `dist/plugin/zh_CN.json`。程序内置可信的读取器，用户更换的是数据。没有目录扫描、联网拉取、脚本加载、通用表达式语言或数据库服务。不要从用户提供的数据目录动态导入代码。

[构建器](../enhancement/src/lol_event_enhancement/event_plugin_build.py)只选取有 Data Dragon 中文名的常规英雄，核对参考清单和来源。按英雄和完整 ID 聚合全部槽位证据。唯一对应被动的完整 ID 可指向 P，发生冲突时保留 `null`。历史别名先核实英雄、规则种类、适用范围和依据。[选词文件](../enhancement/data/event-plugin.yaml)列出接受的拼写。[阶段表](../knowledge/rules/phases.yaml)、[展示词表](../knowledge/rules/display_labels.yaml)和[常用词](../knowledge/rules/normalization.yaml)提供已核实的含义和用词。

相同输入生成相同字节，不写入游戏补丁号、路径或时间。构建先验证数据，再将读取器和 JSON 分别写入 `dist/plugin/`。升级格式时，先更新可信读取器，再换数据包。格式 1、2 仍按各自的原协议读取。旧程序遇到不兼容的新包应停用增强。

### 格式 3

`format=lol-event-labels/3` 沿用下列[格式 2](#格式-2)各表，另须提供 `spell_components`。按 `sfx` 或 `vo`、英雄内部名、组件拼写依次查表。例如 `spell_components.sfx.Akali.AkaliEmis` 的内容如下。

```json
{
  "slot": "E",
  "key": "shuriken_flip_missile",
  "label": "隼舞手里剑",
  "tails": ["Hit", "land", "OnMissileLaunch"]
}
```

- `slot` 为该英雄已有的槽位。`key` 对应返回的 `component`，`label` 用在 `parts`。构建时从指定英雄的人工高置信度技能组件规则取这三项。前缀限制必须吻合，带模式等无法保留的限制时拒绝构建。选词文件里的 `alias` 仅用于引用源规则。
- `tails` 逐一列出允许的完整 `spell_tails` 键。可选 `variants` 列出在组件拼写后允许的编号字符串 `"1"` 至 `"9"`，空串表示无编号，省略此表只接受无编号。另一种写法是将 `"01"` 至 `"09"` 直接列为尾部，保留前导零并省略阶段，此时不再追加前一种编号。
- 只匹配列出的组合。专属组件不写入通用技能 ID 表。遇到该拼写的禁用 ID、槽位矛盾或另一种不同的完整解释，这条事件返回空结果，其他拼写仍然可用。

### 格式 2

程序读取 `format=lol-event-labels/2`、`locale=zh_CN` 和下表全部字段。完整数据以构建结果为准。除 `spell_variants` 是字符串列表外，各表均为 JSON 对象。每个动作的有效键和组合由[读取器](../enhancement/src/lol_event_enhancement/event_plugin.py)校验。扩充已支持的词条只需换数据。新增语法、字段或改变既有含义要升级格式和读取器。

| 数据表 | 用途 |
|---|---|
| `champions`、`targets` | 英雄别名到中文，以及非英雄对象拼写到 `kind`、`label`，相互重名时拒绝加载 |
| `spells`、`spell_variants` | 英雄到完整技能 ID 和槽位或 `null`，另列允许的技能编号 |
| `attack_forms`、`attack_tails` | 完整攻击词到动作及可选条件，攻击尾部到阶段 |
| `components`、`spell_tails` | 组件的角色、允许阶段、适用英雄和 ID、可选飞弹编号。完整技能尾部可带阵营、条件、维度或阶段编号 |
| `sound_actions`、`sound_tails` | 音效动作整词，以及动作音效的阶段和可选分段 |
| `voices`、`interactions` | 独立语音整词和带对象的互动前缀，分别限定条件或对象类型 |
| `dialogue` | 主体到搭档的映射，以及 `near`、`far` 下允许的动作与译名 |
| `terms` | 构造 `parts` 使用的纯文本短语，枚举键与展示用词分离 |

### 格式 1 兼容示例

这份小包用于验证旧调用。七个顶层字段均为必需。它可以独立复现[第一组例子](#哪些信息可以显示)，不含格式 2 的动作、阶段和对象扩展。

```json
{
  "format": "lol-event-labels/1",
  "locale": "zh_CN",
  "champions": {"Ahri": "阿狸"},
  "spells": {
    "Annie": {"AnnieQ": "Q"},
    "Fizz": {"FizzPiercingStrike": "Q"},
    "Graves": {"GravesMove": "E"},
    "Lulu": {"LuluW": "W"},
    "Naafiri": {"NaafiriR": null, "NaafiriW": null},
    "Olaf": {"OlafRecklessStrike": "E"}
  },
  "attack_tails": {
    "OnCast": {"phase": "attack_cast"},
    "cast3D": {"phase": "attack_cast"},
    "OnHit": {"phase": "hit"},
    "OnMissileLaunch": {"phase": "missile_launch"}
  },
  "spell_tails": {
    "OnCast": {"phase": "cast"},
    "cast3D": {"phase": "cast"},
    "cast3DAlly": {"phase": "cast", "side": "ally"},
    "cast3DEnemy": {"phase": "cast", "side": "enemy"},
    "OnHit": {"phase": "hit"},
    "hit": {"phase": "hit"},
    "OnMissileLaunch": {"phase": "missile_launch"}
  },
  "terms": {
    "basic_attack": "普攻",
    "crit_attack": "暴击",
    "first_encounter": "初遇",
    "attack_cast": "出手",
    "cast": "施放",
    "hit": "命中",
    "missile_launch": "弹道发射",
    "ally": "友方",
    "enemy": "敌方"
  }
}
```

- `champions` 只用于确认初遇的对象和中文名。主体来自已核实的范围并与原名比对，不要求所有新皮肤、新主体都先入表。对象若有同形歧义，不收入此表。
- `spells` 第一层是英雄内部名，第二层是**完整**技能标识。值为单个槽位或 `null`。后者明确禁止推断。缺键也不增强，诊断可区分未知与冲突。当前技能的中文名称由宿主提供。旧别名如 [FizzPiercingStrike](../knowledge/rules/contextual/champions/Fizz.yaml#L53) 在生成时按已确认范围展开成整词。
- `attack_tails` 和 `spell_tails` 将完整尾部映射到阶段和可选条件。`hit` 和 `missile_launch` 可共用，`attack_cast` 只属于攻击，`cast` 只属于技能。只有技能允许 `side`。不存在的组合无解释。
- `terms` 只包含显示短语。攻击首项为动作短语直接拼接可选变体，第二项为阶段。技能首项为槽位，第二项为阶段，存在阵营时第三项为阵营。初遇两项依次是动作、对象名。枚举是程序键，不从中文逆推。
- 格式 1 的四种结构由读取器实现。文件中没有正则、代码或外部引用。新增已知槽位别名、尾部或词条只更新数据。改变语法、引入新角色或修改字段含义须换格式版本并同步读取器。游戏补丁号不参与格式判断。

### 加载、更新与卸载

只用一份本地文件时沿用 `load_optional`。需要核对修订或保留上一版时，用 `load_revision` 加载数据和同名的 `.manifest.json`。程序仍只需 Python 标准库。把读取器放在应用里，更新时只交付数据和清单。

```python
from pathlib import Path
from event_plugin import load_revision

folder = Path("dist/plugin")
active = load_revision(folder / "zh_CN.json", on_error=print)
if active:
    print(active.revision, active.manifest()["format"])

# 宿主先记住可用的修订，再考虑换包。缺文件、清单不符或读取器过旧时保留原实例。
previous = active
active = load_revision(Path("incoming/zh_CN.json"), previous=previous, on_error=print)

# 明确关闭时清掉实例，即使有旧包也不启用。
active = load_revision(None, previous=active)
```

构建器先把完整的两份文件存入 `dist/plugin/revisions/<摘要>/`，再更新 `dist/plugin/` 下的常用路径，最后替换清单。修订为 `sha256:` 加原始 JSON 字节的十六进制摘要，目录名只取摘要部分。数据不变时重建复用同一目录。已存修订损坏时停止构建，保留现场。

| 清单字段 | 核对方法 |
| --- | --- |
| `schema`、`format` | 清单使用 `lol-event-revision/1`。数据格式必须与文件一致，当前读取器接受 `lol-event-labels/1`、`/2`、`/3` |
| `locale`、`scope` | 当前仅支持 `zh_CN` 和 `champion`，仍须由宿主确认常规英雄范围 |
| `bytes`、`revision` | 字节数与实际内容摘要都要相符。只校验文件配对和内容完整性，来源可信性由交付方保证 |

已经取得字节的程序可用 `EventPlugin(data, manifest=manifest_bytes)` 校验。旧包没有清单时，继续使用来自可信渠道的原文件和 `load_optional`，得到的实例也有 `revision` 和 `manifest()`。数据和清单不含执行入口。内核版本、客户端版本和内容修订分别记录，更新解释无需重发内核。

**回退时只选一份完整数据。** 会话内可直接重新选用保留的实例。下次启动时对上次记下的目录调用 `load_revision(folder / "revisions" / digest / "zh_CN.json")`。没有可用修订时显示基础说明，基础也没有结果时显示完整原名。文件不兼容、错误字段或引用缺失会整包失败，只诊断一次。合法包里的禁用 ID、冲突或单条未命中只影响这一行，不能再从另一版填空。

一批查询固定使用同一个实例。切换来源时丢弃过期请求的派生结果，重新使用原始清单。读取器不监视目录，也不另建持久缓存。宿主复用页面或检索缓存时，按读取器实例和来源范围区分，保留同名多条声明。

## 接入 V4

以下是独立插件与 LAU 的适配设想。当前 LAU 尚未接入。新内核和详细增强的分工、三层回退及分发选择见[项目定位](PROJECT_DIRECTION.md)。本文的 `describe` 继续只返回详细说明或空结果。

**本机安装备选方案**为由宿主随程序交付读取器。用户只需把数据放在 V4 当前配置目录下的 `event-labels/zh_CN.json`，重启后生效。目录沿用 `app/paths.py` 的 `config_dir()`，遵守已有 `LAU_CONFIG_DIR` 选择。移走这一份文件再重启即可停用，不变动偏好、媒体库或游戏文件。首次缺文件不创建空目录，不要求单独安装 Python。其他应用自行选择数据位置。

| 入口 | 取什么 | 放什么 | 必须保留 |
|---|---|---|---|
| 游戏目录 | `web/browse.py` 完成关联、合并与 `web/interactions.py` 标注后的事件 | 在响应副本附可选描述 | 原 `name/category/hash`、`tag/detail/subjects`、控制和缺失媒体提示 |
| 工作台 | 独立工作台 `src/find/catalog.ts` 已组装的基础标题、技能名和关联对象 | 增强列表标题，在 `Inspector.tsx` 的原始事件名旁展示解释 | 保留原搜索字段、原名和媒体关系，`GroupHeading.tsx` 仍复制完整原名 |
| 离线媒体库 | `web/library_index.py` 完成命中和首选事件选择后，读取已存范围和名称 | 对当前页调用同一读取器 | 不访问客户端，不修改 SQLite，不在扫描整个索引时翻译 |
| CLI 或其他程序 | 宿主已选择的声明 | 按需读取结构字段或连接 `parts` | 原输出默认保持可用，不能靠翻译决定是否命中或播放 |

**合并原则。** 宿主对分类、技能显示名和已有对象说明有最终决定权。技能槽一致时，可将首项 `W` 换成已有技能名，保留「施放 · 友方」。攻击已有「普攻」时只展示一次「普攻2 · 命中」。初遇已有同一个阿狸时不重复加名字。已有说明更具体、关联对象不一致、有未解释的控制提示或无法保证无损时，直接保留基础标题。不得靠删除中文子串消重。

粗分类有时只来自名字片段。像 `GravesMove`，V4 只有「移动」标签，未据此确认任何槽位。插件可以在显示标题补上完整 ID 证明的「E · 快速拔枪 · 施放」，原分类和筛选集合保持不变。若宿主已经提供相互冲突的具体槽位或来源身份，本条不合并。来自同一段拼写的基础标签不能当作独立证据。

V4 的 `event.targets` 指向媒体位置，插件的 `target` 描述名字中的对象。二者不能相互覆盖。即使名字带 `vo`，实际位置也可能是 SFX 或混合媒体。动作关系和是否可试听只由宿主判定。

以安妮普攻为例，第一次打开的六行都能点开，启用增强后同样的六行按下表区分。标题相似也不合并。

| 原始动作段 | OnCast | OnMissileLaunch | OnHit |
|---|---|---|---|
| AnnieBasicAttack | 普攻 · 出手 | 普攻 · 弹道发射 | 普攻 · 命中 |
| AnnieBasicAttack2 | 普攻2 · 出手 | 普攻2 · 弹道发射 | 普攻2 · 命中 |

## 验证一次更新

构建后，用一份或两份已确认属于常规英雄的 CSV 复查。下面是本机保留的两份输入，在没有归档的环境中可以照常构建、调用和测试插件。

```powershell
uv run --python 3.15 enhancement/scripts/build_event_plugin.py
uv run --project enhancement --locked python -m pytest enhancement/tests/test_event_plugin.py -q
uv run --python 3.15 enhancement/scripts/report_event_plugin.py dist/plugin-reports/16.22.8348910-en_US.csv dist/plugin-reports/16.24.8476386-zh_CN.csv
```

[复核脚本](../enhancement/scripts/report_event_plugin.py)默认读取 `dist/plugin/zh_CN.json`。它按原顺序将同名 CSV 和 `summary.json` 写入 `dist/plugin-reports/current/`，不会改写输入。可用 `--data` 和 `--output-dir` 指定不同的测试包和报告目录。输入文件名须互不相同。复查上一轮输出时，另选输出目录，避免覆盖。

上面两份原归档保存的是格式 1 结果。要复查[格式 3 相对格式 2 的增量](EVENT_PLUGIN_RESULTS.md)，先用保存的格式 2 包和原归档单独生成基准报告，再以该报告的两份 CSV 为输入运行格式 3。两次指定不同的 `--output-dir`，保留两组摘要中的包和输入表校验值。

- 输入为带表头的 UTF-8 CSV。必需列为 `内部名`、`原始分类`、`事件原名`、`事件哈希`、`声明皮肤序号`、`媒体类型`、`基础分类`、`基础说明`、`已有对象`、`关联位置数`。前四列标识声明，最后一列是非负整数。调用方应已排除其他模式，保留同名声明、无媒体行和原有顺序。
- 可附 `插件中文` 及旧结构字段，工具把原中文放进 `基准中文`，比较所有双方都有的字段。无旧翻译时以空结果为基准。`英雄`、`客户端技能名` 和对应的 `客户端技能槽` 可省略。旧表若只有 `技能`，用它标记客户端技能名的所属槽位。
- 看 `变化` 查已有解释有没有消失或改义。看 `区分效果` 对照同组标题。`基础标题` 拼接原有分类、说明和对象。`组合预览` 只在同批同英雄同槽位的客户端名称唯一时加入技能名，未命中或槽位冲突则用基础标题或原名。预览不改变任何归属，也不等于真实界面。计数方法和限制见[两版实测](EVENT_PLUGIN_RESULTS.md)。

### 实际接入时还要验证什么

- **另一款程序**只拿到数据和读取器即可复现上表及反例，不安装解包器或生成环境。拿掉 `AnnieQ`、为同一个 ID 提供冲突证据、交换输入顺序，分别检查未命中、冲突和结果确定性。
- **同一个 V4 请求**对照未安装、有效、损坏、不兼容、关停五种情况。核对事件顺序和重数、哈希、媒体位置、播放候选、勾选、复制、导出结果。禁用及失败时还应保持原始标题。用离线库再做一次，断开客户端。
- **真实交互**分开测首次打开、重复打开和切换皮肤。分别记录列表可操作与增强显示时间、文件大小、加载次数和峰值内存。若为增强引入整库扫描、网络请求或阻塞第一屏，先撤掉这一步。
- **下一轮版本**分别列出同一声明含义变化、规则冲突、可复用的新结构和普通未命中。只多命中已知写法时不改数据。历史累计集合可查回归，不能代替独立版本输入。

已完成的独立读取、真实声明对照与成本测量见[两版实测](EVENT_PLUGIN_RESULTS.md)。V4 未改动，请勿把备选目录当作现有安装入口。请求、界面、离线库和实际播放等验收留待接入阶段。
