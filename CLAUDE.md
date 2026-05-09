# CLAUDE.md — Feishu ↔ Claude Bridge

## 项目概述

飞书消息与本地 Claude API 的桥接服务。在飞书里 @bot 发消息，本地 Python 服务接收后调 Anthropic API 处理，再回复到飞书。

## 架构

```
飞书用户消息 → lark-event consume (子进程) → Python listener → Handler → Anthropic API → 工具执行循环 → sender.py → 飞书回复
```

## 核心文件

| 文件 | 职责 |
|------|------|
| `src/main.py` | 主入口，启动监听 + 调度 |
| `src/listener.py` | 封装 lark-event consume 子进程，yield 消息事件 |
| `src/handler.py` | 调 Anthropic API，执行工具调用循环，维护对话上下文 |
| `src/tools.py` | 工具定义 + 执行（lark_cli, run_python, run_bash, read/write file） |
| `src/sender.py` | 通过 lark-cli im 发消息到飞书 |

## 关键配置

- `ANTHROPIC_API_KEY` 环境变量（必需）
- `FEISHU_USER_OPEN_ID` 环境变量（只响应此用户的消息）
- `CLAUDE_MODEL` 环境变量（默认 claude-sonnet-4-6）

## 启动 / 停止

```bash
# 启动（后台运行）
cd E:/TraeProject/feishu-cc-bridge && python -m src.main &

# 停止
pkill -f "src.main"; pkill -f "lark-cli event"
```

## 供 Claude Code 使用的操作指令

当用户在本项目目录下说以下话时，直接执行对应操作，不用再问用户确认：

- **"启动桥接" / "启动" / "开启桥接"** → 先用 `taskkill //F //IM python.exe` 和 `taskkill //F //IM lark-cli.exe` 清掉所有旧进程，再 `cd E:/TraeProject/feishu-cc-bridge && python -m src.main &` 后台启动。启动成功后会通过飞书 bot 自动发送"小祥客服已上班 ☀️"
- **"关闭桥接" / "停止" / "关掉桥接"** → 先发"小祥客服已下班 🌙"，再 `taskkill //F //IM python.exe && taskkill //F //IM lark-cli.exe`
- **"桥接状态" / "桥还在跑吗"** → `ps aux | grep "src.main" | grep -v grep` 检查进程

## 注意事项

- lark-event consume 需要飞书 bot 已配置事件订阅（im.message.receive_v1）
- 工具执行在本地，注意安全——不要执行不可信的 bash 命令
- 对话上下文按 chat_id 维护，重启服务后丢失
- 环境变量 `ANTHROPIC_AUTH_TOKEN` 由 CC 自动注入，无需手动设置
