#!/bin/bash
# 锦书服务端 - 启动脚本 (Simplified with uv)

# 项目路径
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR" || exit 1

# 配置
PORT=${1:-8000}
HOST="0.0.0.0"

# 1. 检查并重置虚拟环境 (如果不是 .venv)
if [ -d "venv" ]; then
    echo "Found old 'venv' directory. Removing it..."
    rm -rf venv
fi

# 2. 通过 uv 初始化环境和依赖
if [ ! -d ".venv" ]; then
    echo "Initializing environment with uv..."
    uv venv .venv || exit 1
fi

echo "Installing requirements with uv pip..."
uv pip install -r requirements.txt || exit 1

# 3. 启动服务
echo "Starting Jinshu Server on port $PORT..."
./.venv/bin/uvicorn main:app --host "$HOST" --port "$PORT" --reload

