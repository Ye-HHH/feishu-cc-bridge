#!/bin/bash
# 停止 Feishu ↔ Claude Bridge

echo "Stopping bridge..."
# 找到并终止 python main.py 进程
pkill -f "python.*src.main" && echo "Bridge stopped." || echo "No bridge process found."

# 也清理 lark-event consume 子进程
pkill -f "lark-cli event consume" 2>/dev/null
echo "Cleanup done."
