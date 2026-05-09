"""Feishu ↔ Claude Bridge 主入口"""
import os
import sys
import json
import logging
import signal
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.listener import listen
from src.handler import Handler
from src.sender import USER_OPEN_ID, send_reply, send_to_user

PID_FILE = PROJECT_ROOT / "data" / "bridge.pid"


def _acquire_lock() -> bool:
    """PID 文件锁：确保只有一个桥接实例在运行"""
    PID_FILE.parent.mkdir(exist_ok=True)
    if PID_FILE.exists():
        try:
            old_pid = int(PID_FILE.read_text().strip())
            # Windows: tasklist 检查进程是否存在
            import subprocess
            result = subprocess.run(
                f"tasklist //FI \"PID eq {old_pid}\" //NH",
                shell=True, capture_output=True, text=True, timeout=5,
            )
            if f"{old_pid}" in result.stdout:
                logger.error(f"另一个桥接实例已在运行 (PID={old_pid})")
                return False
            # 旧 PID 已失效
            PID_FILE.unlink(missing_ok=True)
        except Exception as e:
            logger.warning(f"PID lock check failed: {e}，跳过")
            PID_FILE.unlink(missing_ok=True)

    PID_FILE.write_text(str(os.getpid()))
    return True


def _release_lock():
    PID_FILE.unlink(missing_ok=True)

LOG_DIR = PROJECT_ROOT / "logs"
LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / "bridge.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("main")

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_AUTH_TOKEN") or os.environ.get("ANTHROPIC_API_KEY", "")
ANTHROPIC_BASE_URL = os.environ.get("ANTHROPIC_BASE_URL", "")
TARGET_USER = os.environ.get("FEISHU_USER_OPEN_ID", USER_OPEN_ID)
MODEL = os.environ.get("ANTHROPIC_MODEL") or os.environ.get("CLAUDE_MODEL", "claude-sonnet-4-6")

running = True
_recent_hashes = {}  # hash → timestamp, 5秒窗口去重


def _shutdown(sig, frame):
    global running
    logger.info(f"Signal {sig}, shutting down...")
    running = False


def _handle_event(handler: Handler, event: dict):
    import time
    chat_id = event.get("chat_id", "")
    content = event.get("content", "").strip()
    if not content or not chat_id:
        return

    # 基于 chat_id+content hash 去重，5秒窗口
    key = hash(chat_id + content)
    now = time.time()
    if key in _recent_hashes and now - _recent_hashes[key] < 5:
        logger.info(f"[DEDUP] skipped duplicate: {content[:50]}")
        return
    _recent_hashes[key] = now
    # 清理过期
    _recent_hashes.clear() if len(_recent_hashes) > 200 else None

    logger.info(f"[MSG] {event.get('sender_id', '')[:20]}...: {content[:100]}")

    reply, extra_links = handler.process(chat_id, event.get("sender_id", ""), content)
    if not reply:
        return

    # 过滤掉已经在回复正文中的链接
    new_links = [u for u in extra_links if u not in reply]

    logger.info(f"[REPLY] ({len(reply)} chars): {reply[:200]}")
    send_reply(chat_id, reply)
    if new_links:
        link_msg = "\n".join(new_links)
        logger.info(f"[LINK-MSG] sending: {link_msg[:200]}")
        send_reply(chat_id, link_msg)


def main():
    if not ANTHROPIC_API_KEY:
        logger.error("No API key. Set ANTHROPIC_AUTH_TOKEN or ANTHROPIC_API_KEY.")
        sys.exit(1)

    if not _acquire_lock():
        logger.error("无法获取实例锁，桥接未启动")
        sys.exit(1)

    logger.info("=" * 50)
    logger.info(f"Feishu ↔ Claude Bridge | User: {TARGET_USER} | Model: {MODEL}")
    logger.info("=" * 50)

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    handler = Handler(api_key=ANTHROPIC_API_KEY, base_url=ANTHROPIC_BASE_URL or None, model=MODEL)

    # 上班通知
    send_to_user(TARGET_USER, "小祥客服已上班 ☀️")

    try:
        for event in listen(TARGET_USER):
            if not running:
                break
            _handle_event(handler, event)
    except KeyboardInterrupt:
        pass

    # 下班通知
    send_to_user(TARGET_USER, "小祥客服已下班 🌙")
    _release_lock()
    logger.info("Bridge stopped.")


if __name__ == "__main__":
    main()
