# lol-event-semantics 项目开发规范

## 1. 适用范围与权威来源

本规范适用于仓库根目录及全部项目代码、脚本、测试、规则、参考数据和文档。每轮项目变更必须先读取 `AGENTS.md` 与本文件；局部目录存在更具体规则时，局部规则优先。

规则优先级依次为：用户当前明确要求、适用的 `AGENTS.md`、本规范及其路由的产品/约束/设计文件、仓库中的真实代码与可执行命令。`PRODUCT.md` 定义产品目标，`PROJECT_CONSTRAINTS.md` 定义硬边界，`PROJECT_DESIGN.md` 定义当前模块与数据流。README、`REPOSITORY.md`、`CONTRIBUTING.md` 和各目录 README 负责面向使用者或维护者的操作说明，必须与真实布局保持一致。

[项目定位](docs/PROJECT_DIRECTION.md)规定内核独立发版、增强数据独立修订。[模块迁移](docs/MIGRATION.md)后按受影响的工程执行门禁。内核和独立插件各自交付。[现场采集](docs/COLLECTION.md)与[参考更新](docs/REFERENCE.md)使用独立来源工具。旧模板、完整刷新、历史审核与消费包命令只指[固定快照](docs/V1_INVENTORY.md#取回旧工程)中的 V1，历史复核不影响当前交付。

## 2. 技术栈与真实命令

### Core

从 `core/` 运行 `cargo fmt --all --check`、`cargo clippy --workspace --all-targets --locked -- -D warnings`、`cargo test --workspace --locked`。单独核对 Rust 规则只需 `cargo test --locked`。修改协议、规则或绑定时按[独立构建与安装后复核](core/README.md#独立构建)核对 wheel 和 npm 包。Python 绑定与核验工具在 core 目录运行 `uvx ruff@0.17.8 check --select E9,F63,F7,F82 python/src tests`、`uvx ruff@0.17.8 format --check python/src tests` 与 `uvx --python 3.13 mypy@2.3.0 --strict --python-version 3.10 python/src/lol_audio_event_semantics`。

Python 交付使用 PyO3、maturin 和 cp310-abi3。Web 通过 Aube 2.13.0 锁定依赖、构建与打包。WASM 单独运行 `cargo clippy -p lol-event-core-web --target wasm32-unknown-unknown --profile web --locked -- -D warnings`。在根目录运行 `actionlint .github/workflows/core-release.yml .github/workflows/python-release.yml` 检查工作流。

发版前核对目标包号、注册表、可信发布绑定和已进入 `main` 的提交。获准后只推送目标包的新标签。手动运行仅构建和验证。两端各自通过 OIDC 上传本次运行试装过的归档。

| 发行物 | 包号来源 | 标签 | 工作流与环境 |
| --- | --- | --- | --- |
| npm | `core/web/package.json` | `web-vX.Y.Z` | [core-release.yml](.github/workflows/core-release.yml) · `npm` |
| PyPI | `core/python/Cargo.toml` | `python-vX.Y.Z` | [python-release.yml](.github/workflows/python-release.yml) · `pypi` |

核对目标发布作业、公开版本和归档。Web 检查 `latest`、来源证明与 tgz，Python 检查矩阵中每个目标的 wheel 和源码包。逐个比对公开下载与工作流归档，再从对应注册表[独立试装](core/README.md#安装后复核)。重试前先回读注册表，避免重复上传。

规则和绑定变化须保持两端高吞吐与小体积。在同一份真实声明上检查 Python 与 Web 单条、批量耗时和 WASM、JS 实际传输字节。报告明确样本、版本、压缩算法、波动和取舍。扩展大类时将共享语料中的跨版本证据、反例和旧标签对照放在维护侧，保留独立分类能力。

协议样例固定在 core/tests/fixtures。迁移结果要对照最新 LAU，保留完整原名、重数、独立标记及空值。分别核对主动排除和普通未命中、候选和宿主确认结果。轻量检索逐条对照完整 marker。各包号分别与安装元数据一致。共享内核版本取自 `core/Cargo.toml`，Rust 包号变动时同步 `core/Cargo.lock`。联合对照要求两端使用同一内核版本和协议号。旧入口切换另按[基线](docs/LAU_BASELINE.md)验收。修改 Rust 和 TypeScript 后同步核对两端公开类型及[接入文档](core/README.md)。双包遵循 AGPL-3.0-only。根目录 LICENSE、NOTICE 变更时同步 core/python 和 core/web 下的副本。安装复核比对许可元数据、正文及 Python 第三方声明。

### Python 维护工程

- 增强和来源工具使用 Python 3.12 及以上，各有独立的 uv 工程和锁文件。来源工具默认用 3.13。下载 GAME 和 LCU 时启用 `download` 可选组。
- `enhancement/scripts/build_event_plugin.py` 可用 Python 3.15 单独运行，只声明 YAML 依赖。独立读取器只用标准库。
- 两个工程都采用 `src/` 布局。Hatchling 供 uv 安装来源工具，维护工具本身无需交付 wheel 或 sdist。
- 开发工具：pytest、Ruff、mypy。

可执行命令：

```powershell
# 独立生成插件
uv run --python 3.15 enhancement/scripts/build_event_plugin.py

# 本机有已核实的常规英雄归档时，对照一份或两份 CSV
uv run --python 3.15 enhancement/scripts/report_event_plugin.py dist/plugin-reports/16.22.8348910-en_US.csv dist/plugin-reports/16.24.8476386-zh_CN.csv

# 独立增强工程
Push-Location enhancement
uv sync --dev --locked
uv run ruff check src scripts tests
uv run mypy
uv run python -m pytest tests/ -q
Pop-Location

# 独立来源工具。采集和参考更新的命令见 knowledge/README.md
Push-Location knowledge
uv sync --dev --locked
uv run ruff check src scripts tests
uv run mypy
uv run python -m pytest tests/ -q
Pop-Location
```

`ruff format` 必须在命令尾传入本次修改的 Python 文件路径；未经单独授权，不运行无路径的全仓库格式化。提交或交付前在本地执行锁定依赖同步、Ruff、mypy 和 pytest。旧采集和部署模板只保存在[历史快照](docs/V1_INVENTORY.md#取回旧工程)的 `v1/.github/` 中。历史完整刷新会写入快照下的 `dist/`，只在复核旧规则、参考数据、normalized contract 或发布产物时运行。

## 3. 代码组织

- `core/src` 为唯一通用分类实现。core/python 和 core/web 共享它，接口只接收原始声明和可信范围，不依赖其余模块。
- `enhancement/` 的 src/lol_event_enhancement 提供插件构建、读取与复核。scripts 保留薄入口，data 存选词。
- `knowledge/` 管理 raw、rules、overrides、reference 实体目录。保持内部路径和来源证据。

- `knowledge/src/lol_event_sources/` 负责采集、增量复核、参考导入和游戏内查词。`knowledge/scripts/` 提供命令行入口。整目录替换必须使用真实路径。
- `dist/` 存放安装包、插件修订、各轮候选、来源证据和报告。累计源不随构建更新。

维护脚本调用各自的 `src/` 模块，共享模块不得反向导入脚本。只有稳定能力已由多个相关模块组成、需要公开边界或依赖隔离时才建立子模块目录，不为单个小文件或形式化分层创建目录。

历史 normalized 的审计、派生消费包与验证命令见 [V1 消费合同](CONSUMPTION.md)。复核时保留完整原名、多个候选、状态与来源证据。

## 4. 命名与文档

- Python 标识符遵循 PEP 8：模块、函数与变量使用 `snake_case`，类使用 `CapWords`，常量使用 `UPPER_CASE`。
- 保留项目既有领域词：raw、reference、decomposition、normalized、frame、locale、WAD、RST；对外字段名和已发布 contract 不因纯风格偏好改名。
- 新增或修改的函数必须有以中文为主的 Google-style docstring，并符合 PEP 257 的结构；短小函数可以只有一句摘要，有参数、返回值、异常或重要副作用时写相应章节。
- 注释解释不可从代码直接看出的意图、不变量、来源优先级、兼容约束或 workaround；不逐行复述实现、不记录修改过程、不保留失效注释。
- `raw_event_name`、translation schema 字段和 normalized 路径属于消费者可见契约，命名变化必须先明确兼容方案并同步文档与测试。
- 面向使用者的状态标签和日常说明使用 `docs/TERMINOLOGY.md` 中的中文术语；支持级别、中文生成、模式审阅和整个数据集批准分别表达。程序枚举、事件原名与审计标识保持兼容，不直接作为界面状态标签。

## 5. 错误与日志

- 共享模块内对无效调用参数使用 `TypeError`，对内容、状态或外部数据不满足约束使用 `ValueError`；文件和网络边界保留可识别的原始异常链，不用空捕获掩盖失败。
- CLI 成功返回 0；可预期失败返回非 0，并输出包含失败步骤或可执行修复方向的短消息。历史 V1 的 `run_full_refresh.py` 遇到阻断步骤失败必须短路，质量棘轮只有在显式允许时才可降级为告警。
- 机器可读问题写入 JSON/JSONL 报告或稳定字段；终端消息服务人工定位，不把整段堆栈、内部对象或下载内容当作对外 contract。
- 报告和日志不得记录凭证、令牌、私有 URL 查询参数、用户本地游戏绝对路径或大体积响应体。关联一次刷新使用运行目录和报告清单中的稳定 run 信息，不另造隐式全局状态。

## 6. 变更门禁

修改过程中实时纠正本轮新增或直接涉及的命名、模块路径、脚本/共享逻辑边界和失效文档。除纯文档变化外，至少执行 Ruff、mypy 和受影响测试；依赖或环境配置变化时验证锁文件同步与实际安装；仅维护 V1 生成链时按历史要求追加完整刷新与代表事件人工抽查。现有脚本和独立插件不要求构建 wheel/sdist。内核绑定按对应发行产物验证安装、独立调用和跨端结果。最终交付必须报告已运行命令、未运行门禁、遗留风险和工作树状态。

### 测试策略

插件变更运行 `uv run --project enhancement --locked python -m pytest enhancement/tests/test_event_plugin.py -q`、完整构建和[独立调用](docs/EVENT_PLUGIN.md#调用一次)。涉及语义时按[真实输入与降级场景](docs/EVENT_PLUGIN.md#验证一次更新)复核。分别检查整词与字母冲突、条件缺失、编号所指、同名多来源、旧结果变化和失去区分的记录。位置数为零的声明保留在明细，基础标题重复不计新增区分。保留未翻译项属于正常结果。仅命中数量增长不能证明含义正确，也不因累计总量变化重新审核所有规则。旧工程独有的规则与产物可按历史流程复核，不因共享语料或增强变化要求恢复 V1。

[来源工具测试](knowledge/tests/)覆盖目录发现、原名保留、异常恢复与参考导入。涉及在线适配器时另做真实来源验收，记录 GAME、LCU 或参考版本与结果。离线测试不能证明未知版本兼容。[现场采集](docs/COLLECTION.md)只生成原名轮次和来源证据，复核与合并候选单独执行。

### V1 历史验收参考

以下表格和路径仅指[固定快照](docs/V1_INVENTORY.md#取回旧工程)中的 `v1/`。测试优先防止三类高成本回归：原始事件名或来源数据被错误改写，语义拆解/翻译 contract 漂移，以及多文件更新或生成流程产生部分成功状态。

| 风险或稳定契约 | 可观察行为 | 验证方式与层级 | 环境或依赖 | 位置 | 执行时机 |
| --- | --- | --- | --- | --- | --- |
| 规则、词典和拆解逻辑回归 | 相同输入得到稳定 semantic slots、frame roles 与 provenance | 确定性行为测试 | 仓库内小型规则与 fixture | `tests/test_decomposition_*.py`、`tests/test_normalized_translation_*.py` | 修改解析、规则或渲染时 |
| raw/reference 更新破坏累计数据或留下半成品 | 旧事件保留，差集正确，失败时原文件与游标不被部分替换 | 临时目录文件系统集成测试 | 本地文件系统与 mocked 下载边界 | `tests/test_raw_update.py`、`tests/test_update_pipeline.py`、`tests/test_source_sync.py` | 修改更新链时 |
| normalized 消费者 contract 漂移 | manifest、summary、JSONL、translation schema 与 renderer 一致 | contract/行为测试与生成后 validator | 仓库 reference、规则及生成目录 | `tests/test_normalized_*.py`、`scripts/validate_normalized_outputs.py` | 修改输出模型、schema 或发布数据时 |
| 完整流水线顺序、短路、隔离 run 或 promotion 失效 | 步骤顺序正确，失败固化且旧 pointer 不变，completed/pointer 身份可复核 | 编排与文件系统状态机测试；发布前完整刷新 | pytest 注入 runner；Windows/Linux 临时目录；完整刷新使用仓库数据 | `tests/test_run_full_refresh.py`、`tests/test_dataset_runs.py`、`scripts/run_full_refresh.py` | 修改编排/promotion 时；发布前 |
| 外部 CDN、manifest 或第三方数据语义变化 | 真实响应仍满足版本、长度、格式和来源约束 | 默认测试 mock 边界；必要时定向在线验收 | 网络、第三方服务或本地游戏安装 | 对应 source 测试与下载脚本 | 适配器修改时；发布前按需 |

明确 Bug、解析规则、状态转换和输出 contract 优先先写失败测试。第三方接口探索或未知游戏数据先记录可复现输入与验收场景，边界稳定后再固化自动化测试。纯文案、注释、格式、私有重命名和不改变语义的文件移动不新增源码字面量测试，使用目标 diff、静态检查和已有回归证明。

人工验收覆盖自动化无法真实证明的本地游戏安装路径、真实 GAME/LCU manifest 与 CDN 可用性、生成 review site 的视觉和交互、以及中文文案是否符合游戏内语境。默认测试不得依赖在线服务或大型游戏资产。

命令分层：

- 定向检查：受影响测试文件，加上 Ruff 与当前 mypy 门禁。
- 默认交付门禁：`uv run ruff check src scripts tests`、`uv run mypy`、`uv run python -m pytest tests/ -q`。
- 发布数据门禁：默认交付门禁、`uv run python scripts/run_full_refresh.py`、代表事件查询与必要的人工审阅。

历史快照的 mypy 只覆盖当时已完整注解的稳定模块，复查时使用该版本的类型检查和测试范围。

## 7. 项目例外

- 项目采用累计 raw/reference 与大量文本规则作为长期知识资产；它们虽然是数据文件，但不是可随时再下载替代的构建缓存。`dist/`、`.temp/` 和大型游戏资产才是禁止提交的生成/临时内容。
- `enhancement/` 和 `knowledge/` 的代码与 mypy 以 Python 3.12 语法和类型能力作为最低边界。
- 由于仓库已有大规模未统一格式化的历史代码，初始化阶段只要求修改过的 Python 文件使用 Ruff formatter，不做全仓库机械重排。复审条件是独立格式化任务获得授权且能保持行为测试全绿。
- 两个维护工程均在 `src/` 上运行 strict 模式的 mypy。
