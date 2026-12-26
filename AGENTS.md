# AGENTS.md

本仓维护《英雄联盟》音频事件的[基础语义内核与长期语义增强](docs/PROJECT_DIRECTION.md)。内核独立发版，Python 与 Web/WASM 共用。现有[独立插件](docs/EVENT_PLUGIN.md)只提供可选增强。V1 工程已移除，按[固定快照](docs/V1_INVENTORY.md)追溯旧工具与审核决定。本地包可用于联调。发包以注册表回读与试装为准，LAU 切换和 Cloudflare 分发需分别核验。

## 适用范围

- 本文件适用于仓库根目录及全部子目录；更深层的局部 `AGENTS.md` 可增加更具体的约束。
- 每轮代码、配置、测试或数据规则变更前必须读取 `PROJECT_STANDARD.md`。
- 产品边界、技术约束和模块设计分别以 `PRODUCT.md`、`PROJECT_CONSTRAINTS.md`、`PROJECT_DESIGN.md` 为准。
- 在项目文档解析器返回的 `document_root` 下先读 `agent-context/00_CURRENT.md`。内核与增强的接入顺序见 `plans/event-core/implementation.md`。独立插件的既有设计与验证见 `specs/event-translation-plugin.md` 和 `plans/event-translation-plugin/implementation.md`。实际接口与命令以本仓库为准。

## 不可越过的边界

- Python 用 `uv`，Rust 用 core/Cargo.lock，Web 开发和打包用 Aube 2.13.0 与 core/web/aube-lock.yaml。npm 用于独立安装复核及正式发布。通用判断只在 core/src 实现，绑定只做参数转换、错误处理和加载。
- 经共享语料和长期增强验证的通用结构可以反哺内核，增加分类时明确旧结果和兼容影响。保持两端高性能和小体积，复核同批输入下的耗时与 Web 资源字节。首版只交付一个 Python 包、一个 Web 包。下游接入单独安排。
- `raw_event_name` 是不可变源数据。详细语义未命中时显示基础语义，仍未命中时显示完整原名。任何解释都不替换原名或源身份。保留原名查看、复制和检索。基础分类不得依赖增强包、联网或全量词典。
- 迁移分类逻辑前先读[LAU 规则与切换条件](docs/LAU_BASELINE.md)，核对当时主仓。关掉增强包逐项对照原有分类、检索、关联对象、命名和交付。已有正确结果丢失或有未解释的差异时保留原路径，不能用新增命中抵消退化。
- 增强层只补充名称解释。按完整结构和调用方提供的范围判定，保留可能重叠的组合词。未知或冲突时不增强，不改变宿主分类、事件归属、媒体关系和交付。
- 插件读取器须能脱离仓库、游戏和第三方库工作。插件独有的选词范围维护在 `enhancement/data/event-plugin.yaml`。不从未批准的 V1 候选生成正式数据，不为新流程改写 V1 审核决定。
- `knowledge/` 内的 raw、rules、overrides 和累计 reference 是长期源输入；同一变化能在源输入表达时，不手改生成文件。
- 面向下游的稳定输出应生成到 `dist/`，不把大型临时数据、缓存、游戏资产或一次性导出提交进仓库。
- 增强和来源工具各自的 scripts 只保留薄入口，共享逻辑放各自的 src。[来源维护](knowledge/README.md)从仓库根运行。历史 V1 只在固定快照中复核。整目录替换必须使用 knowledge 下的真实路径。
- 目录、命令或公开数据契约变化时，同步更新 README、目录说明与项目规范。

## 常用门禁

- 内核开发按[独立构建与双端复核](core/README.md#独立构建)执行。获准发版后，按目标包推送新标签，[Web](.github/workflows/core-release.yml) 用 `web-vX.Y.Z`，[Python](.github/workflows/python-release.yml) 用 `python-vX.Y.Z`。各自发布、回读和试装，无需提前手动演练。共享内核变更仍须对照两端。迁移顺序见[迁移清单](docs/MIGRATION.md)。
- 独立插件构建：`uv run --python 3.15 enhancement/scripts/build_event_plugin.py`
- 插件复核按[独立调用与归档对照](docs/EVENT_PLUGIN.md#验证一次更新)执行，保留基准 CSV 和同名多条声明。
- 以下 Python 检查按改动在 enhancement 或 knowledge 工程中运行。来源工具的在线依赖和复核见 [knowledge](knowledge/README.md)。V1 历史复核不阻塞内核与增强。
- 开发环境安装：`uv sync --dev --locked`
- Lint：`uv run ruff check src scripts tests`
- 类型检查：`uv run mypy`
- 测试：`uv run python -m pytest tests/ -q`

完整测试策略、格式化边界和发布前数据刷新门禁见 `PROJECT_STANDARD.md`。
