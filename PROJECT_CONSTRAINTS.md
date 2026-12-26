# lol-event-semantics 项目约束

## 内核与增强的边界

- [基础内核](docs/PROJECT_DIRECTION.md)独立发版。没有增强数据、历史语料、游戏安装或网络时，仍可按调用方提供的完整事件名与可信范围解析通用结构。绑定共用同一套判定，不在工作台重写业务分类。
- 详细语义、基础语义、原名是逐条展示的优先顺序。原名始终保留。增强缺失、损坏、未命中或有冲突时只撤去不可用的说明，保留已有可靠信息。不能据解释改写身份、关联媒体、历史记录或交付目标。

- 共享 Rust 内核、Python 包与 Web 包分别维护版本。绑定只负责类型、传输、错误处理和版本信息。相同内核版本的两端共用协议和解析规则。协议号与增强包格式、游戏版本分别记录。内核构建和运行均不依赖增强、共享语料或旧工程。
- 按原声明顺序返回结果。分类槽位、检索标记、候选对象与最终关联分别处理。无可靠范围用 unknown。TFT/TFTM 以 excluded 标识，宿主保留原分类与分组。独立查询的技能证据必须逐行等于 marker。对象解析只用传入名单与完整标记，宿主按当前资料核实主款、校正对象与分组，保留容器类型、语言、命名和历史重试逻辑。

## 可选翻译插件的边界

下列边界适用于[独立插件](docs/EVENT_PLUGIN.md)。现有工具的版本、累计输入、审核与发布契约仍按下文执行。

- 宿主掌握当前版本声明、事件哈希、媒体类型、实际关联、播放动作和用户选择。插件只读完整原名和明确的范围。不得修改事件、合并同名记录、推断播放关系，或将解释写入原始清单和文件身份。
- 未配置、无效、不兼容、无匹配和冲突都不能阻断宿主。无可靠解释时不增强，保留宿主已有信息。离线媒体库不得为了翻译访问游戏目录或网络。
- 最终判定须覆盖整名，保留组合词与所有必要差异。只出现英雄名、技能字母、数字或已推测的分类都不足以证明完整含义。证据互斥时不按来源顺序、样本频率或首个命中消歧。
- 数据包只含已约定字段与纯文本。不得执行包内代码、加载外部资源或采用来源不明的翻译。原名及 TFT/TFTM 排除边界与 V1 一致。
- 插件运行时不得依赖 V1 的本地批准指针、整个参考库、版本采集或刷新过程。V1 的已批准数据、历史源、消费者协议和审核决定不随插件变化而改变。
- 读取器只依赖 Python 标准库。逐行接口保持输入顺序、重数和空结果，坏行单独占位。独立构建脚本声明自身需要的 YAML 解析依赖，可单独选择解释器，不能要求消费者安装仓库或解包工具。

## 技术栈与版本边界

- 核心发行包为 `lol-audio-event-semantics` 和 `lol-audio-event-semantics-web`。Python 包支持标准 CPython 3.10+，预编译目标为 Windows x64、Linux manylinux2014 x86_64 和 aarch64、macOS Apple Silicon。另保留源码包供本地构建。构建平台和试装版本见[工作流矩阵](.github/workflows/python-release.yml)与 [macOS ARM64 工作流](.github/workflows/macos-arm.yml)。Web 依赖和打包使用 Aube 2.13.0。
- 基础大类可随研究扩充。分类变动须能说明旧结果、依据和兼容影响。两端共同约束体积与性能，保留同一批次、同等字段的耗时及传输大小对照。增强逻辑、累计语料和外部查询不进热路径。
- V1 只供历史追溯。旧工程能否运行不影响内核、增强和来源工具交付。
- 增强和来源工具支持 Python 3.12 及以上。全新采集环境按 `knowledge/.python-version` 使用 3.13，避免下载依赖在 3.14 下的构建问题。
- Python 依赖、虚拟环境和命令统一使用 uv。`enhancement/` 和 `knowledge/` 分别维护 `pyproject.toml` 和 `uv.lock`，提交依赖变更时同步提交两份文件。
- 来源工具的实现位于 `knowledge/src/lol_event_sources/`。在线采集用 `download` 可选组安装 league-tools 和 riotmanifest。离线核对与插件构建无需该组。
- `zstd` 是 league-tools/riotmanifest 的传递依赖，固定为 `1.5.7.2`，避免解析到已被上游撤回的 `1.5.7.3`；league-tools 的最低版本相应为兼容该约束的 `1.2.0`。
- 默认测试必须可在 Ubuntu 与维护者本地环境离线运行，不以启用 GitHub Actions 为前提。

## V1 数据与兼容约束

本节记录[固定快照](docs/V1_INVENTORY.md#取回旧工程)中 `v1/` 的历史合同，含冻结版本、旧目录来源和批准流程。当前[原名采集](docs/COLLECTION.md)与[参考更新](docs/REFERENCE.md)使用独立的来源证据，候选写入 `dist/`，不覆盖 [knowledge](knowledge/README.md) 的累计资料。

- `raw_event_name` 是不可变源数据；新版本只增量合并，不因当前版本缺失而删除历史事件。
- 每轮采集只读取当时的 live 最新版本；项目不提供指定历史版本的下载、重建或回放。累计语料保存已纳入事件名，但不构成历史版本快照服务。
- `16.16` 是本轮 frozen acceptance profile，仅用于当前验收基线；不得把它编码为长期“最新版本”默认值。
- GAME 与 LCU 来源必须在同轮内进行主版本一致性校验；不能把不同版本的来源静默混合为同一结果。
- live 采集目录必须来自固定快照提交，逐文件核验长度和摘要，并与当轮 LCU manifest ID 精确匹配。自动范围是目录声明的皮肤/炫彩及当前地图根 BIN，不能宣称对任意 WAD 的 BIN 穷举。采集只输出独立 raw round；失败不将来源标记为完成，也不推进成功指针。
- 远端 raw artifact 必须和可移植来源清单绑定同一 workflow run；manifest 采集必须生成本轮来源清单并提供非空 LCU version，不能借用本地冻结源的 null 例外。online 更新入口在任何网络准备前必须验证该清单、frozen profile 及 GAME/Data Dragon 请求版本属于同一系列；更新器在替换累计 raw/reference/state/report 前还要对 staging 输入做 fail-closed 预检。
- 当前 16.16 冻结源未暴露 `lcu_version`，只允许版本化 frozen profile 中记录的显式例外：
  `lobby_snapshot.game_version=16.16` 且 `lcu_manifest_id` 非空；该例外不得扩展到未来 live 采集。
- `rules/`、`overrides/` 和累计 `reference/` 是解释层的权威输入。生成文件不得反向成为人工维护源。
- `dist/runs/approved-local.json` 原子指向的 completed `normalized/` 是唯一默认消费源；
  `.staging`、`failed`、未批准 `completed` 与旧 `dist/normalized/` 都只能显式用于维护诊断。
  translation schema、frame type、字段和路径变化属于消费者 contract 变更。
- `raw_event_name` 必须保留原值但不是公开唯一键；`record_id` 由版本化 canonical tuple 确定，至少包含 raw、来源域/资产和最终 owner，不得包含本机绝对路径、输入顺序、随机数或生成时间。真实 identity 冲突必须 fail-closed 或用可解释来源身份消歧。
- `event_id` 是 additive 连续身份，由 raw 和逻辑 owner 生成；补充来源不改变它，实体纠正仍须显式迁移。同名多 owner 不合并，歧义不能绕过稳定支持降级门禁。
- `entity.attribution` 区分来源容器、精确 reference、装备数字 ID、显式地图、公共系统及未确认依据；cue 或动作 token 不能独立证明实体。模式实体与基础英雄的关联必须显式保留。
- web/software/lookup 是从审计 normalized 派生的独立消费包，manifest 必须绑定源身份、范围和逐文件摘要。网页可省略已有主体上下文显示名称，但不得删除触发条件、原名、支持状态或审计定位；不能把已生成文案或预览文案冒充稳定支持。
- `zh_CN` 是正式渲染 locale；其他 locale、回退与来源信息必须以结构化 translation 数据表达，不得以兼容 `display` 预览替代正式渲染 contract。
- VO 是优先支持对象；SFX 必须保留并按稳定支持、试验支持、暂不支持表达支持状态，不能因未稳定而静默丢弃。
- Pattern Catalog 只能从 semantic frame 派生，不能以 `BaseName,Label` 等字符串对作为主模型。只有同时命中已审 selector、精确 canonical pattern ID 且通过稳定支持绝对门禁的记录可标记稳定支持；任何新 ID 默认回到试验支持／待审阅。稳定支持质量门禁不读取趋势 baseline，并独立冻结已批准 decision、pattern ID 集合与记录总数，不能靠协调缩减 policy/corpus 洗绿。任何 support level 新增、移除、晋级或降级都必须进入结构化 diff；稳定支持降级额外阻断自动门禁。已接受样本集与最终 approved-local promotion 仍分别受精确断言和人工审阅约束。
- YAML/JSON/JSONL 等文本资产必须保持可审阅、确定性和 UTF-8 编码。
- normalized 内容身份不得包含时间、耗时、绝对路径、输入遍历顺序或随机值；dirty 工作树可生成
  本地候选，但不得进入已批准或已发布状态。
- completed run 不得原地覆盖或修改；promotion 必须校验 payload/report 摘要、clean generator、
  正式门禁 attestation；等待人工审核的候选还必须验证与 dataset/content digest 绑定的最终批准决定，
  并在锁内用 expected previous digest 做 CAS 后原子替换小型 pointer。源审阅决定与已接受样本集
  必须作为同一事务更新，任一拒绝、修改要求、stale target 或写入失败都不得留下部分状态。

## 安全与隐私

- 仓库不需要用户身份、支付信息或其他个人数据，不得新增此类收集。
- 不提交访问令牌、Cookie、私有下载 URL、`.env`、本地游戏安装绝对路径或网络响应中的敏感查询参数。
- 下载和导入代码必须校验版本、状态、长度、格式或 schema，不能把成功退出码等同于目标文件已正确生成。
- 外部文本、YAML、JSON、manifest 和文件路径视为不可信输入；不拼接执行 shell，不让来源路径逃逸指定输出根。
- 不提交或重新分发受版权保护的大体积游戏资产；只保留项目需要的原始事件名与精简参考。

## 运行与部署环境

- 现有脚本、CLI、离线数据流水线和独立插件无需常驻应用服务或数据库。保留只读静态 Demo 的部署方式。未来可单独评估通过 Cloudflare 分发经核实的静态增强包。解析在本机或浏览器完成，静态分发不需要上传事件名、用户路径或游戏文件。
- V1 的 GitHub Actions 保持停用。旧更新与 Demo 部署模板保存在[历史快照](docs/V1_INVENTORY.md#取回旧工程)中。当前采集、参考更新和验证直接运行本地或云电脑 CLI。本地完整流程验证通过且正式发布后，才另行决定是否恢复 Actions，不得自动启用模板。提交或交付门禁仍须在本地执行。
- 历史累计更新入口与模板只接受 frozen V1 16.16，扩展旧流程须先增加版本化 profile 和来源合同。保留 `candidate-dataset` 与 `failed-run-diagnostics` 分离、同轮来源与 Review 证据的边界，不得把候选自动视为已批准或远端稳定发布。`dist/` 不入 Git。
- 真实 GAME manifest/CDN、本地游戏安装和在线数据源属于可选集成环境，不得成为默认离线测试前提。

## 禁止事项

- 不手工编辑由脚本管理的 normalized、报告或中间产物来掩盖源规则问题。
- 不把共享逻辑复制到多个 `scripts/` 入口。
- 不在未核验官方来源时新增中文展示词。
- 不把 Pattern Catalog 报告、候选或单次采集结果发布为远端稳定产物；远端发布属于后续阶段。
- 不用全仓库机械格式化、目录重排或抽象层清理夹带功能变更。
- 不把临时缓存、一次性实验、完整外部数据快照或本地 review 输出提交到仓库。

## 项目级例外

累计 `raw/`、`reference/`、`rules/` 和 `overrides/` 是项目知识资产，允许以文本形式入库；这不构成提交完整游戏数据或任意生成缓存的许可。Windows PowerShell 是主要维护命令示例环境，但共享模块和保留的 Actions 模板不应依赖 Windows 专属路径语义。
