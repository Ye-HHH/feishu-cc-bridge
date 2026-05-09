#!/bin/bash
# 启动 Feishu ↔ Claude Bridge

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

# 检查 API Key
if [ -z "$ANTHROPIC_API_KEY" ]; then
    echo "ERROR: ANTHROPIC_API_KEY not set"
    echo "  export ANTHROPIC_API_KEY=sk-ant-..."
    exit 1
fi

# Windows: 自动检测 lark-cli 路径
if [ -z "$LARK_CLI_PATH" ]; then
    LARK_CLI_PATH="C:/Users/$USERNAME/AppData/Roaming/npm/lark-cli.cmd"
    [ -f "$LARK_CLI_PATH" ] || LARK_CLI_PATH="lark-cli"
fi
export LARK_CLI_PATH

echo "Starting Feishu ↔ Claude Bridge..."
echo "  Project: $PROJECT_DIR"
echo "  Lark CLI: $LARK_CLI_PATH"
echo "  User: ${FEISHU_USER_OPEN_ID:-default}"
echo "  Model: ${CLAUDE_MODEL:-claude-sonnet-4-6}"
echo "  Logs: $PROJECT_DIR/logs/"
echo ""

python -m src.main
