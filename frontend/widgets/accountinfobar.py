from PySide6.QtWidgets import QWidget, QHBoxLayout, QLabel
from utils.styles import BG_SECONDARY, TEXT_PRIMARY, TEXT_MUTED, YELLOW, COLOR_UP
from utils.formatters import format_num


class AccountInfoBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(36)
        self.setStyleSheet(f"background:{BG_SECONDARY}; border-top:1px solid #334155;")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(24)

        self._cash_lbl = self._make_label()
        self._mkt_val_lbl = self._make_label()
        self._total_lbl = self._make_label()
        self._power_lbl = self._make_label()
        self._env_lbl = self._make_label()

        layout.addWidget(self._cash_lbl)
        layout.addWidget(self._mkt_val_lbl)
        layout.addWidget(self._total_lbl)
        layout.addWidget(self._power_lbl)
        layout.addStretch()
        layout.addWidget(self._env_lbl)

    def _make_label(self):
        lbl = QLabel("--")
        lbl.setStyleSheet(f"color:{TEXT_PRIMARY}; font-size:12px; background:transparent;")
        return lbl

    def update_account(self, data: dict):
        currency = data.get("currency", "HKD")
        cash = float(data.get("cash", 0))
        mkt = float(data.get("market_value", 0))
        total = float(data.get("total_assets", 0))
        power = float(data.get("power", 0))
        env = data.get("trd_env", "SIMULATE")

        self._cash_lbl.setText(f"现金: {format_num(cash, 2)} {currency}")
        self._mkt_val_lbl.setText(f"市值: {format_num(mkt, 2)} {currency}")
        self._total_lbl.setText(f"总资产: {format_num(total, 2)} {currency}")
        self._power_lbl.setText(f"购买力: {format_num(power, 2)} {currency}")

        color = YELLOW if env == "SIMULATE" else COLOR_UP
        self._env_lbl.setText(f"交易环境: {env}")
        self._env_lbl.setStyleSheet(f"color:{color}; font-size:12px; font-weight:700; background:transparent;")
