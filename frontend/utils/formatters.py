"""数值格式化工具。QLocale.c() 用系统 locale 添加千位分隔符。"""

from PySide6.QtCore import QLocale


def format_num(value: float, decimals: int = 2) -> str:
    if value == 0 and decimals > 0:
        return f"{0:.{decimals}f}"
    locale = QLocale.c()
    return locale.toString(value, 'f', decimals)


def format_int(value: int) -> str:
    if value == 0:
        return "0"
    return QLocale.c().toString(value)


def format_change(change: float, pct: float) -> str:
    sign = "+" if change > 0 else ""
    return f"{sign}{format_num(change, 2)}  ({sign}{format_num(pct, 2)}%)"


def format_volume(vol: int) -> str:
    """成交量格式化，按中文习惯显示万/亿。"""
    if vol >= 1_0000_0000:
        return f"{vol / 1_0000_0000:.2f}亿"
    if vol >= 1_0000:
        return f"{vol / 1_0000:.2f}万"
    return format_int(vol)


def format_turnover(amount: float) -> str:
    """成交额格式化，按中文习惯显示万/亿。"""
    if amount >= 1_0000_0000:
        return f"{amount / 1_0000_0000:.2f}亿"
    if amount >= 1_0000:
        return f"{amount / 1_0000:.2f}万"
    return format_num(amount, 2)


