# -*- coding: utf-8 -*-
"""交易引擎 — OpenSecTradeContext 封装，下单、撤单、查询订单/持仓/账户。"""

import threading
from datetime import datetime

from futu import (
    OpenSecTradeContext,
    ModifyOrderOp,
    OrderType,
    OrderStatus,
    TrdEnv,
    TrdMarket,
    TrdSide,
    RET_OK,
)

_ctx: OpenSecTradeContext | None = None
_lock = threading.Lock()
_trd_env = TrdEnv.SIMULATE
_acc_id: int = 0
# env→acc_id 映射，切换环境时自动换账户
_env_acc_map: dict[str, int] = {}


def _rebuild_ctx():
    """切换模拟/真实环境后必须重建 context，否则后续请求仍指向旧环境。"""
    global _ctx
    with _lock:
        if _ctx is not None:
            try:
                _ctx.close()
            except Exception:
                pass
            _ctx = None


def _get_ctx() -> OpenSecTradeContext:
    global _ctx
    if _ctx is None:
        _ctx = OpenSecTradeContext(
            host="127.0.0.1",
            port=11111,
        )
    return _ctx


def close():
    global _ctx
    with _lock:
        if _ctx is not None:
            _ctx.close()
            _ctx = None


def set_trd_env(env: str):
    global _trd_env, _acc_id
    _trd_env = TrdEnv.SIMULATE if env == "SIMULATE" else TrdEnv.REAL
    # 切换到对应环境的账户
    env_key = "SIMULATE" if _trd_env == TrdEnv.SIMULATE else "REAL"
    if env_key in _env_acc_map:
        _acc_id = _env_acc_map[env_key]
    _rebuild_ctx()


def get_trd_env() -> str:
    return "SIMULATE" if _trd_env == TrdEnv.SIMULATE else "REAL"


def set_acc_id(acc_id: int):
    global _acc_id
    _acc_id = acc_id


def get_acc_list() -> list[dict]:
    """获取交易账户列表。"""
    with _lock:
        ctx = _get_ctx()
    ret, data = ctx.get_acc_list()
    if ret != RET_OK:
        return []
    accs = []
    for _, row in data.iterrows():
        accs.append({
            "acc_id": int(row["acc_id"]),
            "trd_env": str(row.get("trd_env", "")),
            "trdmarket_auth": str(row.get("trdmarket_auth", "")),
        })
    return accs


def unlock(password: str) -> bool:
    """解锁交易密码。"""
    with _lock:
        ctx = _get_ctx()
    ret, data = ctx.unlock_trade(password=password)
    return ret == RET_OK


ORDER_STATUS_MAP = {
    "SUBMITTING": "SUBMITTING",
    "SUBMITTED": "SUBMITTED",
    "FILLED_PART": "FILLED_PART",
    "FILLED_ALL": "FILLED_ALL",
    "CANCELLED_ALL": "CANCELLED",
    "CANCELLED_PART": "CANCELLED_PART",
    "FAILED": "FAILED",
    "DISABLED": "DISABLED",
    "DELETED": "DELETED",
}

# Integer enum values from Futu OrderStatus
_ORDER_STATUS_INT_MAP = {
    0: "SUBMITTING",
    1: "SUBMITTED",
    2: "FILLED_PART",
    3: "FILLED_ALL",
    4: "CANCELLED_ALL",
    5: "CANCELLED_PART",
    6: "FAILED",
    7: "DISABLED",
    8: "DELETED",
}


def _parse_order_status(raw) -> str:
    """Parse order_status from DataFrame — may be string, int, or enum object."""
    try:
        raw_str = str(raw)
        # If it looks like an enum name (UPPER_CASE)
        if raw_str and raw_str[0].isupper() and "_" in raw_str:
            return raw_str
        # If it's an integer or can be parsed as int
        return _ORDER_STATUS_INT_MAP.get(int(raw), raw_str)
    except (ValueError, TypeError):
        return str(raw)


def _status_display(raw) -> str:
    status = _parse_order_status(raw)
    return ORDER_STATUS_MAP.get(status, status)


def _can_cancel(raw) -> bool:
    status = _parse_order_status(raw)
    return status in ("SUBMITTED", "FILLED_PART")


def place_order(code: str, market: str, price: float, qty: int,
                trd_side: str, order_type: str) -> dict:
    """下单。返回 {order_id, ...}。"""
    full_code = f"{market}.{code}"
    side = TrdSide.BUY if trd_side == "BUY" else TrdSide.SELL
    otype = OrderType.NORMAL if order_type == "NORMAL" else OrderType.MARKET

    with _lock:
        ctx = _get_ctx()
    ret, data = ctx.place_order(
        price=price,
        qty=qty,
        code=full_code,
        trd_side=side,
        order_type=otype,
        trd_env=_trd_env,
        acc_id=_acc_id,
    )
    if ret != RET_OK:
        raise RuntimeError(str(data))

    row = data.iloc[0]
    return {
        "order_id": str(row["order_id"]),
        "status": _status_display(row.get("order_status", 0)),
    }


def modify_order(action: str, order_id: str, qty: int = 0, price: float = 0.0) -> dict:
    """撤单或改单。action: CANCEL | MODIFY。"""
    with _lock:
        ctx = _get_ctx()

    if action == "CANCEL":
        op = ModifyOrderOp.CANCEL
    elif action == "MODIFY":
        op = ModifyOrderOp.NORMAL
    else:
        raise ValueError(f"Unknown action: {action}")

    ret, data = ctx.modify_order(
        modify_order_op=op,
        order_id=order_id,
        qty=qty,
        price=price,
        trd_env=_trd_env,
        acc_id=_acc_id,
    )
    if ret != RET_OK:
        raise RuntimeError(str(data))
    return {"ok": True}


def get_orders() -> list[dict]:
    """查询今日订单。"""
    with _lock:
        ctx = _get_ctx()
    ret, data = ctx.order_list_query(
        trd_env=_trd_env,
        acc_id=_acc_id,
        refresh_cache=True,
    )
    if ret != RET_OK:
        return []

    orders = []
    for _, row in data.iterrows():
        full_code = str(row.get("code", ""))
        market = full_code.split(".")[0] if "." in full_code else ""
        code = full_code.split(".")[1] if "." in full_code else full_code

        raw_status = row.get("order_status", 0)

        orders.append({
            "order_id": str(row["order_id"]),
            "code": code,
            "name": str(row.get("stock_name", "")),
            "market": market,
            "trd_side": "SELL" if str(row.get("trd_side", "")).upper() == "SELL" else "BUY",
            "order_type": "MARKET" if str(row.get("order_type", "")).upper() == "MARKET" else "NORMAL",
            "price": float(row.get("price", 0)),
            "qty": int(row.get("qty", 0)),
            "filled_qty": int(row.get("dealt_qty", 0)),
            "dealt_avg_price": float(row.get("dealt_avg_price", 0)),
            "status": _status_display(raw_status),
            "can_cancel": _can_cancel(raw_status),
            "create_time": str(row.get("create_time", "")),
            "update_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "trd_env": get_trd_env(),
        })
    # Persist to local SQLite
    import db
    db.upsert_orders(orders)
    return orders


def get_positions() -> list[dict]:
    """查询当前持仓。"""
    with _lock:
        ctx = _get_ctx()
    ret, data = ctx.position_list_query(
        trd_env=_trd_env,
        acc_id=_acc_id,
        refresh_cache=True,
    )
    if ret != RET_OK:
        return []

    positions = []
    for _, row in data.iterrows():
        full_code = str(row.get("code", ""))
        market = full_code.split(".")[0] if "." in full_code else ""
        code = full_code.split(".")[1] if "." in full_code else full_code

        positions.append({
            "code": code,
            "name": str(row.get("stock_name", "")),
            "market": market,
            "qty": int(row.get("qty", 0)),
            "can_sell_qty": int(row.get("can_sell_qty", 0)),
            "avg_cost": float(row.get("cost_price", 0)),
            "current_price": float(row.get("nominal_price", 0)),
            "market_value": float(row.get("market_val", 0)),
            "pl": float(row.get("pl_val", 0)),
            "pl_ratio": float(row.get("pl_ratio", 0)),
            "trd_env": get_trd_env(),
        })
    return positions


def get_account_info() -> dict | None:
    """查询账户资金。"""
    with _lock:
        ctx = _get_ctx()
    ret, data = ctx.accinfo_query(trd_env=_trd_env, acc_id=_acc_id)
    if ret != RET_OK:
        return None

    row = data.iloc[0]
    return {
        "acc_id": _acc_id,
        "cash": float(row.get("cash", 0)),
        "market_value": float(row.get("market_val", 0)),
        "total_assets": float(row.get("total_assets", 0)),
        "power": float(row.get("power", 0)),
        "currency": str(row.get("currency", "HKD")),
        "trd_env": get_trd_env(),
    }


def _get_lot_size(code: str, market: str) -> int:
    """从行情快照获取每手股数。"""
    from quote_engine import get_snapshot
    snap = get_snapshot(f"{market}.{code}")
    if snap:
        return snap.get("lot_size", 1)
    return 1


def get_max_buyable(code: str, market: str, price: float, trd_side: str = "BUY") -> dict:
    """查询最大可买/可卖数量。"""
    full_code = f"{market}.{code}"
    with _lock:
        ctx = _get_ctx()
    ret, data = ctx.acctradinginfo_query(
        code=full_code,
        order_type=OrderType.NORMAL,
        price=price,
        trd_env=_trd_env,
        acc_id=_acc_id,
    )
    if ret != RET_OK:
        return {"max_buy_qty": 0, "max_sell_qty": 0, "lot_size": 1}

    row = data.iloc[0]
    max_cash = float(row.get("max_cash_buy", 0) or 0)
    return {
        "max_buy_qty": int(max_cash / price) if price > 0 else 0,
        "max_sell_qty": int(float(row.get("max_position_sell", 0) or 0)),
        "lot_size": _get_lot_size(code, market),
    }
