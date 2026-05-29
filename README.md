# Futu Trader

基于 [富途 OpenAPI](https://openapi.futunn.com/) 的桌面交易客户端，支持港股/美股/A 股实时行情查看与下单交易。

## 架构

```
┌──────────────────────────────────────────┐
│  frontend/  (PySide6 GUI)               │
│  行情面板 · 下单表单 · 订单/持仓列表      │
│            ↕ HTTP (127.0.0.1:8767)       │
│  backend/  (Flask)                       │
│  搜索 · 行情引擎 · 交易引擎 · SQLite      │
│            ↕ TCP (127.0.0.1:11111)       │
│  Futu OpenD  (富途官方网关)              │
└──────────────────────────────────────────┘
```

前后端分离，通过 HTTP JSON API 通信。后端直连 Futu OpenD 网关，前端纯展示层。

## 前提条件

- **Futu OpenD** 已安装并登录（[下载](https://www.futunn.com/download/openAPI)）
- Python 3.10+
- PySide6

```bash
pip install PySide6
```

后端首次运行会自动创建 venv 并安装依赖（flask, flask-cors, futu-api, pypinyin）。

## 快速启动

```bash
# 一键启动（后端 + 前端）
./run.sh

# 仅后端
./run.sh backend

# 仅前端（适用于后端已在运行）
./run.sh frontend

# 停止后端
./run.sh stop
```

启动后前端窗口自动居中显示，默认连接模拟盘账户。

## 项目结构

```
futu-trader/
├── run.sh                         # 启动脚本
├── backend/                       # Flask 后端 (端口 8767)
│   ├── server.py                  # HTTP API 路由
│   ├── trade_engine.py            # 交易引擎（下单/撤单/改单/查订单/持仓/账户）
│   ├── quote_engine.py            # 行情引擎（快照/盘口 + TTL 缓存）
│   ├── stock_index.py             # 股票搜索索引（代码/中文/拼音 + 并发拉取）
│   ├── db.py                      # SQLite 本地订单持久化
│   └── requirements.txt
└── frontend/                      # PySide6 桌面前端
    ├── main.py                    # 入口，全局暗色主题
    ├── mainwindow.py              # 主窗口，信号连接，5s 轮询
    ├── network/
    │   └── apiclient.py           # HTTP 客户端（去重、错误处理）
    ├── widgets/
    │   ├── topbar.py              # 搜索栏 + 连接状态
    │   ├── quotepanel.py          # 行情面板（盘口五档 + OHLC）
    │   ├── orderform.py           # 下单表单（买卖切换、市价/限价）
    │   ├── orderconfirmdialog.py  # 下单确认弹窗
    │   ├── ordertableview.py      # 今日订单列表
    │   ├── positiontableview.py   # 持仓列表
    │   └── accountinfobar.py      # 底部账户信息栏
    └── utils/
        ├── styles.py              # 暗色主题调色板（红涨绿跌）
        └── formatters.py          # 数值格式化（万/亿/千位分隔）
```

## API 概览

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/search?q=` | GET | 股票搜索（代码/中文/拼音） |
| `/api/quote?code=&market=` | GET | 行情快照 |
| `/api/orderbook?code=&market=` | GET | 五档买卖盘口 |
| `/api/trade/place` | POST | 下单 |
| `/api/trade/modify` | POST | 撤单/改单 |
| `/api/trade/orders` | GET | 今日订单 |
| `/api/trade/orders/history` | GET | 历史订单（SQLite） |
| `/api/trade/positions` | GET | 持仓 |
| `/api/trade/account` | GET | 账户资金 |
| `/api/trade/buyable?code=&market=&price=` | GET | 最大可买/可卖 |
| `/api/trade/unlock` | POST | 解锁交易密码 |
| `/api/trade/env` | POST | 切换模拟/真实环境 |
| `/api/status` | GET | 连接状态 |

## 设计要点

- **默认模拟盘**：避免误操作真实资金，需手动切换到 REAL 环境
- **5 秒轮询 + 2 秒后端缓存**：行情盘口在缓存期内直接返回，减少 FutuOpenD 调用
- **请求去重**：orders/positions 高频接口自动 abort 上一次未完成的请求
- **红涨绿跌**：颜色遵循 A 股/港股习惯（与美股相反）
- **双击盘口价格填单**：双击买盘→卖出，双击卖盘→买入
- **市价单 price=0**：Futu API 规范，后端仅对限价单校验 price>0
- **股票搜索**：支持代码、中文名、拼音全拼、拼音首字母四种匹配方式
- **索引缓存**：股票列表缓存在 `stock_index_cache.json`，7 天自动过期，启动时后台异步刷新
