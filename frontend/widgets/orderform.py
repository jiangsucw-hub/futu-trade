from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QComboBox,
    QDoubleSpinBox, QSpinBox, QLabel, QMessageBox,
)
from PySide6.QtCore import Signal
from network.apiclient import ApiClient
from utils.styles import (
    BG_TERTIARY, TEXT_SECONDARY, TEXT_MUTED, BUY_BTN, SELL_BTN, YELLOW, COLOR_UP,
)
from utils.formatters import format_num, format_int


def _place_btn_style(bg: str) -> str:
    return (
        f"QPushButton {{ background:{bg}; color:white; font-size:18px; padding:12px; "
        f"border-radius:10px; font-weight:700; }} QPushButton:disabled {{ opacity:0.4; }}"
    )


class OrderForm(QWidget):
    placeOrderRequested = Signal(dict)

    def __init__(self, api: ApiClient, parent=None):
        super().__init__(parent)
        self._api = api
        self._is_buy = True
        self._code = ""
        self._market = ""
        self._name = ""
        self._lot_size = 1
        self._max_buy_qty = 0
        self._max_sell_qty = 0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 8, 16, 8)
        layout.setSpacing(6)

        # Buy/Sell toggle
        toggle = QHBoxLayout()
        self._buy_btn = QPushButton("买入")
        self._buy_btn.setCheckable(True)
        self._buy_btn.setChecked(True)
        self._buy_btn.setStyleSheet(
            f"QPushButton {{ background:{BUY_BTN}; color:white; font-size:15px; padding:6px; "
            f"border-radius:8px; }} QPushButton:checked {{ border:2px solid white; }}"
        )
        self._buy_btn.clicked.connect(self._on_buy)

        self._sell_btn = QPushButton("卖出")
        self._sell_btn.setCheckable(True)
        self._sell_btn.setStyleSheet(
            f"QPushButton {{ background:{SELL_BTN}; color:white; font-size:15px; padding:6px; "
            f"border-radius:8px; }} QPushButton:checked {{ border:2px solid white; }}"
        )
        self._sell_btn.clicked.connect(self._on_sell)

        toggle.addWidget(self._buy_btn)
        toggle.addWidget(self._sell_btn)
        layout.addLayout(toggle)

        # Order type
        type_layout = QHBoxLayout()
        type_layout.addWidget(QLabel("类型"))
        self._type_combo = QComboBox()
        self._type_combo.addItem("限价单", "NORMAL")
        self._type_combo.addItem("市价单", "MARKET")
        type_layout.addWidget(self._type_combo, 1)
        layout.addLayout(type_layout)

        # Price
        price_layout = QHBoxLayout()
        price_layout.addWidget(QLabel("价格"))
        self._price_input = QDoubleSpinBox()
        self._price_input.setDecimals(2)
        self._price_input.setRange(0.01, 999999.99)
        self._price_input.setValue(0)
        self._price_input.setSingleStep(0.01)
        self._price_input.setMinimumWidth(120)
        price_layout.addWidget(self._price_input, 1)
        self._step_lbl = QLabel()
        self._step_lbl.setStyleSheet(f"color:{TEXT_MUTED}; font-size:11px;")
        price_layout.addWidget(self._step_lbl)
        layout.addLayout(price_layout)

        # Qty
        qty_layout = QHBoxLayout()
        qty_layout.addWidget(QLabel("数量"))
        self._qty_input = QSpinBox()
        self._qty_input.setRange(1, 99999999)
        self._qty_input.setValue(0)
        self._qty_input.setSingleStep(100)
        self._qty_input.setMinimumWidth(120)
        qty_layout.addWidget(self._qty_input, 1)
        layout.addLayout(qty_layout)

        # Total
        self._total_lbl = QLabel("总金额: --")
        self._total_lbl.setStyleSheet("font-size:16px; font-weight:700; padding:8px 0;")
        layout.addWidget(self._total_lbl)

        # Max buyable
        self._max_buyable_lbl = QLabel()
        self._max_buyable_lbl.setStyleSheet(f"color:{TEXT_SECONDARY}; font-size:12px;")
        layout.addWidget(self._max_buyable_lbl)

        # Environment
        env_layout = QHBoxLayout()
        self._env_lbl = QLabel("SIMULATE")
        self._env_lbl.setStyleSheet(f"color:{YELLOW}; font-size:12px; font-weight:700;")
        env_layout.addWidget(self._env_lbl)
        env_layout.addStretch()
        self._env_btn = QPushButton("切换")
        self._env_btn.setFixedWidth(60)
        self._env_btn.setStyleSheet(
            f"QPushButton{{font-size:11px; padding:4px 10px; background:{BG_TERTIARY}; color:white;}}"
        )
        self._env_btn.clicked.connect(self._toggle_env)
        env_layout.addWidget(self._env_btn)
        layout.addLayout(env_layout)

        # Place button
        self._place_btn = QPushButton("下单")
        self._place_btn.setStyleSheet(_place_btn_style(BUY_BTN))
        self._place_btn.setMinimumHeight(38)
        self._place_btn.clicked.connect(self._on_place)
        layout.addWidget(self._place_btn)

        layout.addStretch()

        # Connections
        self._price_input.valueChanged.connect(self._on_price_changed)
        self._qty_input.valueChanged.connect(self._on_qty_changed)
        self._type_combo.currentIndexChanged.connect(self._on_type_changed)
        self._api.buyableUpdated.connect(self._on_buyable_updated)
        self._api.trdEnvChanged.connect(self._on_env_changed)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def set_stock(self, code: str, market: str, name: str):
        self._code = code
        self._market = market
        self._name = name

        if market == "US":
            self._price_input.setDecimals(3)
            self._price_input.setSingleStep(0.001)
        else:
            self._price_input.setDecimals(2)
            self._price_input.setSingleStep(0.01)

        self._lot_size = 1 if market == "US" else 100
        self._qty_input.setSingleStep(1)
        self._qty_input.setValue(0)
        self._price_input.setValue(0)
        self._place_btn.setEnabled(True)
        self._request_buyable()
        self._update_total()

    def fill_price(self, price: float, is_bid: bool):
        """双击盘口价格时填充到下单表单。

        双击买价 → 准备卖出（以买方价格成交），
        双击卖价 → 准备买入（以卖方价格成交）。
        """
        self._price_input.setValue(price)
        if is_bid:
            self._on_sell()
        else:
            self._on_buy()
        if self._qty_input.value() == 0 and self._lot_size > 0:
            self._qty_input.setValue(self._lot_size)

    def reset(self):
        self._price_input.setValue(0)
        self._qty_input.setValue(0)
        self._total_lbl.setText("总金额: --")
        self._max_buyable_lbl.clear()
        self._place_btn.setEnabled(False)

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    def _on_buy(self):
        self._is_buy = True
        self._buy_btn.setChecked(True)
        self._sell_btn.setChecked(False)
        self._place_btn.setText("买入下单")
        self._place_btn.setStyleSheet(_place_btn_style(BUY_BTN))
        self._request_buyable()

    def _on_sell(self):
        self._is_buy = False
        self._buy_btn.setChecked(False)
        self._sell_btn.setChecked(True)
        self._place_btn.setText("卖出下单")
        self._place_btn.setStyleSheet(_place_btn_style(SELL_BTN))
        self._request_buyable()

    def _on_type_changed(self):
        is_market = self._type_combo.currentData() == "MARKET"
        self._price_input.setEnabled(not is_market)
        self._update_total()

    def _on_price_changed(self):
        self._request_buyable()
        self._update_total()

    def _on_qty_changed(self):
        self._update_total()

    def _update_total(self):
        price = self._price_input.value()
        qty = self._qty_input.value()
        if price > 0 and qty > 0:
            currency = "USD" if self._market == "US" else "HKD"
            self._total_lbl.setText(f"总金额: {format_num(price * qty, 2)} {currency}")
        else:
            self._total_lbl.setText("总金额: --")

    def _request_buyable(self):
        if not self._code:
            return
        price = self._price_input.value()
        if price <= 0:
            price = 1.0
        self._api.fetch_buyable(self._code, self._market, price)

    def _on_buyable_updated(self, data: dict):
        self._lot_size = data.get("lot_size", 1)
        self._max_buy_qty = data.get("max_buy_qty", 0)
        self._max_sell_qty = data.get("max_sell_qty", 0)

        self._qty_input.setSingleStep(self._lot_size)
        if self._qty_input.value() == 0:
            self._qty_input.setValue(self._lot_size)

        if self._lot_size > 1:
            self._step_lbl.setText(f"每手 {self._lot_size} 股")
        else:
            self._step_lbl.clear()

        self._max_buyable_lbl.setText(
            f"可买: {format_int(self._max_buy_qty)}    可卖: {format_int(self._max_sell_qty)}"
        )

    def _on_env_changed(self, env: str):
        self._env_lbl.setText(env)
        color = YELLOW if env == "SIMULATE" else COLOR_UP
        self._env_lbl.setStyleSheet(f"color:{color}; font-size:12px; font-weight:700;")

    def _toggle_env(self):
        new_env = "REAL" if self._env_lbl.text() == "SIMULATE" else "SIMULATE"
        self._api.set_trd_env(new_env)

    def _on_place(self):
        price = self._price_input.value()
        qty = self._qty_input.value()
        if price <= 0 or qty <= 0:
            QMessageBox.warning(self, "参数错误", "请输入有效的价格和数量")
            return

        is_market = self._type_combo.currentData() == "MARKET"
        if is_market:
            price = 0

        data = {
            "code": self._code,
            "market": self._market,
            "price": price,
            "qty": qty,
            "trd_side": "BUY" if self._is_buy else "SELL",
            "order_type": self._type_combo.currentData(),
        }
        self.placeOrderRequested.emit(data)
