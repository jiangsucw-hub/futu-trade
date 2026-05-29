# Background
BG_PRIMARY = "#0F172A"
BG_SECONDARY = "#1E293B"
BG_TERTIARY = "#334155"

# Text
TEXT_PRIMARY = "#F1F5F9"
TEXT_SECONDARY = "#94A3B8"
TEXT_MUTED = "#64748B"

# 涨跌色：红涨绿跌（中国大陆/港股市场惯例，与美股绿涨红跌相反）
COLOR_UP = "#F87171"
COLOR_DOWN = "#4ADE80"
COLOR_FLAT = "#F1F5F9"

# 按钮色：买入=红(看涨)，卖出=绿(看跌)
BUY_BTN = "#EF4444"
SELL_BTN = "#22C55E"
BLUE_BTN = "#2563EB"
YELLOW = "#FACC15"

DARK_STYLE = f"""
QWidget {{
    background: {BG_PRIMARY};
    color: {TEXT_PRIMARY};
    font-family: "Microsoft YaHei", "PingFang SC", sans-serif;
    font-size: 13px;
}}
QLineEdit {{
    padding: 8px 12px;
    background: {BG_SECONDARY};
    border: 1px solid {BG_TERTIARY};
    border-radius: 6px;
    color: {TEXT_PRIMARY};
    font-size: 14px;
}}
QLineEdit:focus {{ border-color: {BLUE_BTN}; }}
QComboBox {{
    padding: 6px 10px;
    background: {BG_SECONDARY};
    border: 1px solid {BG_TERTIARY};
    border-radius: 6px;
    color: {TEXT_PRIMARY};
    min-height: 24px;
}}
QComboBox::drop-down {{
    border: none;
    subcontrol-origin: padding;
    subcontrol-position: right center;
    width: 20px;
}}
QComboBox QAbstractItemView {{
    background: {BG_SECONDARY};
    color: {TEXT_PRIMARY};
    selection-background-color: {BLUE_BTN};
    border: 1px solid {BG_TERTIARY};
    outline: none;
}}
QPushButton {{
    padding: 8px 20px;
    border-radius: 6px;
    font-size: 14px;
    font-weight: 600;
    border: none;
    min-height: 20px;
}}
QPushButton:hover {{ opacity: 0.85; }}
QPushButton:disabled {{ opacity: 0.4; }}
QTableView {{
    background: {BG_PRIMARY};
    alternate-background-color: {BG_SECONDARY};
    border: 1px solid {BG_TERTIARY};
    border-radius: 6px;
    gridline-color: {BG_TERTIARY};
    selection-background-color: #1E40AF;
}}
QTableView::item {{ padding: 4px 8px; }}
QHeaderView::section {{
    background: {BG_SECONDARY};
    color: {TEXT_SECONDARY};
    padding: 6px 8px;
    border: none;
    border-bottom: 1px solid {BG_TERTIARY};
    font-weight: 600;
    font-size: 12px;
}}
QTabWidget::pane {{
    background: {BG_PRIMARY};
    border: 1px solid {BG_TERTIARY};
    border-radius: 6px;
}}
QTabBar::tab {{
    background: {BG_SECONDARY};
    color: {TEXT_SECONDARY};
    padding: 6px 16px;
    border: 1px solid {BG_TERTIARY};
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    margin-right: 2px;
}}
QTabBar::tab:selected {{
    background: {BG_PRIMARY};
    color: {TEXT_PRIMARY};
}}
QDoubleSpinBox, QSpinBox {{
    padding: 8px 12px;
    background: {BG_SECONDARY};
    border: 1px solid {BG_TERTIARY};
    border-radius: 6px;
    color: {TEXT_PRIMARY};
    font-size: 16px;
    font-weight: 700;
}}
QScrollBar:vertical {{
    background: {BG_PRIMARY};
    width: 6px;
    border-radius: 3px;
}}
QScrollBar::handle:vertical {{
    background: {BG_TERTIARY};
    border-radius: 3px;
    min-height: 30px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{
    background: {BG_PRIMARY};
    height: 6px;
    border-radius: 3px;
}}
QScrollBar::handle:horizontal {{
    background: {BG_TERTIARY};
    border-radius: 3px;
    min-width: 30px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QLabel {{ color: {TEXT_PRIMARY}; }}
QGroupBox {{
    border: 1px solid {BG_TERTIARY};
    border-radius: 8px;
    margin-top: 8px;
    padding-top: 16px;
    color: {TEXT_SECONDARY};
    font-weight: 600;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
}}
QDialog {{
    background: {BG_SECONDARY};
    border: 1px solid {BG_TERTIARY};
    border-radius: 10px;
}}
"""
