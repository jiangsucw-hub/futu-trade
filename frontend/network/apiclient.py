from PySide6.QtCore import QObject, Signal, QUrl
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest, QNetworkReply
from PySide6.QtCore import QJsonDocument
import json


class ApiClient(QObject):
    searchResults = Signal(list)
    quoteUpdated = Signal(dict)
    orderBookUpdated = Signal(dict)
    orderPlaced = Signal(dict)
    orderModified = Signal(dict)
    ordersUpdated = Signal(list)
    positionsUpdated = Signal(list)
    accountUpdated = Signal(dict)
    buyableUpdated = Signal(dict)
    tradeUnlocked = Signal(bool, str)
    trdEnvChanged = Signal(str)
    statusUpdated = Signal(dict)
    errorOccurred = Signal(str, str)

    def __init__(self, base_url: str = "http://127.0.0.1:8767", parent=None):
        super().__init__(parent)
        self._base = base_url
        self._mgr = QNetworkAccessManager(self)
        self._orders_reply = None
        self._positions_reply = None

    # --- HTTP helpers ---

    def _do_get(self, path: str, callback, prev_reply_holder: list = None):
        """GET request，支持自动取消上一次未完成请求避免积压。

        用单元素 list 包装 QNetworkReply 实现 mutable 引用，
        因为闭包内赋值非列表变量只在闭包作用域内可见。
        """
        if prev_reply_holder is not None and prev_reply_holder[0] is not None:
            try:
                prev_reply_holder[0].abort()
            except RuntimeError:
                pass  # 底层 reply 已被 Qt 回收
            prev_reply_holder[0] = None
        url = QUrl(self._base + path)
        req = QNetworkRequest(url)
        req.setRawHeader(b"Accept", b"application/json")
        reply = self._mgr.get(req)
        if prev_reply_holder is not None:
            prev_reply_holder[0] = reply

        def on_finished():
            if prev_reply_holder is not None:
                prev_reply_holder[0] = None
            self._handle_reply(reply, callback)
        reply.finished.connect(on_finished)

    def _do_post(self, path: str, body: dict, callback):
        url = QUrl(self._base + path)
        req = QNetworkRequest(url)
        req.setHeader(QNetworkRequest.ContentTypeHeader, "application/json")
        req.setRawHeader(b"Accept", b"application/json")
        data = QJsonDocument(json.dumps(body, ensure_ascii=False).encode()).toJson(
            QJsonDocument.Compact
        )
        reply = self._mgr.post(req, data)
        reply.finished.connect(lambda: self._handle_reply(reply, callback))

    def _handle_reply(self, reply: QNetworkReply, callback):
        reply.deleteLater()
        if reply.error() != QNetworkReply.NoError:
            callback({"error": reply.errorString()})
            return
        body = bytes(reply.readAll())
        obj = json.loads(body) if body else {}
        if not obj:
            callback({"error": "Empty response"})
            return
        callback(obj)

    def _handle_error(self, api_name: str, resp: dict):
        err = resp.get("error", "Unknown error")
        self.errorOccurred.emit(api_name, err)

    # --- Search ---

    def search_stock(self, query: str):
        from PySide6.QtCore import QUrl
        path = f"/api/search?q={QUrl.toPercentEncoding(query).data().decode()}"
        self._do_get(path, lambda r: (
            self.searchResults.emit(r["results"]) if r.get("ok") else self._handle_error("search", r)
        ))

    # --- Quote ---

    def fetch_quote(self, code: str, market: str):
        self._do_get(f"/api/quote?code={code}&market={market}", lambda r: (
            self.quoteUpdated.emit(r["quote"]) if r.get("ok") else None
        ))

    def fetch_order_book(self, code: str, market: str):
        self._do_get(f"/api/orderbook?code={code}&market={market}", lambda r: (
            self.orderBookUpdated.emit(r["order_book"]) if r.get("ok") else None
        ))

    # --- Trade ---

    def place_order(self, data: dict):
        self._do_post("/api/trade/place", data, lambda r: (
            self.orderPlaced.emit(r) if r.get("ok") else self._handle_error("placeOrder", r)
        ))

    def modify_order(self, data: dict):
        self._do_post("/api/trade/modify", data, lambda r: (
            self.orderModified.emit(r) if r.get("ok") else self._handle_error("modifyOrder", r)
        ))

    def fetch_orders(self):
        if not hasattr(self, '_orders_holder'):
            self._orders_holder = [None]
        self._do_get("/api/trade/orders", lambda r: (
            self.ordersUpdated.emit(r["orders"]) if r.get("ok") else self._handle_error("orders", r)
        ), self._orders_holder)

    def fetch_positions(self):
        if not hasattr(self, '_positions_holder'):
            self._positions_holder = [None]
        self._do_get("/api/trade/positions", lambda r: (
            self.positionsUpdated.emit(r["positions"]) if r.get("ok") else self._handle_error("positions", r)
        ), self._positions_holder)

    def fetch_account(self):
        self._do_get("/api/trade/account", lambda r: (
            self.accountUpdated.emit(r["account"]) if r.get("ok") else self._handle_error("account", r)
        ))

    def fetch_buyable(self, code: str, market: str, price: float):
        path = f"/api/trade/buyable?code={code}&market={market}&price={price:.2f}"
        self._do_get(path, lambda r: (
            self.buyableUpdated.emit({
                "max_buy_qty": r.get("max_buy_qty"),
                "max_sell_qty": r.get("max_sell_qty"),
                "lot_size": r.get("lot_size"),
            }) if r.get("ok") else None
        ))

    def unlock_trade(self, password: str):
        self._do_post("/api/trade/unlock", {"password": password}, lambda r: (
            self.tradeUnlocked.emit(r.get("ok", False), r.get("msg", r.get("error", "")))
        ))

    def set_trd_env(self, env: str):
        self._do_post("/api/trade/env", {"env": env}, lambda r: (
            self.trdEnvChanged.emit(r["trd_env"]) if r.get("ok") else self._handle_error("setTrdEnv", r)
        ))

    def fetch_status(self):
        self._do_get("/api/status", lambda r: (
            self.statusUpdated.emit(r) if r.get("ok") else None
        ))
