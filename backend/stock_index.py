# -*- coding: utf-8 -*-
"""股票搜索索引 — 支持代码/中文名/拼音模糊匹配。从 Futu API 拉取代码列表，从 Sina 补充中文名。"""

import concurrent.futures
import json
import os
import re
import threading
import time
import urllib.request

CACHE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stock_index_cache.json")
CACHE_MAX_AGE_SEC = 7 * 86400  # 缓存 7 天后过期

_pinyin_available = False
try:
    from pypinyin import lazy_pinyin, Style
    _pinyin_available = True
except ImportError:
    pass

_index: list[dict] = []
_ready = False
_lock = threading.Lock()
_build_thread = None

SINA_BATCH_SIZE = 100
SINA_HK_URL = "https://hq.sinajs.cn/list="
SINA_HEADERS = {"Referer": "https://finance.sina.com.cn", "User-Agent": "Mozilla/5.0"}


def _has_chinese(s: str) -> bool:
    return any('一' <= c <= '鿿' or '㐀' <= c <= '䶿' for c in s)


def _to_pinyin(name: str) -> tuple[str, str]:
    """返回 (full, abbr) 拼音。"""
    if not _pinyin_available or not _has_chinese(name):
        return "", ""
    full = "".join(lazy_pinyin(name, style=Style.NORMAL)).lower()
    abbr = "".join(lazy_pinyin(name, style=Style.FIRST_LETTER)).lower()
    return full, abbr


def _fetch_sina_batch(prefix: str, codes: list[str]) -> dict[str, str]:
    """Fetch a single batch of Sina names. Returns {code: chinese_name}."""
    result: dict[str, str] = {}
    symbols = ",".join(f"{prefix}{code}" for code in codes)
    try:
        req = urllib.request.Request(SINA_HK_URL + symbols, headers=SINA_HEADERS)
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read()
        text = raw.decode("gbk", errors="replace")
        for code in codes:
            pattern = rf'{re.escape(prefix)}{re.escape(code)}="([^"]*)"'
            m = re.search(pattern, text)
            if m:
                fields = m.group(1).split(",")
                if prefix in ("hk",):
                    # HK: 英文名,中文名,...
                    if len(fields) >= 2 and _has_chinese(fields[1]):
                        result[code] = fields[1]
                elif prefix in ("usr_",):
                    # US: 中文名,...
                    if len(fields) >= 1 and _has_chinese(fields[0]):
                        result[code] = fields[0]
                else:
                    # A 股: 中文名,open,prev_close,...
                    if len(fields) >= 1 and _has_chinese(fields[0]):
                        result[code] = fields[0]
    except Exception:
        pass
    return result


def _fetch_sina_names(prefix: str, codes: list[str]) -> dict[str, str]:
    """从 Sina 批量获取中文名 (并发请求)。"""
    if not codes:
        return {}
    result: dict[str, str] = {}
    batches = [codes[i:i + SINA_BATCH_SIZE] for i in range(0, len(codes), SINA_BATCH_SIZE)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        futures = {executor.submit(_fetch_sina_batch, prefix, b): b for b in batches}
        for future in concurrent.futures.as_completed(futures):
            try:
                result.update(future.result())
            except Exception:
                pass
    return result


def _build_from_futu():
    """从 Futu API 拉取 HK + US 全量股票，从 Sina 补充中文名，构建索引。"""
    stocks = []
    try:
        from futu import OpenQuoteContext, Market, SecurityType, RET_OK
    except ImportError:
        print("[stock_index] futu-api 未安装", flush=True)
        return stocks

    try:
        ctx = OpenQuoteContext(host="127.0.0.1", port=11111)
    except Exception:
        print("[stock_index] 无法连接 FutuOpenD", flush=True)
        return stocks

    MARKET_SINA = {"HK": "hk", "US": "usr_", "SH": "sh", "SZ": "sz"}

    try:
        for market_enum, mkt_str in [(Market.HK, "HK"), (Market.US, "US"),
                                       (Market.SH, "SH"), (Market.SZ, "SZ")]:
            market_stocks: list[dict] = []
            # 拉取正股 + ETF(港股美股) / 仅正股(A股)
            sec_types = [(SecurityType.STOCK, "正股")]
            if mkt_str in ("HK", "US"):
                sec_types.append((SecurityType.ETF, "ETF"))
            for sec_type, sec_label in sec_types:
                ret, df = ctx.get_stock_basicinfo(market_enum, sec_type)
                if ret != RET_OK:
                    print(f"[stock_index] {mkt_str} {sec_label} 拉取失败: {df}", flush=True)
                    continue

                for _, row in df.iterrows():
                    code = str(row.get("code", ""))
                    if "." in code:
                        code = code.split(".", 1)[1]
                    name_en = str(row.get("name", ""))
                    market_stocks.append({"code": code, "name_en": name_en})

            # 去重
            seen = set()
            temp = []
            for item in market_stocks:
                if item["code"] not in seen:
                    seen.add(item["code"])
                    temp.append(item)

            codes_for_sina = [item["code"] for item in temp]

            # 批量获取中文名
            print(f"[stock_index] 正在获取 {mkt_str} 中文名 ({len(codes_for_sina)} 只)...", flush=True)
            sina_prefix = MARKET_SINA[mkt_str]
            cn_names = _fetch_sina_names(sina_prefix, codes_for_sina)

            for item in temp:
                code = item["code"]
                name_en = item["name_en"]
                name_cn = cn_names.get(code, "")
                display_name = name_cn if name_cn else name_en
                py_full, py_abbr = _to_pinyin(display_name)
                if not py_full and name_en != display_name:
                    py_full, py_abbr = _to_pinyin(name_en)

                stocks.append({
                    "code": code,
                    "market": mkt_str,
                    "full_code": f"{mkt_str}.{code}",
                    "name": display_name,
                    "name_en": name_en,
                    "pinyin_full": py_full,
                    "pinyin_abbr": py_abbr,
                })

            cn_count = sum(1 for s in stocks if s["market"] == mkt_str and s["name"] != s.get("name_en", ""))
            print(f"[stock_index] {mkt_str} 加载 {len([s for s in stocks if s['market']==mkt_str])} 只 (含中文名 {cn_count})", flush=True)
    finally:
        ctx.close()

    return stocks


def _score_match(stock: dict, q: str) -> int:
    """计算匹配分数，越高越相关。"""
    score = 0
    code_lower = stock["code"].lower()
    name_lower = stock["name"].lower()
    full_code_lower = stock["full_code"].lower()
    name_en_lower = stock.get("name_en", "").lower()
    py_full = stock.get("pinyin_full", "")
    py_abbr = stock.get("pinyin_abbr", "")

    if full_code_lower == q:
        score += 3000
    if code_lower == q:
        score += 2500
    if code_lower.startswith(q):
        score += 1500
    if q in code_lower:
        score += 800

    if name_lower == q:
        score += 2000
    if name_lower.startswith(q):
        score += 1000
    if q in name_lower:
        score += 600

    # 英文名也参与匹配
    if name_en_lower and name_en_lower != name_lower:
        if name_en_lower == q:
            score += 1800
        if name_en_lower.startswith(q):
            score += 800
        if q in name_en_lower:
            score += 400

    if py_full:
        if py_full == q:
            score += 1800
        if py_full.startswith(q):
            score += 900
        if q in py_full:
            score += 400
    if py_abbr:
        if py_abbr == q:
            score += 3400
        if py_abbr.startswith(q):
            score += 1200
        if q in py_abbr:
            score += 400

    return score


def search_stocks(query: str, max_results: int = 10) -> list[dict]:
    """模糊搜索股票。支持代码/中文名/英文名/拼音。"""
    q = query.strip().lower()
    if not q:
        return []

    with _lock:
        if not _ready:
            return []
        index_snapshot = list(_index)

    scored = []
    for s in index_snapshot:
        sc = _score_match(s, q)
        if sc > 0:
            scored.append((sc, s))

    scored.sort(key=lambda x: x[0], reverse=True)
    results = []
    for _, s in scored[:max_results]:
        results.append({
            "code": s["code"],
            "market": s["market"],
            "full_code": s["full_code"],
            "name": s["name"],
        })
    return results


def lookup_name(code: str, market: str) -> str:
    """根据代码和市场查找显示名称。"""
    full = f"{market.upper()}.{code}"
    with _lock:
        for s in _index:
            if s["full_code"] == full:
                return s["name"]
    return full


def _load_cache() -> list[dict] | None:
    if not os.path.exists(CACHE_FILE):
        return None
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            root = json.load(f)
        if isinstance(root, dict):
            data = root.get("stocks")
            saved_at = root.get("saved_at", 0)
        elif isinstance(root, list):
            data = root
            saved_at = os.path.getmtime(CACHE_FILE)
        else:
            return None
        if isinstance(data, list) and len(data) > 0:
            if time.time() - saved_at > CACHE_MAX_AGE_SEC:
                print("[stock_index] 缓存已过期，将重建", flush=True)
                return None
            return data
    except Exception:
        pass
    return None


def _save_cache(data: list[dict]):
    try:
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump({"saved_at": time.time(), "stocks": data}, f, ensure_ascii=False)
    except Exception:
        pass


def _build_async():
    global _index, _ready
    cached = _load_cache()
    if cached:
        has_cn = sum(1 for s in cached if _has_chinese(s.get("name", "")))
        print(f"[stock_index] 从缓存加载 {len(cached)} 只股票 (含中文名 {has_cn})", flush=True)
        with _lock:
            _index = cached
            _ready = True

    fresh = _build_from_futu()
    if fresh:
        has_cn = sum(1 for s in fresh if _has_chinese(s.get("name", "")))
        print(f"[stock_index] Futu+Sina 刷新 {len(fresh)} 只股票 (含中文名 {has_cn})", flush=True)
        _save_cache(fresh)
        with _lock:
            _index = fresh
            _ready = True
    elif not cached:
        print("[stock_index] 无缓存且 Futu 不可用，搜索功能不可用", flush=True)


def ensure_built():
    """确保索引已构建（后台线程）。"""
    global _build_thread
    with _lock:
        if _ready:
            return
        if _build_thread is not None:
            return
        _build_thread = threading.Thread(target=_build_async, daemon=True)
        _build_thread.start()
