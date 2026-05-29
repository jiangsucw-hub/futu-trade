from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QLineEdit, QLabel, QListWidget, QListWidgetItem,
)
from PySide6.QtCore import Qt, Signal, QTimer
from network.apiclient import ApiClient
from utils.styles import BG_SECONDARY, BG_TERTIARY, TEXT_PRIMARY, TEXT_MUTED, YELLOW, COLOR_UP


class TopBar(QWidget):
    stockSelected = Signal(str, str, str, str)  # code, market, fullCode, name

    def __init__(self, api: ApiClient, parent=None):
        super().__init__(parent)
        self._api = api
        self.setFixedHeight(52)
        self.setStyleSheet(f"background:{BG_SECONDARY}; border-bottom:1px solid {BG_TERTIARY};")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 8, 16, 8)
        layout.setSpacing(12)

        logo = QLabel("Futu Trader")
        logo.setStyleSheet(f"color:{TEXT_PRIMARY}; font-size:18px; font-weight:800; background:transparent;")
        layout.addWidget(logo)

        self._search = QLineEdit()
        self._search.setPlaceholderText("搜索股票代码或名称...")
        self._search.setStyleSheet(f"""
            QLineEdit {{
                background:{BG_TERTIARY}; border:1px solid {BG_TERTIARY}; border-radius:8px;
                color:{TEXT_PRIMARY}; padding:8px 14px; font-size:14px; max-width:320px;
            }}
            QLineEdit:focus {{ border-color:#2563EB; }}
        """)
        self._search.setClearButtonEnabled(True)
        layout.addWidget(self._search)

        self._env_label = QLabel("SIMULATE")
        self._env_label.setStyleSheet(
            f"color:{YELLOW}; font-size:12px; font-weight:700; background:transparent; padding:4px 8px;"
        )
        layout.addWidget(self._env_label)
        layout.addStretch()

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(300)
        self._debounce.timeout.connect(self._do_search)

        self._search.returnPressed.connect(self._do_search)
        self._search.textChanged.connect(self._on_text_changed)
        self._api.searchResults.connect(self._on_search_results)

    # --- Dropdown (created lazily as child of main window) ---

    def _dropdown(self):
        if not hasattr(self, '_dd'):
            top = self.window()
            self._dd = QListWidget(top)
            self._dd.setStyleSheet(f"""
                QListWidget {{
                    background:{BG_TERTIARY}; color:{TEXT_PRIMARY}; border:1px solid #475569;
                    font-size:13px; outline:none; border-radius:4px;
                }}
                QListWidget::item {{ padding:6px 12px; }}
                QListWidget::item:hover {{ background:#2563EB; }}
            """)
            self._dd.setMaximumHeight(200)
            self._dd.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            self._dd.hide()
            self._dd.itemClicked.connect(self._on_dd_click)
        return self._dd

    # ------------------------------------------------------------------

    def on_status_updated(self, connected: bool, env: str):
        self._env_label.setText(env)
        color = YELLOW if env == "SIMULATE" else COLOR_UP
        self._env_label.setStyleSheet(
            f"color:{color}; font-size:12px; font-weight:700; background:transparent; padding:4px 8px;"
        )

    def _do_search(self):
        q = self._search.text().strip()
        if len(q) >= 2:
            self._api.search_stock(q)

    def _on_text_changed(self, text: str):
        if not text.strip():
            if hasattr(self, '_dd'):
                self._dd.hide()
            return
        self._debounce.start()

    def _on_search_results(self, results: list):
        dd = self._dropdown()
        if not results:
            dd.hide()
            return

        self._results = {}
        dd.clear()
        for r in results:
            code = r.get("code", "")
            mkt = r.get("market", "")
            name = r.get("name", "")
            label = f"{mkt}.{code}  {name}"
            item = QListWidgetItem(label)
            dd.addItem(item)
            self._results[label] = (code, mkt, name)

        # Position below search input (in window coordinates)
        pos = self._search.mapTo(self.window(), self._search.pos())
        dd.setFixedWidth(self._search.width())
        dd.move(pos.x(), pos.y() + self._search.height() + 1)
        dd.raise_()
        dd.show()

    def _on_dd_click(self, item: QListWidgetItem):
        text = item.text()
        code, market, name = self._results.get(text, (None, None, None))
        if code:
            self._search.setText(f"{market}.{code}  {name}")
            if hasattr(self, '_dd'):
                self._dd.hide()
            self.stockSelected.emit(code, market, f"{market}.{code}", name)
