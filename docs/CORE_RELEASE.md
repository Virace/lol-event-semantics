# 内核首版与后续发布

[本地构建与调用](../core/README.md) · [工作流](../.github/workflows/core-release.yml) · [原始声明对照](LAU_BASELINE.md)

首版为 **0.1.0 / 协议 1**。核对 [GitHub Actions](https://github.com/Virace/lol-event-semantics/actions/workflows/core-release.yml) 的标签构建以及 [PyPI](https://pypi.org/project/lol-audio-event-semantics/) 和 [npm](https://www.npmjs.com/package/lol-audio-event-semantics-web) 的实际版本。手动演练只生成归档。

## 两个包

| 渠道 | 包名 | 交付内容 |
| --- | --- | --- |
| PyPI | `lol-audio-event-semantics`，导入 `lol_audio_event_semantics` | PyO3 原生扩展、类型声明、五个平台的 wheel 及一份源代码包 |
| npm | `lol-audio-event-semantics-web` | 一个 tgz，含清单、README、LICENSE、NOTICE、ES 模块、TypeScript 声明和独立的 `core.wasm` |

发布前核对包名归属和版本，已公开的版本不可重发。Rust crate 名只用于仓库内部。软件版本取自 `core/Cargo.toml` 的 workspace，`core/web/package.json` 同步更新，Cargo.lock 随版本更新。改变字段含义或破坏兼容时另升协议号。新增分类须列出原标签、受影响声明和下游筛选变化。

本仓和两包采用 [AGPL-3.0-only](../LICENSE)。随包 [NOTICE](../NOTICE) 的 NO CLAUDE 仅为自愿请求。Python 的 README 进入发行说明，wheel 的 `.dist-info/licenses/` 与 sdist 顶层均含 LICENSE、NOTICE、THIRD_PARTY_NOTICES。改许可声明时同步两个包目录，安装检查会比对仓库正文。正式标签须能公开取得对应源码、锁文件与构建说明。

Python 参照本地 league-tools 3.0.0（0bfc03e）的 native-wheels 工作流。支持标准 CPython 3.10 起的稳定 ABI，使用 cp310-abi3。每个目标分别在 3.10 和 3.15 安装同一个轮子，不声明已覆盖自由线程、PyPy、musl 或其他架构。

| 系统 | 架构 | 工作流运行机 |
| --- | --- | --- |
| Windows | x64 | windows-latest |
| Linux glibc 2.17+ | x86_64、aarch64 | ubuntu-24.04、ubuntu-24.04-arm，用 Zig 构建 manylinux2014 |
| macOS | Intel、Apple Silicon | macos-15-intel、macos-15 |

开发、锁定依赖、构建和打包统一用 Aube 2.13.0。npm CLI 用于验证 npm 消费环境及向 npm 注册表发布。正式流程不在发布任务重打包，不设置长期发布令牌。

## 先本地，再绑定

可信发布绑定 GitHub Actions 身份，本机 Git 只需已有的 origin。账号持有人可以先在 [PyPI 账户发布页](https://pypi.org/manage/account/publishing/) 添加 GitHub pending publisher。npm 首发前先准备已验证邮箱、已启用双因素认证的维护者账号。以下字段大小写与工作流一致。

| 配置项 | PyPI 新项目 | npm 包创建后 |
| --- | --- | --- |
| Project / Package | `lol-audio-event-semantics` | `lol-audio-event-semantics-web` |
| Owner / Organization or user | `Virace` | `Virace` |
| Repository | `lol-event-semantics` | `lol-event-semantics` |
| Workflow filename | `core-release.yml` | `core-release.yml` |
| Environment | `pypi` | `npm` |

1. 按[独立构建](../core/README.md#独立构建)生成 wheel、sdist 和 tgz。在干净环境安装后用 `verify.py` 核对两端，再用真实归档比对。源码包应能单独重建，Web 包不得夹带词库、测试或构建依赖。仓库根目录可运行下列 PowerShell 命令。最后一步只在本机预演。

   ```powershell
   actionlint .github/workflows/core-release.yml
   $sdist = (Resolve-Path dist/core/python/lol_audio_event_semantics-0.1.0.tar.gz).Path
   uv run --no-project --isolated --python 3.10 --with $sdist python -I -B core/tests/verify.py
   $web = (Resolve-Path dist/core/web/lol-audio-event-semantics-web-0.1.0.tgz).Path
   npm publish $web --ignore-scripts --offline --dry-run --access public --registry=https://registry.npmjs.org
   ```

2. 经授权将代码和工作流放入正式仓库后，先手动运行 `workflow_dispatch`。手动入口只生成和核验归档。核对五个 wheel、一个 sdist、一个 tgz 的版本、文件清单、SHA-256 与安装结果。CI 使用共享样例和边界输入。真实 CSV 留在本地。
3. 获准后在 [GitHub Environments](https://github.com/Virace/lol-event-semantics/settings/environments) 配置上表两个环境。建议只允许 `core-v*` 标签并按需要设置审批。确认 PyPI 的 [pending publisher](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/) 已添加。它在首次发布时创建项目，不预留名称。无需本机 PyPI 登录或长期令牌。
4. [npm 要求包先存在](https://docs.npmjs.com/cli/v11/commands/npm-trust/)。首版保留 `CORE_NPM_OIDC` 未设置。正式标签构建成功且获准发布后，由维护者用 `npm login --registry=https://registry.npmjs.org/` 登录并完成验证，使用 `npm whoami --registry=https://registry.npmjs.org/` 核对身份。下载该次运行的 `core-web`，解开 Actions 外层归档，核实 tgz 摘要。用同一个 tgz 预演，正式发布时才移除示例命令的 `--offline --dry-run`。禁止重新打包。后续版本准备好后，按 [npm Trusted Publishing](https://docs.npmjs.com/trusted-publishers/) 在包设置中授权上表工作流直接发布，设置[仓库变量](https://github.com/Virace/lol-event-semantics/settings/variables/actions) `CORE_NPM_OIDC=true`。新配置需在两天内首次成功可信发布。不要把本机凭据放入 CI。
5. 获准正式发布后，从 main 上已验提交新建并推送与包号一致的 `core-v0.1.0` 标签。只接受正式仓库新标签。工作流核对版本和 main 历史，两端共同完成验证后，PyPI 上传六份文件。启用 npm 可信发布时同步发布已验证的 tgz 并生成 provenance。只有发布任务拥有 OIDC 写权限。未启用 npm 可信发布时，npm 任务跳过，需按上一步完成首包，不能把跳过视为发布成功。
6. 分别核实注册表版本、摘要和重新安装结果，再通知下游可用版本。若某端失败，保留成功端的版本和归档，只重试失败端。已公开的错误版本不能覆盖，消费者回退到已验版本，修复后用新版本重新发布。需要撤回、弃用或切换标签时单独确认。

## 本地候选文件

以下为首发前新增接口和许可文件后的本机产物。早期同号包和本次包不能混装。标签构建另记该次 SHA-256，不用本表代替远端核验。

| dist/core 下的文件 | 字节 | SHA-256 |
| --- | ---: | --- |
| `python/lol_audio_event_semantics-0.1.0-cp310-abi3-win_amd64.whl` | 147,701 | `4938ada7280d93e7b7300d34f6a80732c8acf1ef99f3d776bb7633c467fa69b4` |
| `python/lol_audio_event_semantics-0.1.0.tar.gz` | 28,449 | `fd288bb8dc6a6d799c19be284c352a64dbce9e5af3d1c84a959514ef5f71cbb0` |
| `web/lol-audio-event-semantics-web-0.1.0.tgz` | 29,247 | `ddf648a32016d750e4d0a809603a158cb3cca443563e30d217ab197f52bb8488` |

## 0.1.0 本地优化复核

使用 16.24.8476386 zh_CN 全部 102,006 条声明，保留同名、无媒体和未识别项。Windows x64、CPython 3.15.3、Node 26.15.1、Rust 1.100.1。先读完 CSV，单条逐一调用，批量每次最多 1,024 条。每种模式先预热一次，再计五次取中位数。计时包含两端公开 API 的结果构造，排除 CSV 读取、进程传输和实例初始化。时间越小越好。

| 指标 | 补充接口前同机复测 | 当前候选 |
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

本机已用标准 CPython 3.10 至 3.15 分别安装 Windows x64 wheel，另用 3.10 从 sdist 重建并验证。Aube 打包后以 npm 离线安装，核对实际加载的声明、JS、WASM、许可与版本。Linux、macOS 和注册表身份验证结果以对应版本的 Actions 运行记录为准。
