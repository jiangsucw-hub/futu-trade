# -*- coding: utf-8 -*-
"""行情引擎 — OpenQuoteContext 封装，快照查询 + 实时订阅 + TTL 缓存。"""

import threading
import time
from datetime import datetime

from futu import OpenQuoteContext, SubType, RET_OK

_ctx: OpenQuoteContext | None = None
_lock = threading.Lock()
_subscribed: set[str] = set()           # QUOTE 订阅
_ob_subscribed: set[str] = set()        # ORDER_BOOK 订阅

# TTL caches
_CACHE_TTL = 2.0          # 行情缓存 2 秒
_snapshot_cache: dict[str, tuple[float, dict]] = {}
_orderbook_cache: dict[str, tuple[float, dict]] = {}


def _get_ctx() -> OpenQuoteContext:
    global _ctx
    if _ctx is None:
        _ctx = OpenQuoteContext(host="127.0.0.1", port=11111)
    return _ctx


def close():
    global _ctx
    with _lock:
        if _ctx is not None:
            _ctx.close()
            _ctx = None
            _subscribed.clear()
            _ob_subscribed.clear()
            _snapshot_cache.clear()
            _orderbook_cache.clear()


def subscribe(full_code: str) -> bool:
    """订阅标的实时行情。"""
    with _lock:
        ctx = _get_ctx()
        try:
            if full_code not in _subscribed:
                ret, _ = ctx.subscribe([full_code], [SubType.QUOTE])
                if ret == RET_OK:
                    _subscribed.add(full_code)
                    return True
                return False
            return True
        except Exception:
            return False


def get_orderbook(full_code: str) -> dict | None:
    """获取五档买卖盘口 (带 TTL 缓存)。"""
    now = time.time()
    with _lock:
        cached = _orderbook_cache.get(full_code)
        if cached and now - cached[0] < _CACHE_TTL:
            return cached[1]

    with _lock:
        ctx = _get_ctx()

    try:
        if full_code not in _ob_subscribed:
            ret, _ = ctx.subscribe([full_code], [SubType.ORDER_BOOK], subscribe_push=False)
            if ret == RET_OK:
                _ob_subscribed.add(full_code)
            else:
                return None

        ret, data = ctx.get_order_book(full_code)
        if ret != RET_OK or not isinstance(data, dict):
            return None

        code = str(data.get("code", full_code))

        def parse_levels(val, max_levels=5):
            if not isinstance(val, list):
                return []
            result = []
            for item in val[:max_levels]:
                if isinstance(item, (tuple, list)) and len(item) >= 2:
                    result.append({
                        "price": float(item[0]),
                        "qty": float(item[1]),
                        "order_count": int(item[2]) if len(item) >= 3 else 0,
                    })
            return result

        result = {
            "code": code,
            "bids": parse_levels(data.get("Bid")),
            "asks": parse_levels(data.get("Ask")),
        }
        _orderbook_cache[full_code] = (now, result)
        return result
    except Exception:
        return None


def get_snapshot(full_code: str) -> dict | None:
    """获取单个标的行情快照 (带 TTL 缓存)。"""
    now = time.time()
    with _lock:
        cached = _snapshot_cache.get(full_code)
        if cached and now - cached[0] < _CACHE_TTL:
            return cached[1]

    with _lock:
        ctx = _get_ctx()

    try:
        ret, data = ctx.get_market_snapshot([full_code])
        if ret != RET_OK or data.empty:
            return None

        row = data.iloc[0]
        last = float(row.get("last_price", 0) or 0)
        prev = float(row.get("prev_close_price", 0) or 0)
        change = round(last - prev, 2)
        pct = round((change / prev) * 100, 2) if prev > 0 else 0.0

        market = full_code.split(".")[0] if "." in full_code else ""
        _CURRENCY_MAP = {"US": "USD", "HK": "HKD", "SH": "CNY", "SZ": "CNY"}
        currency = _CURRENCY_MAP.get(market, "HKD")

        result = {
            "code": full_code,
            "name": str(row.get("stock_name", row.get("name", ""))),
            "last_price": last,
            "change": change,
            "change_pct": pct,
            "high": float(row.get("high_price", 0) or 0),
            "low": float(row.get("low_price", 0) or 0),
            "open": float(row.get("open_price", 0) or 0),
            "prev_close": prev,
            "volume": int(row.get("volume", 0) or 0),
            "turnover": float(row.get("turnover", 0) or 0),
            "lot_size": int(row.get("lot_size", 0) or 0),
            "bid_price": float(row.get("bid_price", 0) or 0),
            "ask_price": float(row.get("ask_price", 0) or 0),
            "bid_vol": int(row.get("bid_vol", 0) or 0),
            "ask_vol": int(row.get("ask_vol", 0) or 0),
            "market": market,
            "currency": currency,
            "timestamp": datetime.now().strftime("%H:%M:%S"),
        }
        _snapshot_cache[full_code] = (now, result)
        return result
    except Exception:
        return None
