# -*- coding: utf-8 -*-
"""SQLite 本地持久化 — 订单/成交记录。"""

import sqlite3
import os
import threading

DB_PATH = os.path.join(os.path.dirname(__file__), "trader.db")
_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id TEXT UNIQUE NOT NULL,
    code TEXT,
    name TEXT,
    market TEXT,
    trd_side TEXT,
    order_type TEXT,
    price REAL,
    qty INTEGER,
    filled_qty INTEGER DEFAULT 0,
    dealt_avg_price REAL DEFAULT 0,
    status TEXT,
    can_cancel INTEGER DEFAULT 0,
    create_time TEXT,
    update_time TEXT,
    trd_env TEXT
);

CREATE INDEX IF NOT EXISTS idx_orders_code ON orders(code);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);
CREATE INDEX IF NOT EXISTS idx_orders_create_time ON orders(create_time);
"""


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with _lock:
        conn = _get_conn()
        conn.executescript(SCHEMA)
        conn.commit()
        conn.close()


def upsert_orders(orders: list[dict]):
    """批量 upsert 订单。按 order_id 去重，新数据覆盖旧数据。"""
    if not orders:
        return
    with _lock:
        conn = _get_conn()
        try:
            conn.execute("BEGIN")
            cur = conn.cursor()
            cur.executemany("""
                INSERT INTO orders (order_id, code, name, market, trd_side, order_type,
                                    price, qty, filled_qty, dealt_avg_price, status,
                                    can_cancel, create_time, update_time, trd_env)
                VALUES (:order_id, :code, :name, :market, :trd_side, :order_type,
                        :price, :qty, :filled_qty, :dealt_avg_price, :status,
                        :can_cancel, :create_time, :update_time, :trd_env)
                ON CONFLICT(order_id) DO UPDATE SET
                    filled_qty=excluded.filled_qty,
                    dealt_avg_price=excluded.dealt_avg_price,
                    status=excluded.status,
                    can_cancel=excluded.can_cancel,
                    update_time=excluded.update_time
            """, [{
                "order_id": o["order_id"],
                "code": o.get("code", ""),
                "name": o.get("name", ""),
                "market": o.get("market", ""),
                "trd_side": o.get("trd_side", ""),
                "order_type": o.get("order_type", ""),
                "price": o.get("price", 0),
                "qty": o.get("qty", 0),
                "filled_qty": o.get("filled_qty", 0),
                "dealt_avg_price": o.get("dealt_avg_price", 0),
                "status": o.get("status", ""),
                "can_cancel": 1 if o.get("can_cancel") else 0,
                "create_time": o.get("create_time", ""),
                "update_time": o.get("update_time", ""),
                "trd_env": o.get("trd_env", ""),
            } for o in orders])
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def get_order_history(code: str = "", limit: int = 100) -> list[dict]:
    """查询历史订单。可按 code 过滤。"""
    with _lock:
        conn = _get_conn()
        cur = conn.cursor()
        if code:
            cur.execute(
                "SELECT * FROM orders WHERE code=? ORDER BY create_time DESC LIMIT ?",
                (code, limit))
        else:
            cur.execute(
                "SELECT * FROM orders ORDER BY create_time DESC LIMIT ?",
                (limit,))
        rows = cur.fetchall()
        conn.close()
    return [dict(r) for r in rows]


# 启动时自动初始化
init_db()
