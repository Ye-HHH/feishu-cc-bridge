"""共享工具：子进程调用、配置常量、JSON 递归查找"""
import subprocess
import json
import os
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# ——— 可配置常量 ———
def _find_lark_cli():
    path = os.environ.get("LARK_CLI_PATH", "")
    if path:
        return path
    # Windows: try to find lark-cli.cmd
    import shutil
    for candidate in ["lark-cli.cmd", "lark-cli"]:
        found = shutil.which(candidate)
        if found:
            return found
    return "lark-cli"

LARK_CLI = _find_lark_cli()
MAX_MSG_LENGTH = 8000
TRUNCATE_SUFFIX = "\n\n*(内容过长已截断)*"
MAX_TOOL_ROUNDS = 15
CONV_WINDOW = 20
CONV_MAX_ENTRIES = 100
READ_FILE_MAX_BYTES = 100 * 1024  # 100KB


def run_command(cmd, *, shell=False, timeout=60, encoding="utf-8"):
    """统一子进程调用：list 或 shell 字符串，返回 CompletedProcess"""
    if isinstance(cmd, str):
        if not shell:
            cmd = [LARK_CLI] + cmd.split()
    elif isinstance(cmd, list) and cmd and cmd[0] == "lark-cli":
        cmd = [LARK_CLI] + cmd[1:]
    return subprocess.run(
        cmd,
        shell=shell,
        capture_output=True,
        text=True,
        encoding=encoding,
        errors="replace",
        timeout=timeout,
    )


def safe_json(text: str):
    """安全解析 JSON，失败返回 None"""
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return None


def find_value(obj, key):
    """递归查找 JSON 中的字段值"""
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for v in obj.values():
            r = find_value(v, key)
            if r:
                return r
    elif isinstance(obj, list):
        for item in obj:
            r = find_value(item, key)
            if r:
                return r
    return None


def extract_feishu_urls(text: str) -> list:
    """从文本中提取飞书链接，排除错误页面"""
    import re
    found = re.findall(r'https?://[^\s"\'<>]+\.feishu\.cn[^\s"\'<>]*', text)
    return [u for u in found if "scope-apply" not in u and "error" not in u.lower()]


def truncate(text: str, max_len: int = MAX_MSG_LENGTH) -> str:
    if len(text) <= max_len:
        return text
    return text[: max_len - len(TRUNCATE_SUFFIX)] + TRUNCATE_SUFFIX


def ensure_parent(path: str):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
