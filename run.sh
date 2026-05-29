#!/bin/bash
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

start_backend() {
    cd "$DIR/backend"
    if [ ! -d .venv ]; then
        if [ -d /home/bwz/code/futu-market-monitor/.venv ]; then
            cp -r /home/bwz/code/futu-market-monitor/.venv .venv
        else
            python3 -m venv .venv
        fi
        .venv/bin/pip install -q flask flask-cors futu-api pypinyin 2>/dev/null || true
    fi

    fuser -k 8767/tcp 2>/dev/null || true
    sleep 0.3
    nohup .venv/bin/python3 server.py > /tmp/futu-trader-backend.log 2>&1 &
    echo "后端已启动 (PID: $!) — http://127.0.0.1:8767/"
    cd "$DIR"
}

start_frontend() {
    cd "$DIR/frontend"
    echo "启动 Futu Trader..."
    python3 main.py
}

case "${1:-run}" in
    backend)
        start_backend
        ;;
    frontend)
        start_frontend
        ;;
    run)
        start_backend
        start_frontend
        ;;
    stop)
        fuser -k 8767/tcp 2>/dev/null && echo "后端已停止" || echo "后端未运行"
        ;;
    *)
        echo "用法: $0 {run|backend|frontend|stop}"
        exit 1
        ;;
esac
