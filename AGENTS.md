# AGENTS.md

本仓维护《英雄联盟》音频事件的[基础语义内核与长期语义增强](docs/PROJECT_DIRECTION.md)。内核独立发版，Python 与 Web/WASM 共用。现有[独立插件](docs/EVENT_PLUGIN.md)只提供可选增强。V1 工程从未发包，已从当前源码移除。按[固定快照](docs/V1_INVENTORY.md)追溯旧工具与审核决定。当前验收用真实事件核对已发布内核的分类。发包以注册表回读与试装为准，LAU 切换和 Cloudflare 分发需分别核验。

## 适用范围

- 按任务查 [PRODUCT.md](PRODUCT.md)、[项目约束](PROJECT_CONSTRAINTS.md)、[设计](PROJECT_DESIGN.md)和[开发说明](PROJECT_STANDARD.md)。交接记录在解析出的资料根 `agent-context/00_CURRENT.md`。

## 文档改动与优化

- 任务内可纠正事实和用法。改变协作权限、产品边界、用户数据处理、公开契约或强制验收条件及例外，须有维护者明确决定。已确认的直接落实，不能用示例、测试或旧记录另立要求。
- 从实际输入、调用方、已交付版本与存量数据判断兼容范围。仅供内部迭代且已被取代的分支在授权内连同误导性说明一起清理。必要过渡写明保护对象和退出条件。
- 优化先查哪些工作可以省掉，核对重复处理、过期限制和失败保护。用同一真实输入及独立预期检查功能、异常和成本。区分分类修正与等价迁移。只核对改动涉及的内核、绑定或增强。

## 不可越过的边界

- Python 用 `uv`，Rust 用 core/Cargo.lock，Web 开发和打包用 Aube 2.13.0 与 core/web/aube-lock.yaml。npm 用于独立安装复核及正式发布。通用判断只在 core/src 实现，绑定只做参数转换、错误处理和加载。
- 已发布内核负责按事件分类。长期增强独立修订。V1 留存资料中已核实的语义信息可逐步补入内核。
- `raw_event_name` 是不可变源数据。详细语义未命中时显示基础语义，仍未命中时显示完整原名。任何解释都不替换原名或源身份。保留原名查看、复制和检索。基础分类不得依赖增强包、联网或全量词典。
- 用真实声明验证分类、未命中和排除项。迁移时参考[历史样本](docs/LAU_BASELINE.md)。宿主检索与播放按实际接入另验。
- 增强层只补充名称解释。按完整结构和调用方提供的范围判定，保留可能重叠的组合词。未知或冲突时不增强，不改变宿主分类、事件归属、媒体关系和交付。
- 插件读取器须能脱离仓库、游戏和第三方库工作。插件独有的选词范围维护在 `enhancement/data/event-plugin.yaml`。不从未批准的 V1 候选生成正式数据，不为新流程改写 V1 审核决定。
- `knowledge/` 内的 raw、rules、overrides 和累计 reference 是长期源输入；同一变化能在源输入表达时，不手改生成文件。
- 面向下游的稳定输出应生成到 `dist/`，不把大型临时数据、缓存、游戏资产或一次性导出提交进仓库。
- 增强和来源工具各自的 scripts 只保留薄入口，共享逻辑放各自的 src。[来源维护](knowledge/README.md)从仓库根运行。历史 V1 只在固定快照中复核。整目录替换必须使用 knowledge 下的真实路径。

## 构建与验证

- 内核开发按[独立构建与双端复核](core/README.md#独立构建)执行。获准发版后，按目标包推送新标签，[Web](.github/workflows/core-release.yml) 用 `web-vX.Y.Z`，[Python](.github/workflows/python-release.yml) 用 `python-vX.Y.Z`。各自发布、回读和试装，无需提前手动演练。共享内核变更仍须对照两端。迁移顺序见[迁移清单](docs/MIGRATION.md)。
- 独立插件构建：`uv run --python 3.15 enhancement/scripts/build_event_plugin.py`
- 插件复核按[独立调用与归档对照](docs/EVENT_PLUGIN.md#验证一次更新)执行，保留基准 CSV 和同名多条声明。
- 以下 Python 检查按改动在 enhancement 或 knowledge 工程中运行。来源工具的在线依赖和复核见 [knowledge](knowledge/README.md)。V1 历史复核不阻塞内核与增强。
- 开发环境安装：`uv sync --dev --locked`
- Lint：`uv run ruff check src scripts tests`
- 类型检查：`uv run mypy`
- 测试：`uv run python -m pytest tests/ -q`

按涉及的工程和功能选用上述检查。
