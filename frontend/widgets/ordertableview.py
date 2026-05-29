from PySide6.QtWidgets import QTableView, QHeaderView, QAbstractItemView, QPushButton, QWidget, QHBoxLayout
from PySide6.QtCore import Qt, Signal, QAbstractTableModel, QModelIndex
from PySide6.QtGui import QColor
from utils.styles import BG_PRIMARY, BG_TERTIARY, COLOR_UP, COLOR_DOWN
from utils.formatters import format_num, format_int


class OrderTableModel(QAbstractTableModel):
    HEADERS = ["订单号", "代码", "名称", "方向", "类型", "价格", "数量", "成交", "均价", "状态", "操作"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._orders = []

    def set_orders(self, orders: list):
        self.beginResetModel()
        self._orders = orders
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return len(self._orders)

    def columnCount(self, parent=QModelIndex()):
        return len(self.HEADERS)

    def headerData(self, section, orientation, role):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return self.HEADERS[section]
        return None

    def data(self, index, role):
        if not index.isValid():
            return None
        o = self._orders[index.row()]
        col = index.column()

        if role == Qt.DisplayRole:
            if col == 0:
                return str(o.get("order_id", ""))
            if col == 1:
                return o.get("code", "")
            if col == 2:
                return o.get("name", "")
            if col == 3:
                side = str(o.get("trd_side", ""))
                return "卖出" if side.upper() == "SELL" else "买入"
            if col == 4:
                t = str(o.get("order_type", ""))
                return "市价" if t.upper() == "MARKET" else "限价"
            if col == 5:
                return format_num(float(o.get("price", 0)), 2)
            if col == 6:
                return format_int(int(o.get("qty", 0)))
            if col == 7:
                return f"{format_int(int(o.get('filled_qty', 0)))}"
            if col == 8:
                return format_num(float(o.get("dealt_avg_price", 0)), 2)
            if col == 9:
                return str(o.get("status", ""))

        if role == Qt.ForegroundRole:
            if col == 3:
                side = str(o.get("trd_side", ""))
                return QColor(COLOR_UP if side.upper() != "SELL" else COLOR_DOWN)
            if col == 5:
                return QColor(COLOR_UP)

        if role == Qt.TextAlignmentRole:
            if col >= 5:
                return Qt.AlignRight | Qt.AlignVCenter
            return Qt.AlignCenter

        return None

    def get_order(self, row: int) -> dict:
        if 0 <= row < len(self._orders):
            return self._orders[row]
        return {}


class OrderTableView(QWidget):
    cancelOrder = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._model = OrderTableModel()
        self._table = QTableView()
        self._table.setModel(self._model)
        self._table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._table.setAlternatingRowColors(True)
        self._table.setShowGrid(False)
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self._table.setColumnWidth(0, 80)
        self._table.setColumnWidth(1, 60)
        self._table.setColumnWidth(2, 80)
        self._table.setColumnWidth(3, 40)
        self._table.setColumnWidth(4, 40)
        self._table.setColumnWidth(5, 70)
        self._table.setColumnWidth(6, 70)
        self._table.setColumnWidth(7, 70)
        self._table.setColumnWidth(8, 70)
        self._table.setColumnWidth(9, 70)

        self._table.setStyleSheet(f"""
            QTableView {{
                background:{BG_PRIMARY};
                alternate-background-color:{BG_TERTIARY};
                border:1px solid {BG_TERTIARY};
                border-radius:6px;
                gridline-color:{BG_TERTIARY};
                selection-background-color:#1E40AF;
            }}
            QTableView::item {{ padding:4px 8px; }}
            QHeaderView::section {{
                background:{BG_TERTIARY};
                color:#94A3B8;
                padding:6px 8px;
                border:none;
                border-bottom:1px solid {BG_TERTIARY};
                font-weight:600;
                font-size:12px;
            }}
        """)

        layout.addWidget(self._table)

    def set_orders(self, orders: list):
        self._model.set_orders(orders)
