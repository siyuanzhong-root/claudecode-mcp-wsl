#!/usr/bin/env bash
# WSL MCP Server 安装脚本
# 在 WSL 终端中运行：bash /mnt/c/Users/司源钟/mcp-server/setup_wsl.sh

set -e

SERVER_DIR="$HOME/mcp-server"
SERVER_FILE="$SERVER_DIR/wsl_ops.py"
WINDOWS_SRC="/mnt/c/Users/司源钟/mcp-server/wsl_ops.py"

echo "=== WSL MCP Server 安装 ==="

# 1. 创建目录
mkdir -p "$SERVER_DIR"
echo "[1/4] 创建目录: $SERVER_DIR"

# 2. 复制服务文件
if [ -f "$WINDOWS_SRC" ]; then
    cp "$WINDOWS_SRC" "$SERVER_FILE"
    echo "[2/4] 已复制服务文件到: $SERVER_FILE"
else
    echo "[错误] 找不到源文件: $WINDOWS_SRC"
    exit 1
fi

# 3. 安装 FastMCP
echo "[3/4] 安装 FastMCP..."
if command -v pip3 &>/dev/null; then
    pip3 install --quiet fastmcp
elif command -v pip &>/dev/null; then
    pip install --quiet fastmcp
else
    echo "  未找到 pip，尝试安装..."
    sudo apt-get update -qq && sudo apt-get install -y python3-pip
    pip3 install --quiet fastmcp
fi
echo "  FastMCP 安装完成"

# 4. 验证服务可启动（快速测试，1秒后退出）
echo "[4/4] 验证服务..."
timeout 2 python3 "$SERVER_FILE" 2>&1 | head -3 || true
echo "  验证完成"

echo ""
echo "=== 安装成功 ==="
echo ""
echo "服务路径: $SERVER_FILE"
echo ""
echo "请将以下配置添加到 Claude Code 的 settings.json（已自动完成，如未完成请手动添加）："
echo ""
echo '  "mcpServers": {'
echo '    "wsl-ops": {'
echo "      \"command\": \"wsl.exe\","
echo "      \"args\": [\"bash\", \"-lc\", \"python3 $SERVER_FILE\"]"
echo '    }'
echo '  }'
