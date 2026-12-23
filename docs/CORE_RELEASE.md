# 内核双包发布入口

[Web](../.github/workflows/core-release.yml) 和 [Python](../.github/workflows/python-release.yml) 分别由 `web-vX.Y.Z` 和 `python-vX.Y.Z` 标签触发。默认手动运行只构建和验证。可在 [GitHub Actions](https://github.com/Virace/lol-event-semantics/actions) 查看各自的运行。

仅在 `ci/macos-arm64-python-0.1.0` 分支手动运行 Python 发布任务时，从原标签 `python-v0.1.0` 构建并试装 macOS ARM64 wheel。该分支会将这一份文件补发到 PyPI，若已有对应平台文件则停止。无需移动标签或重传其他文件。

公开包的核对命令见[安装后复核](../core/README.md#安装后复核)。
