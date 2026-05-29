#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""futu-trader 后端 — Flask HTTP 服务，行情 + 交易 API。"""

import json
import os
import sys
import threading

from flask import Flask, Response, request
from flask_cors import CORS

from db import get_order_history
from stock_index import ensure_built, lookup_name, search_stocks
from quote_engine import close as quote_close, get_orderbook, get_snapshot, subscribe
from trade_engine import (
    _env_acc_map,
    close as trade_close,
    get_acc_list,
    get_account_info,
    get_max_buyable,
    get_orders,
    get_positions,
    get_trd_env,
    modify_order,
    place_order,
    set_acc_id,
    set_trd_env,
    unlock,
)

app = Flask(__name__, template_folder="templates")
CORS(app)

# 全局状态
_server_ready = False
_startup_error: str | None = None


def _init():
    """
    后台异步初始化：连接 FutuOpenD、获取账户列表。
    失败不阻塞服务启动——前端轮询 /api/status 会知道何时就绪。
    """
    global _server_ready, _startup_error
    try:
        # 预热行情连接
        from quote_engine import _get_ctx as _qctx
        _qctx()
        print("[server] 行情引擎已就绪", flush=True)

        # 预热交易连接
        from trade_engine import _get_ctx as _tctx
        _tctx()
        print("[server] 交易引擎已就绪", flush=True)

        # 获取默认账户，构建 env→acc_id 映射
        accs = get_acc_list()
        if accs:
            for a in accs:
                env_key = str(a.get("trd_env", "")).upper()
                if env_key in ("SIMULATE", "REAL") and env_key not in _env_acc_map:
                    _env_acc_map[env_key] = a["acc_id"]

            # 默认选模拟盘，避免误操作真实资金
            sim_acc = _env_acc_map.get("SIMULATE", accs[0]["acc_id"])
            set_acc_id(sim_acc)
            set_trd_env("SIMULATE")
            print(f"[server] 默认账户: acc_id={sim_acc}, env=SIMULATE", flush=True)
        else:
            print("[server] 警告: 未找到交易账户，请检查 FutuOpenD 登录状态", flush=True)

        _server_ready = True
    except Exception as e:
        _startup_error = str(e)
        print(f"[server] 初始化失败: {e}", flush=True)


# ---------- CORS 安全准备 ----------

def _cors_headers(response: dict, status: int = 200) -> Response:
    body = json.dumps(response, ensure_ascii=False)
    return Response(body, status=status, mimetype="application/json; charset=utf-8")


# ---------- 搜索 ----------

@app.route("/api/search")
def api_search():
    q = request.args.get("q", "").strip()
    if not q or len(q) < 1:
        return _cors_headers({"ok": True, "results": []})

    ensure_built()
    results = search_stocks(q, max_results=10)
    return _cors_headers({"ok": True, "results": results})


# ---------- 行情 ----------

@app.route("/api/quote")
def api_quote():
    code = request.args.get("code", "").strip()
    market = request.args.get("market", "").strip().upper()
    if not code or market not in ("HK", "US", "SH", "SZ"):
        return _cors_headers({"ok": False, "error": "需要 code 和 market"}, 400)

    full_code = f"{market}.{code}"
    subscribe(full_code)

    quote = get_snapshot(full_code)
    if quote is None:
        # 快照获取失败时（如新股或订阅未就绪），利用搜索索引提供名称 fallback，
        # 让前端至少能显示代码+名称，防止空白面板
        ensure_built()
        name = lookup_name(code, market)
        _CURRENCY_MAP = {"US": "USD", "HK": "HKD", "SH": "CNY", "SZ": "CNY"}
        return _cors_headers({
            "ok": True,
            "quote": {
                "code": full_code,
                "name": name,
                "market": market,
                "currency": _CURRENCY_MAP.get(market, "HKD"),
                "timestamp": __import__("datetime").datetime.now().strftime("%H:%M:%S"),
            },
        })

    return _cors_headers({"ok": True, "quote": quote})


@app.route("/api/orderbook")
def api_orderbook():
    """五档买卖盘口。"""
    code = request.args.get("code", "").strip()
    market = request.args.get("market", "").strip().upper()
    if not code or market not in ("HK", "US", "SH", "SZ"):
        return _cors_headers({"ok": False, "error": "需要 code 和 market"}, 400)

    full_code = f"{market}.{code}"
    ob = get_orderbook(full_code)
    if ob is None:
        return _cors_headers({"ok": True, "order_book": {"code": full_code, "bids": [], "asks": []}})
    return _cors_headers({"ok": True, "order_book": ob})


# ---------- 交易 ----------

def _ensure_trade_ctx():
    """检查交易上下文是否可用。"""
    try:
        from trade_engine import _get_ctx
        _get_ctx()
        return True
    except Exception:
        return False


@app.route("/api/trade/accs")
def api_trade_accs():
    if not _ensure_trade_ctx():
        return _cors_headers({"ok": False, "error": "交易服务不可用"}, 503)
    try:
        accs = get_acc_list()
        return _cors_headers({"ok": True, "accounts": accs})
    except Exception as e:
        return _cors_headers({"ok": False, "error": str(e)}, 500)


@app.route("/api/trade/unlock", methods=["POST"])
def api_trade_unlock():
    body = request.get_json(force=True) or {}
    password = body.get("password", "")
    if not password:
        return _cors_headers({"ok": False, "error": "需要交易密码"}, 400)

    try:
        ok = unlock(password)
        if ok:
            return _cors_headers({"ok": True, "msg": "解锁成功"})
        else:
            return _cors_headers({"ok": False, "error": "解锁失败，请检查密码"})
    except Exception as e:
        return _cors_headers({"ok": False, "error": str(e)}, 500)


@app.route("/api/trade/place", methods=["POST"])
def api_trade_place():
    body = request.get_json(force=True) or {}
    code = body.get("code", "").strip()
    market = body.get("market", "").strip().upper()
    price = float(body.get("price", 0))
    qty = int(body.get("qty", 0))
    trd_side = body.get("trd_side", "BUY").strip().upper()
    order_type = body.get("order_type", "NORMAL").strip().upper()

    if not code or market not in ("HK", "US", "SH", "SZ"):
        return _cors_headers({"ok": False, "error": "参数错误: code/market"}, 400)
    if qty <= 0:
        return _cors_headers({"ok": False, "error": "数量必须大于 0"}, 400)
    if price <= 0 and order_type != "MARKET":
        return _cors_headers({"ok": False, "error": "限价单价格必须大于 0"}, 400)
    if trd_side not in ("BUY", "SELL"):
        return _cors_headers({"ok": False, "error": "交易方向错误"}, 400)

    try:
        result = place_order(code, market, price, qty, trd_side, order_type)
        return _cors_headers({"ok": True, **result})
    except Exception as e:
        return _cors_headers({"ok": False, "error": str(e)}, 500)


@app.route("/api/trade/modify", methods=["POST"])
def api_trade_modify():
    body = request.get_json(force=True) or {}
    action = body.get("action", "").strip().upper()
    order_id = str(body.get("order_id", "")).strip()
    qty = int(body.get("qty", 0))
    price = float(body.get("price", 0))

    if action not in ("CANCEL", "MODIFY"):
        return _cors_headers({"ok": False, "error": "action 需要是 CANCEL 或 MODIFY"}, 400)
    if not order_id:
        return _cors_headers({"ok": False, "error": "需要 order_id"}, 400)

    try:
        result = modify_order(action, order_id, qty, price)
        return _cors_headers({"ok": True, **result})
    except Exception as e:
        return _cors_headers({"ok": False, "error": str(e)}, 500)


@app.route("/api/trade/orders")
def api_trade_orders():
    try:
        orders = get_orders()
        return _cors_headers({"ok": True, "orders": orders})
    except Exception as e:
        return _cors_headers({"ok": False, "error": str(e)}, 500)


@app.route("/api/trade/orders/history")
def api_trade_orders_history():
    """本地 SQLite 历史订单。"""
    code = request.args.get("code", "").strip()
    try:
        limit = min(int(request.args.get("limit", 100)), 1000)
    except ValueError:
        limit = 100
    orders = get_order_history(code=code, limit=limit)
    return _cors_headers({"ok": True, "orders": orders})


@app.route("/api/trade/positions")
def api_trade_positions():
    try:
        positions = get_positions()
        return _cors_headers({"ok": True, "positions": positions})
    except Exception as e:
        return _cors_headers({"ok": False, "error": str(e)}, 500)


@app.route("/api/trade/account")
def api_trade_account():
    try:
        info = get_account_info()
        if info is None:
            return _cors_headers({"ok": False, "error": "获取账户信息失败"}, 500)
        return _cors_headers({"ok": True, "account": info})
    except Exception as e:
        return _cors_headers({"ok": False, "error": str(e)}, 500)


@app.route("/api/trade/buyable")
def api_trade_buyable():
    code = request.args.get("code", "").strip()
    market = request.args.get("market", "").strip().upper()
    price = float(request.args.get("price", 0))

    if not code or market not in ("HK", "US", "SH", "SZ") or price <= 0:
        return _cors_headers({"ok": False, "error": "参数错误"}, 400)

    try:
        result = get_max_buyable(code, market, price)
        return _cors_headers({"ok": True, **result})
    except Exception as e:
        return _cors_headers({"ok": False, "error": str(e)}, 500)


@app.route("/api/trade/env", methods=["POST"])
def api_trade_env():
    """切换模拟/真实交易环境。"""
    body = request.get_json(force=True) or {}
    env = body.get("env", "SIMULATE").strip().upper()
    if env not in ("SIMULATE", "REAL"):
        return _cors_headers({"ok": False, "error": "env 需要是 SIMULATE 或 REAL"}, 400)
    set_trd_env(env)
    return _cors_headers({"ok": True, "trd_env": get_trd_env()})


# ---------- 状态 ----------

@app.route("/api/status")
def api_status():
    return _cors_headers({
        "ok": True,
        "futu_connected": _server_ready,
        "trd_env": get_trd_env() if _server_ready else "SIMULATE",
        "server_time": __import__("datetime").datetime.now().strftime("%H:%M:%S"),
    })


def main():
    # 后台初始化
    threading.Thread(target=_init, daemon=True).start()
    # 后台构建搜索索引
    threading.Thread(target=ensure_built, daemon=True).start()

    port = int(os.environ.get("PORT", 8767))
    print(f"futu-trader 后端 — http://127.0.0.1:{port}/", flush=True)
    print("支持 HK / US / SH / SZ 市场", flush=True)
    app.run(host="127.0.0.1", port=port, debug=False, threaded=True)


if __name__ == "__main__":
    main()
