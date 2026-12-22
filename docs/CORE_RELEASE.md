# 内核双包发布

[Core release](https://github.com/Virace/lol-event-semantics/actions/workflows/core-release.yml) 从同一个提交构建 [Python 包](https://pypi.org/project/lol-audio-event-semantics/) 和 [Web 包](https://www.npmjs.com/package/lol-audio-event-semantics-web)。手动运行只验证和保存归档。向正式仓库推送新的 `core-vX.Y.Z` 标签才会触发发布。

## 发版前

1. 同步 `core/Cargo.toml` 的 workspace 版本、`core/Cargo.lock` 和 `core/web/package.json`。核对两端类型、用法和版本示例。改变字段含义或破坏兼容时另升协议号。新增分类要说明原标签、受影响声明和下游筛选变化。
2. 按[独立构建与试装](../core/README.md#独立构建)验证两端，在根目录运行 `actionlint .github/workflows/core-release.yml`。内核或绑定有变化时，用[同一批真实声明](LAU_BASELINE.md)比较分类、检索、对象、[耗时和体积](LAU_BASELINE.md#性能与体积)。真实 CSV 留在本机。
3. 确认两个注册表都没有目标版本。在 `main` 手动运行[工作流](../.github/workflows/core-release.yml)，记录提交 SHA。核对以下七份归档的版本、文件清单、摘要和安装结果。源码包应能独立重建。两个发布作业此时都应跳过。

## 发布矩阵

| 归档 | 目标 | 运行机 |
| --- | --- | --- |
| Python wheel | Windows x64 | `windows-latest` |
| Python wheel | Linux glibc 2.17+，x86_64 和 aarch64 | `ubuntu-24.04`、`ubuntu-24.04-arm`，用 Zig 构建 manylinux2014 |
| Python wheel | macOS Intel 和 Apple Silicon | `macos-15-intel`、`macos-26` |
| Python sdist | 在 CPython 3.10 重建和试装 | `ubuntu-24.04` |
| Web tgz | ES 模块、TypeScript 声明和独立 WASM | `ubuntu-24.04` 构建，五个平台分别试装 |

每个平台在标准 CPython 3.10 和 3.15 上安装同一个 `cp310-abi3` 轮子，用 `core/tests/verify.py` 对照同一份 Web 归档。矩阵未覆盖自由线程、PyPy 和 musl。

两个包使用 [AGPL-3.0-only](../LICENSE)。核对各自的 LICENSE、[NOTICE](../NOTICE) 和 Python 包的 THIRD_PARTY_NOTICES。Web 包不应包含词库、测试或构建依赖。标签所指的对应源码、锁文件和构建说明须公开可取。

## 正式发布与验收

1. 演练通过且获准发布后，在已验证的提交上创建并推送对应版本的标签。工作流核对标签、包号和 `main` 历史，重新完成构建和五平台验证。
2. 检查 `pypi` 和 `npm` 两个作业均成功。各作业通过同名 GitHub Environment 和 OIDC 发布本次运行验证过的归档。只有这两个作业获得 `id-token: write`。不得在发布作业重新打包。
3. 从 PyPI 核对 `lol-audio-event-semantics` 的五个轮子和源码包，从 npm 核对 `lol-audio-event-semantics-web` 的版本、`latest` 和来源证明。将公开下载文件与标签运行的归档逐个比对。再从注册表安装，运行[双端复核](../core/README.md#安装后复核)。

如果某个作业失败或超时，先回读注册表，排除已上传但仍在等待收录的情况。保留已成功的版本，仅重试未发布的部分。已公开的错误版本不能覆盖，消费者先回退到已验证版本，修复后用新版本发布。撤回、弃用或移动标签需单独确认。
