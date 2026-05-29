from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QFrame,
    QScrollArea, QSizePolicy,
)
from PySide6.QtCore import Qt, Signal, QEvent
from utils.styles import (
    BG_PRIMARY, BG_TERTIARY, TEXT_PRIMARY, TEXT_SECONDARY, TEXT_MUTED,
    COLOR_UP, COLOR_DOWN, COLOR_FLAT,
)
from utils.formatters import format_num, format_int, format_change, format_volume, format_turnover


class QuotePanel(QWidget):
    orderBookPriceClicked = Signal(float, bool)  # price, isBid

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ask_prices = [0] * 5
        self._bid_prices = [0] * 5
        self._asks = []
        self._bids = []
        self._setup_ui()

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------

    def _label(self, text="--", style=""):
        lbl = QLabel(text)
        if style:
            lbl.setStyleSheet(style)
        return lbl

    def _hline(self):
        f = QFrame()
        f.setFrameShape(QFrame.HLine)
        f.setStyleSheet(f"background:{BG_TERTIARY}; max-height:1px;")
        return f

    def _build_row(self, grid: QGridLayout, row: int, is_bid: bool, level: int):
        color = COLOR_UP if is_bid else COLOR_DOWN
        label = f"买{level + 1}" if is_bid else f"卖{level + 1}"

        # level label
        lbl_lvl = self._label(label, f"font-size:12px; color:{color};")
        lbl_lvl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        grid.addWidget(lbl_lvl, row, 0)

        # price
        price = self._label("--", f"font-size:14px; font-weight:700; color:{color};")
        price.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        price.setCursor(Qt.PointingHandCursor)
        price.setProperty("obLevel", level)
        price.setProperty("obIsBid", is_bid)
        price.installEventFilter(self)
        grid.addWidget(price, row, 1)

        # quantity with bar
        container = QWidget()
        container.setMinimumHeight(22)
        cbg = QHBoxLayout(container)
        cbg.setContentsMargins(0, 1, 2, 1)
        cbg.setSpacing(0)

        bar = QFrame()
        bar.setStyleSheet(f"background:{color}; border-radius:2px;")
        bar.setFixedHeight(18)
        bar.setMinimumWidth(0)

        qty = self._label("--", f"font-size:13px; color:{color}; background:transparent;")
        qty.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        inner = QWidget()
        il = QHBoxLayout(inner)
        il.setContentsMargins(0, 0, 0, 0)
        il.setSpacing(0)
        il.addWidget(bar)
        il.addWidget(qty)
        cbg.addWidget(inner)
        grid.addWidget(container, row, 2)

        return {"price": price, "qty": qty, "bar": bar}

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------

    def _setup_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet(
            f"QScrollArea {{ background:{BG_PRIMARY}; border:none; }} "
            f"QScrollArea > QWidget > QWidget {{ background:{BG_PRIMARY}; }}"
        )

        content = QWidget()
        content.setObjectName("quoteContent")
        content.setStyleSheet(f"#quoteContent {{ background:{BG_PRIMARY}; }}")

        lay = QVBoxLayout(content)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(6)

        # Status
        self._status_lbl = self._label("--", f"color:{TEXT_SECONDARY}; font-size:12px;")
        lay.addWidget(self._status_lbl)

        # Last price
        self._last_price_lbl = self._label("--", "font-size:32px; font-weight:800;")
        self._last_price_lbl.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        lay.addWidget(self._last_price_lbl)

        # Change
        self._change_lbl = self._label("--", "font-size:16px; font-weight:600;")
        lay.addWidget(self._change_lbl)

        lay.addWidget(self._hline())

        # OHLC grid
        grid = QGridLayout()
        grid.setSpacing(4)

        def _add_ohlc(r, c, title):
            grid.addWidget(self._label(title, f"color:{TEXT_MUTED}; font-size:12px;"), r, c)
            out = self._label("--", "font-size:14px; font-weight:600;")
            grid.addWidget(out, r, c + 1)
            return out

        self._high_lbl = _add_ohlc(0, 0, "最高")
        self._low_lbl = _add_ohlc(0, 2, "最低")
        self._open_lbl = _add_ohlc(1, 0, "开盘")
        self._prev_close_lbl = _add_ohlc(1, 2, "昨收")
        lay.addLayout(grid)

        # Volume / Turnover / Lot size
        vol_row = QHBoxLayout()

        def _add_vol(title):
            vol_row.addWidget(self._label(title, f"color:{TEXT_MUTED}; font-size:12px;"))
            out = self._label("--", "font-size:13px; font-weight:600;")
            vol_row.addWidget(out)
            vol_row.addSpacing(16)
            return out

        self._volume_lbl = _add_vol("成交量")
        self._turnover_lbl = _add_vol("成交额")
        self._lot_size_lbl = _add_vol("每手")
        vol_row.addStretch()
        lay.addLayout(vol_row)

        # Bid/Ask summary
        self._bid_ask_lbl = self._label("--", "font-size:13px;")
        lay.addWidget(self._bid_ask_lbl)

        # Order book
        lay.addWidget(self._hline())
        lay.addWidget(self._label("五档行情", f"font-size:13px; font-weight:700; color:{TEXT_PRIMARY};"))

        self._ob_widget = QWidget()
        self._ob_widget.setMinimumHeight(260)
        ob = QGridLayout(self._ob_widget)
        ob.setContentsMargins(0, 2, 0, 0)
        ob.setSpacing(1)
        ob.setColumnStretch(0, 0)
        ob.setColumnStretch(1, 1)
        ob.setColumnStretch(2, 1)

        def _mk_hdr(s):
            l = self._label(s, f"font-size:11px; color:{TEXT_MUTED};")
            l.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            l.setMinimumWidth(50)
            return l
        ob.addWidget(_mk_hdr(""), 0, 0)
        ob.addWidget(_mk_hdr("价格"), 0, 1)
        ob.addWidget(_mk_hdr("数量"), 0, 2)

        # Asks (卖5..卖1)
        self._asks = []
        for i in range(5):
            self._asks.append(self._build_row(ob, 1 + i, False, 4 - i))
        ob.addWidget(self._hline(), 6, 0, 1, 3)

        # Bids (买1..买5)
        self._bids = []
        for i in range(5):
            self._bids.append(self._build_row(ob, 7 + i, True, i))

        lay.addWidget(self._ob_widget)
        lay.addStretch()

        scroll.setWidget(content)
        outer.addWidget(scroll)

    # ------------------------------------------------------------------
    # Data update
    # ------------------------------------------------------------------

    def update_quote(self, q: dict):
        last = q.get("last_price", 0) or 0
        chg = q.get("change", 0) or 0
        pct = q.get("change_pct", 0) or 0

        has_data = q.get("high") and float(q.get("high", 0)) > 0
        self._status_lbl.setText("● 实时行情" if has_data else "○ 等待行情数据")

        p_color = COLOR_UP if chg > 0 else (COLOR_DOWN if chg < 0 else COLOR_FLAT)
        self._last_price_lbl.setText(format_num(last, 2))
        self._last_price_lbl.setStyleSheet(f"font-size:32px; font-weight:800; color:{p_color};")

        self._change_lbl.setText(format_change(chg, pct))
        c_color = COLOR_FLAT if chg == 0 else (COLOR_UP if chg > 0 else COLOR_DOWN)
        self._change_lbl.setStyleSheet(f"font-size:16px; font-weight:600; color:{c_color};")

        self._high_lbl.setText(format_num(q.get("high", 0) or 0, 2))
        self._low_lbl.setText(format_num(q.get("low", 0) or 0, 2))
        self._open_lbl.setText(format_num(q.get("open", 0) or 0, 2))
        self._prev_close_lbl.setText(format_num(q.get("prev_close", 0) or 0, 2))

        self._volume_lbl.setText(format_volume(int(q.get("volume", 0) or 0)))
        self._turnover_lbl.setText(format_turnover(q.get("turnover", 0) or 0))
        lot = int(q.get("lot_size", 0) or 0)
        self._lot_size_lbl.setText(f"{lot}股" if lot > 1 else "1股")

        bid = q.get("bid_price", 0) or 0
        ask = q.get("ask_price", 0) or 0
        self._bid_ask_lbl.setText(
            f"买 {format_num(bid, 2)} × {format_int(int(q.get('bid_vol', 0) or 0))}"
            f"    卖 {format_num(ask, 2)} × {format_int(int(q.get('ask_vol', 0) or 0))}"
        )

    def update_order_book(self, data: dict):
        asks_arr = data.get("asks", [])
        bids_arr = data.get("bids", [])

        max_qty = 1.0
        for arr in (asks_arr, bids_arr):
            for v in arr:
                max_qty = max(max_qty, float(v.get("qty", 0)))
        if max_qty <= 0:
            max_qty = 1.0

        def _fill(slots, prices, arr):
            for i in range(5):
                if i < len(arr):
                    o = arr[i]
                    p = float(o.get("price", 0))
                    q = float(o.get("qty", 0))
                    slots[i]["price"].setText(format_num(p, 2))
                    slots[i]["qty"].setText(format_int(int(q)))
                    prices[i] = p
                    slots[i]["bar"].setFixedWidth(int(20 + (q / max_qty) * 80))
                    slots[i]["bar"].setVisible(True)
                else:
                    slots[i]["price"].setText("--")
                    slots[i]["qty"].setText("--")
                    slots[i]["bar"].setVisible(False)
                    prices[i] = 0

        _fill(self._asks, self._ask_prices, asks_arr)
        _fill(self._bids, self._bid_prices, bids_arr)

    def clear(self):
        self.update_quote({})
        self.update_order_book({})

    # ------------------------------------------------------------------
    # Event filter — double-click price → fill order form
    # ------------------------------------------------------------------

    def eventFilter(self, obj, event):
        if event.type() == QEvent.MouseButtonDblClick:
            ok = False
            level = obj.property("obLevel")
            if level is not None:
                ok = True
                level = int(level)
            if ok:
                is_bid = bool(obj.property("obIsBid"))
                price = self._bid_prices[level] if is_bid else self._ask_prices[level]
                if price > 0:
                    self.orderBookPriceClicked.emit(price, is_bid)
                    return True
        return super().eventFilter(obj, event)
