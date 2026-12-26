"""为快照、Data Dragon 和腾讯来源下载原始字节。"""

from __future__ import annotations

import time
import urllib.request
from http.client import HTTPException


def fetch_bytes(url: str, *, attempts: int = 4, backoff: float = 2.0, timeout: int = 60) -> bytes:
    """下载 URL 的原始字节，失败按线性退避重试。

    Args:
        url: 目标地址。
        attempts: 总尝试次数。
        backoff: 基础退避秒数（第 n 次失败后等待 backoff*n 秒）。
        timeout: 单次请求超时秒数。

    Returns:
        响应字节。

    Raises:
        RuntimeError: 全部尝试失败（携带最后一次异常）。
    """

    if attempts < 1:
        raise ValueError("下载尝试次数至少为 1")
    last: Exception | None = None
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as response:
                data: bytes = response.read()
                return data
        except (OSError, HTTPException) as exc:
            last = exc
            if attempt < attempts - 1:
                time.sleep(backoff * (attempt + 1))
    raise RuntimeError(f"下载失败（重试 {attempts} 次）：{url}") from last
