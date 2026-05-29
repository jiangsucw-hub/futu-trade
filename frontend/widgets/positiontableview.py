from PySide6.QtWidgets import QWidget, QVBoxLayout, QTableView, QHeaderView, QAbstractItemView
from PySide6.QtCore import Qt, Signal, QAbstractTableModel, QModelIndex
from PySide6.QtGui import QColor
from utils.styles import BG_PRIMARY, BG_TERTIARY, COLOR_UP, COLOR_DOWN, COLOR_FLAT
from utils.formatters import format_num, format_int


class PositionTableModel(QAbstractTableModel):
    HEADERS = ["代码", "名称", "市场", "持仓", "可卖", "成本价", "现价", "市值", "盈亏", "盈亏%"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._positions = []

    def set_positions(self, positions: list):
        self.beginResetModel()
        self._positions = positions
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return len(self._positions)

    def columnCount(self, parent=QModelIndex()):
        return len(self.HEADERS)

    def headerData(self, section, orientation, role):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return self.HEADERS[section]
        return None

    def data(self, index, role):
        if not index.isValid():
            return None
        p = self._positions[index.row()]
        col = index.column()

        if role == Qt.DisplayRole:
            if col == 0:
                return p.get("code", "")
            if col == 1:
                return p.get("name", "")
            if col == 2:
                return p.get("market", "")
            if col == 3:
                return format_int(int(p.get("qty", 0)))
            if col == 4:
                return format_int(int(p.get("can_sell_qty", 0)))
            if col == 5:
                return format_num(float(p.get("avg_cost", 0)), 2)
            if col == 6:
                return format_num(float(p.get("current_price", 0)), 2)
            if col == 7:
                return format_num(float(p.get("market_value", 0)), 2)
            if col == 8:
                return format_num(float(p.get("pl", 0)), 2)
            if col == 9:
                return f"{float(p.get('pl_ratio', 0)):.2f}%"

        if role == Qt.ForegroundRole:
            if col in (8, 9):
                pl = float(p.get("pl", 0))
                return QColor(COLOR_UP if pl > 0 else (COLOR_DOWN if pl < 0 else COLOR_FLAT))

        if role == Qt.TextAlignmentRole:
            if col >= 3:
                return Qt.AlignRight | Qt.AlignVCenter
            return Qt.AlignCenter

        return None

    def get_position(self, row: int) -> dict:
        if 0 <= row < len(self._positions):
            return self._positions[row]
        return {}


class PositionTableView(QWidget):
    positionDoubleClicked = Signal(str, str, str)  # code, market, name

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._model = PositionTableModel()
        self._table = QTableView()
        self._table.setModel(self._model)
        self._table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._table.setAlternatingRowColors(True)
        self._table.setShowGrid(False)
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.setColumnWidth(0, 70)
        self._table.setColumnWidth(1, 80)
        self._table.setColumnWidth(2, 40)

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

        self._table.doubleClicked.connect(self._on_double_click)
        layout.addWidget(self._table)

    def set_positions(self, positions: list):
        self._model.set_positions(positions)

    def _on_double_click(self, index):
        p = self._model.get_position(index.row())
        code = p.get("code", "")
        market = p.get("market", "")
        name = p.get("name", "")
        if code:
            self.positionDoubleClicked.emit(code, market, name)
