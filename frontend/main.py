#!/usr/bin/env python3
"""Futu Trader — 基于富途 OpenAPI 的股票交易客户端。"""

import sys
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from mainwindow import MainWindow
from utils.styles import DARK_STYLE


def main():
    app = QApplication(sys.argv)
    # 全局暗色主题，所有子 Widget 自动继承
    app.setStyleSheet(DARK_STYLE)

    window = MainWindow()
    # Center on screen
    screen = app.primaryScreen()
    if screen:
        geo = screen.availableGeometry()
        window.move((geo.width() - window.width()) // 2,
                    (geo.height() - window.height()) // 2)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
