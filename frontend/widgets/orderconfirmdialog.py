from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton
from PySide6.QtCore import Qt
from utils.styles import BG_SECONDARY, BG_TERTIARY, TEXT_SECONDARY, BUY_BTN, SELL_BTN, BLUE_BTN, COLOR_UP, COLOR_DOWN
from utils.formatters import format_num, format_int


class OrderConfirmDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("下单确认")
        self.setFixedSize(380, 280)
        self.setStyleSheet(
            f"QDialog {{ background:{BG_SECONDARY}; border:1px solid {BG_TERTIARY}; border-radius:12px; }}"
        )

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(24, 20, 24, 20)

        title = QLabel("确认下单")
        title.setStyleSheet("font-size:18px; font-weight:700;")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        self._side_lbl = QLabel()
        self._side_lbl.setAlignment(Qt.AlignCenter)
        self._side_lbl.setStyleSheet("font-size:16px; font-weight:700;")
        layout.addWidget(self._side_lbl)

        self._name_lbl = QLabel()
        self._name_lbl.setAlignment(Qt.AlignCenter)
        self._name_lbl.setStyleSheet(f"font-size:14px; color:{TEXT_SECONDARY};")
        layout.addWidget(self._name_lbl)

        self._price_lbl = QLabel()
        self._price_lbl.setStyleSheet("font-size:14px;")
        layout.addWidget(self._price_lbl)

        self._qty_lbl = QLabel()
        self._qty_lbl.setStyleSheet("font-size:14px;")
        layout.addWidget(self._qty_lbl)

        self._total_lbl = QLabel()
        self._total_lbl.setStyleSheet("font-size:16px; font-weight:700;")
        layout.addWidget(self._total_lbl)

        layout.addStretch()

        btn_layout = QHBoxLayout()
        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet(
            f"QPushButton {{ background:{BG_TERTIARY}; color:white; padding:10px; border-radius:8px; }}"
        )
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        self._confirm_btn = QPushButton("确认下单")
        self._confirm_btn.setStyleSheet(
            f"QPushButton {{ background:{BLUE_BTN}; color:white; padding:10px; border-radius:8px; font-weight:700; }}"
        )
        self._confirm_btn.clicked.connect(self.accept)
        btn_layout.addWidget(self._confirm_btn)
        layout.addLayout(btn_layout)

    def set_order_info(self, data: dict):
        is_buy = data.get("trd_side") == "BUY"
        self._side_lbl.setText("买入" if is_buy else "卖出")
        self._side_lbl.setStyleSheet(
            f"font-size:18px; font-weight:700; color:{COLOR_UP if is_buy else COLOR_DOWN};"
        )

        code = data.get("code", "")
        market = data.get("market", "")
        self._name_lbl.setText(f"{market}.{code}")

        price = float(data.get("price", 0))
        qty = int(data.get("qty", 0))
        is_market = data.get("order_type") == "MARKET"
        currency = "USD" if market == "US" else "HKD"

        self._price_lbl.setText(
            "价格: 市价" if is_market else f"价格: {format_num(price, 2)} {currency}"
        )
        self._qty_lbl.setText(f"数量: {format_int(qty)} 股")

        if not is_market:
            self._total_lbl.setText(f"总金额: {format_num(price * qty, 2)} {currency}")
        else:
            self._total_lbl.setText("总金额: 市价待定")

        self._confirm_btn.setStyleSheet(
            f"QPushButton {{ background:{BUY_BTN if is_buy else SELL_BTN}; color:white; "
            f"padding:10px; border-radius:8px; font-weight:700; }}"
        )
