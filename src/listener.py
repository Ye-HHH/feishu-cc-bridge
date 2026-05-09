"""飞书事件监听器"""
import subprocess
import json
import logging
import threading
import time
import queue
import os

from .utils import LARK_CLI

logger = logging.getLogger(__name__)

LISTENER_READY_TIMEOUT = 60


def listen(user_open_id: str, event_key: str = "im.message.receive_v1"):
    """启动 lark-event consume，yield 来自指定用户的消息"""
    logger.info(f"Starting lark-event consume for {event_key}...")

    proc = subprocess.Popen(
        [LARK_CLI, "event", "consume", event_key, "--as", "bot",
         "--timeout", "87600h"],  # 超长超时，避免 stdin 问题
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        stdin=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )

    stderr_lines = queue.Queue()

    def _read_stderr():
        for line in proc.stderr:
            stderr_lines.put(line)
        stderr_lines.put(None)

    threading.Thread(target=_read_stderr, daemon=True).start()

    ready = _wait_ready(stderr_lines)
    logger.info(f"Listener ready={ready}")

    try:
        while ready and proc.poll() is None:
            line = proc.stdout.readline()
            if not line:
                break
            line = line.strip()
            if not line:
                continue

            event = json.loads(line) if (line and line[0] == "{") else None
            if not event:
                logger.warning(f"Invalid JSON: {line[:100]}")
                continue

            if event.get("sender_id") != user_open_id:
                continue

            if event.get("message_type") != "text":
                event["content"] = f"[非文本消息: {event.get('message_type', '?')}]"

            yield event

    except KeyboardInterrupt:
        pass
    finally:
        logger.info("Shutting down listener...")
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def _wait_ready(q: queue.Queue) -> bool:
    deadline = time.time() + LISTENER_READY_TIMEOUT
    while time.time() < deadline:
        try:
            line = q.get(timeout=0.5)
            if line is None:
                return False
            line = line.strip()
            if line:
                logger.info(f"[event] {line}")
            if "[event] ready" in line:
                return True
        except queue.Empty:
            continue
    return False
