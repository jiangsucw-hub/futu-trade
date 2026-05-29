from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QTabWidget,
    QMessageBox, QStatusBar,
)
from PySide6.QtCore import Qt, QTimer
from network.apiclient import ApiClient
from widgets.topbar import TopBar
from widgets.quotepanel import QuotePanel
from widgets.orderform import OrderForm
from widgets.orderconfirmdialog import OrderConfirmDialog
from widgets.ordertableview import OrderTableView
from widgets.positiontableview import PositionTableView
from widgets.accountinfobar import AccountInfoBar


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Futu Trader")
        self._api = ApiClient("http://127.0.0.1:8767", self)
        self._code = ""
        self._market = ""
        self._full_code = ""
        self._name = ""
        self._build_ui()
        self._connect_signals()

        self._timer = QTimer(self)
        self._timer.setInterval(5000)       # 5 秒轮询，配合后端 2 秒行情缓存
        self._timer.timeout.connect(self._on_timer)
        self._timer.start()

        self._api.fetch_status()

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------

    def _build_ui(self):
        self.setMinimumSize(1200, 800)

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Top bar
        self._topbar = TopBar(self._api)
        main_layout.addWidget(self._topbar)

        # Splitter
        splitter = QSplitter(Qt.Horizontal)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(0)

        self._quote_panel = QuotePanel()
        left_layout.addWidget(self._quote_panel, 3)

        self._order_form = OrderForm(self._api)
        left_layout.addWidget(self._order_form, 2)

        splitter.addWidget(left)

        # Tabs
        self._tab_widget = QTabWidget()
        self._order_table = OrderTableView()
        self._position_table = PositionTableView()
        self._tab_widget.addTab(self._order_table, "今日订单")
        self._tab_widget.addTab(self._position_table, "持仓")
        splitter.addWidget(self._tab_widget)

        splitter.setStretchFactor(0, 5)
        splitter.setStretchFactor(1, 5)
        splitter.setSizes([600, 600])

        main_layout.addWidget(splitter, 1)

        # Footer
        self._account_bar = AccountInfoBar()
        main_layout.addWidget(self._account_bar)

        # Confirm dialog
        self._confirm_dialog = OrderConfirmDialog(self)
        self._confirm_dialog.setModal(True)

    # ------------------------------------------------------------------
    # Signals
    # ------------------------------------------------------------------

    def _connect_signals(self):
        # Stock selection
        self._topbar.stockSelected.connect(self._on_stock_selected)
        self._api.statusUpdated.connect(self._on_status)

        # Quote
        self._api.quoteUpdated.connect(self._quote_panel.update_quote)
        self._api.orderBookUpdated.connect(self._quote_panel.update_order_book)
        self._quote_panel.orderBookPriceClicked.connect(self._order_form.fill_price)

        # Order flow
        self._order_form.placeOrderRequested.connect(self._on_place_request)
        self._api.orderPlaced.connect(self._on_order_placed)

        # Lists
        self._api.ordersUpdated.connect(self._order_table.set_orders)
        self._api.positionsUpdated.connect(self._position_table.set_positions)
        self._api.accountUpdated.connect(self._account_bar.update_account)

        # Order table cancel
        self._order_table.cancelOrder.connect(self._on_cancel_order)
        self._api.orderModified.connect(lambda _: self._refresh_data())

        # Position double-click
        self._position_table.positionDoubleClicked.connect(self._on_position_dbl)

        # Errors
        self._api.errorOccurred.connect(self._on_api_error)

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    def _on_stock_selected(self, code: str, market: str, full_code: str, name: str):
        self._code = code
        self._market = market
        self._full_code = full_code
        self._name = name

        self._quote_panel.clear()
        self._order_form.set_stock(code, market, name)
        self._order_form.setEnabled(True)
        self._refresh_data()

    def _on_place_request(self, data: dict):
        self._confirm_dialog.set_order_info(data)
        if self._confirm_dialog.exec() == QMessageBox.Accepted:
            self._api.place_order(data)

    def _on_order_placed(self, result: dict):
        order_id = result.get("order_id", "")
        status = result.get("status", "")
        QMessageBox.information(self, "下单成功", f"订单号: {order_id}\n状态: {status}")
        self._refresh_data()

    def _on_cancel_order(self, order_id: str):
        ret = QMessageBox.question(self, "确认撤单", f"确定要撤销订单 {order_id} 吗？")
        if ret == QMessageBox.Yes:
            self._api.modify_order({"action": "CANCEL", "order_id": order_id})

    def _on_position_dbl(self, code: str, market: str, name: str):
        self._on_stock_selected(code, market, f"{market}.{code}", name)

    def _on_status(self, status: dict):
        connected = status.get("futu_connected", False)
        env = status.get("trd_env", "SIMULATE")
        self._topbar.on_status_updated(connected, env)

    def _on_timer(self):
        self._refresh_data()

    def _on_api_error(self, api: str, error: str):
        if api == "buyable":
            return
        self.statusBar().showMessage(f"错误 [{api}]: {error}", 5000)

    # ------------------------------------------------------------------
    # Data
    # ------------------------------------------------------------------

    def _refresh_data(self):
        if self._code:
            self._api.fetch_quote(self._code, self._market)
            self._api.fetch_order_book(self._code, self._market)
        self._api.fetch_orders()
        self._api.fetch_positions()
        self._api.fetch_account()
