"""工具注册表"""
from .utils import run_command, READ_FILE_MAX_BYTES, ensure_parent

# 工具名常量
LARK_CLI = "lark_cli"
RUN_PYTHON = "run_python"
RUN_BASH = "run_bash"
READ_FILE = "read_file"
WRITE_FILE = "write_file"

TOOL_DEFINITIONS = [
    {
        "name": LARK_CLI,
        "description": "执行 lark-cli 飞书操作命令。返回命令 stdout 输出。",
        "input_schema": {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "lark-cli 命令，如 'lark-cli calendar +create ...'"}
            },
            "required": ["command"],
        },
    },
    {
        "name": RUN_PYTHON,
        "description": "执行 Python 代码并返回输出。用 print() 输出结果。",
        "input_schema": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "Python 代码"}
            },
            "required": ["code"],
        },
    },
    {
        "name": RUN_BASH,
        "description": "执行 bash shell 命令并返回输出。",
        "input_schema": {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "bash 命令"}
            },
            "required": ["command"],
        },
    },
    {
        "name": READ_FILE,
        "description": "读取本地文件内容（最多100KB）",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "文件绝对路径"}
            },
            "required": ["path"],
        },
    },
    {
        "name": WRITE_FILE,
        "description": "写入本地文件",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "文件绝对路径"},
                "content": {"type": "string", "description": "文件内容"},
            },
            "required": ["path", "content"],
        },
    },
]


def execute_tool(name: str, inputs: dict) -> str:
    """执行工具调用"""
    try:
        if name in (LARK_CLI, RUN_BASH):
            result = run_command(inputs["command"], shell=True, timeout=60)
            return result.stdout + result.stderr

        if name == RUN_PYTHON:
            result = run_command(["python", "-c", inputs["code"]], timeout=120)
            out = result.stdout
            if result.stderr:
                out += "\n[STDERR]\n" + result.stderr
            return out

        if name == READ_FILE:
            with open(inputs["path"], encoding="utf-8") as f:
                return f.read(READ_FILE_MAX_BYTES)

        if name == WRITE_FILE:
            content = inputs["content"]
            ensure_parent(inputs["path"])
            with open(inputs["path"], "w", encoding="utf-8") as f:
                f.write(content)
            return f"File written: {inputs['path']} ({len(content)} bytes)"

        return f"Unknown tool: {name}"

    except Exception as e:
        return f"Tool execution error: {e}"
