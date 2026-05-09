"""飞书消息回复"""
import json
import logging
from .utils import run_command, truncate

logger = logging.getLogger(__name__)

USER_OPEN_ID = "ou_e646f06652f53ab6defd1109a83f9d10"


def send_to_user(user_id: str, text: str) -> str:
    """直接发送消息给用户（用 user_id），返回 message_id"""
    text = truncate(text)
    try:
        result = run_command(
            ["lark-cli", "im", "+messages-send", "--as", "bot",
             "--user-id", user_id, "--text", text],
            timeout=15,
        )
        data = json.loads(result.stdout) if result.stdout else {}
        if data.get("ok"):
            return data["data"]["message_id"]
        logger.error(f"Send to user failed: {data.get('error', {}).get('message', '?')}")
    except Exception as e:
        logger.error(f"Send to user error: {e}")
    return ""


def send_reply(chat_id: str, text: str) -> str:
    """发送回复，返回 message_id"""
    text = truncate(text)

    try:
        result = run_command(
            ["lark-cli", "im", "+messages-send", "--as", "bot",
             "--chat-id", chat_id, "--text", text],
            timeout=15,
        )
        data = json.loads(result.stdout) if result.stdout else {}
        if data.get("ok"):
            return data["data"]["message_id"]
        logger.error(f"Send failed: {data.get('error', {}).get('message', '?')}")
    except Exception as e:
        logger.error(f"Send error: {e}")
    return ""
