"""现场采集和累计语料共用的事件名筛选。"""


def is_excluded_event_name(raw_event_name: str) -> bool:
    """沿用历史 raw 的 TFT 排除范围，不改写原名。"""
    return "tft" in raw_event_name.lower()
