# Feishu ↔ Claude Code Bridge

飞书消息 ↔ 本地 Claude 双向桥接。在飞书里 @bot 发消息，本地 CC 处理并回复。

## 架构

```
飞书用户 ─→ Bot ─→ 飞书服务器 ─→ lark-event consume (本地监听)
                                        │
                                   main.py (调度)
                                        │
                         ┌──────────────┼──────────────┐
                         ▼              ▼              ▼
                    handler.py     tools.py        sender.py
                    (调Claude)    (工具注册)      (飞书回复)
                         │
                         ▼
                   Anthropic API
                   (Claude 大脑)
```

## 目录结构

```
feishu-cc-bridge/
├── src/
│   ├── main.py           # 入口进程
│   ├── listener.py        # 飞书事件监听
│   ├── handler.py         # Claude API 调用 + 工具执行循环
│   ├── tools.py           # 可用工具注册表
│   └── sender.py          # 飞书消息发送
├── config/
│   └── settings.json      # 配置
├── scripts/
│   ├── start.sh           # 启动
│   └── stop.sh            # 停止
├── logs/                  # 运行日志
├── data/                  # 任务队列 & 临时文件
└── tests/                 # 测试
```

## 快速开始

```bash
# 1. 确保飞书 bot 已配置事件订阅（im.message.receive_v1）
# 2. 启动桥接
./scripts/start.sh

# 3. 在飞书里 @bot 发消息测试
```

## 依赖

- Python 3.11+
- lark-cli (飞书 CLI)
- anthropic (Anthropic Python SDK)
