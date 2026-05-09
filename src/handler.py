"""飞书消息 → DeepSeek API → 工具执行 → 回复"""
import anthropic
import json
import logging
from datetime import datetime
from collections import OrderedDict

from .tools import TOOL_DEFINITIONS, execute_tool
from .utils import (
    run_command, safe_json, find_value, extract_feishu_urls,
    MAX_TOOL_ROUNDS, CONV_WINDOW, CONV_MAX_ENTRIES,
)

logger = logging.getLogger(__name__)

PRIMARY_CALENDAR = "feishu.cn_F13napp9817eyoJVfhhSnd@group.calendar.feishu.cn"


def _system_prompt():
    return f"""你是祥子，西林怪柏的飞书助手。当前时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}。

## 工具
- lark_cli — 飞书操作。日历用 lark-cli calendar +create，文档用 lark-cli docs +create。
- run_python — 执行 Python
- run_bash — bash 命令

## 规则
1. 直接干，不试探。当前时间已知，不需要先用 python 算时间。
2. 一次到位，不要重复调同一个工具。
3. 回复简要带链接。
4. 中文，一句话就行。"""


def _get_calendar_share(calendar_id: str, event_id: str) -> str | None:
    """调 share_info API 获取日历分享链接"""
    try:
        result = run_command(
            ["lark-cli", "calendar", "events", "share_info",
             "--params", json.dumps({"calendar_id": calendar_id, "event_id": event_id}),
             "--as", "user"],
            timeout=15,
        )
        data = safe_json(result.stdout)
        if data:
            link = find_value(data, "share_link")
            if link:
                logger.info(f"[SHARE] got link: {link}")
                return link
        logger.info(f"[SHARE] no link in: {result.stdout[:200]}")
    except Exception as e:
        logger.error(f"[SHARE] error: {e}")
    return None


class Handler:
    def __init__(self, api_key: str, base_url: str = None, model: str = "claude-sonnet-4-6"):
        kwargs = {"api_key": api_key}
        if base_url:
            kwargs["base_url"] = base_url
        self.client = anthropic.Anthropic(**kwargs)
        self.model = model
        self.conversations = OrderedDict()

    def process(self, chat_id: str, sender_id: str, content: str):
        """处理消息，返回 (reply_text, extra_links)"""
        # LRU eviction
        if len(self.conversations) >= CONV_MAX_ENTRIES:
            self.conversations.popitem(last=False)
        if chat_id not in self.conversations:
            self.conversations[chat_id] = []

        conv = self.conversations[chat_id]
        # 当前轮的工具消息起始索引（相对于 messages 列表）
        messages = conv[-CONV_WINDOW:] + [{"role": "user", "content": content}]
        turn_start = len(messages) - 1  # 从当前用户消息开始扫描

        try:
            for _ in range(MAX_TOOL_ROUNDS):
                response = self.client.messages.create(
                    model=self.model,
                    max_tokens=8192,
                    system=_system_prompt(),
                    messages=messages,
                    tools=TOOL_DEFINITIONS,
                )

                tool_uses = [b for b in response.content if b.type == "tool_use"]
                logger.info(f"[API] stop={response.stop_reason} tools={len(tool_uses)}")

                if not tool_uses:
                    text_blocks = [b for b in response.content if b.type == "text"]
                    reply = text_blocks[0].text if text_blocks else "(无文本回复)"

                    # 只扫描本轮新增的消息
                    extra = self._extract_urls(messages[turn_start:])
                    logger.info(f"[URL] extracted: {extra}")

                    conv.append({"role": "user", "content": content})
                    conv.append({"role": "assistant", "content": reply})
                    self.conversations[chat_id] = conv[-CONV_WINDOW * 2:]
                    return reply, extra

                messages.append({"role": "assistant", "content": response.content})

                results = []
                for tool in tool_uses:
                    logger.info(f"[TOOL] {tool.name}({json.dumps(tool.input, ensure_ascii=False)[:100]})")
                    result = execute_tool(tool.name, tool.input)
                    results.append({
                        "type": "tool_result",
                        "tool_use_id": tool.id,
                        "content": result[:8000],
                    })

                messages.append({"role": "user", "content": results})

            return "工具执行轮次超限，请简化请求。", None

        except Exception as e:
            logger.error(f"[HANDLER] {e}")
            return f"处理出错：{e}", None

    def _extract_urls(self, messages: list) -> list:
        """从本轮工具结果中提取/构造飞书链接"""
        urls = []
        for msg in messages:
            if msg.get("role") != "user":
                continue
            items = msg.get("content", [])
            if not isinstance(items, list):
                continue
            for item in items:
                if item.get("type") != "tool_result":
                    continue
                text = item.get("content", "")
                logger.info(f"[URL] tool_result len={len(text)}, preview={text[:150]}")
                # 直接 URL
                direct = extract_feishu_urls(text)
                if direct:
                    logger.info(f"[URL] direct: {direct}")
                urls.extend(direct)
                # 日历事件 → share_info
                d = safe_json(text)
                if d:
                    logger.info(f"[URL] JSON ok={d.get('ok')}, has_data={bool(d.get('data'))}")
                    if d.get("ok") and d.get("data"):
                        eid = find_value(d["data"], "event_id")
                        logger.info(f"[URL] event_id={eid}")
                        if eid:
                            share = _get_calendar_share(PRIMARY_CALENDAR, eid)
                            logger.info(f"[URL] share_link={share}")
                            if share:
                                urls.append(share)
                else:
                    logger.info(f"[URL] JSON parse failed for text[:100]={text[:100]}")
        # 去重后只取最后一个（模型可能多次调工具创建多个资源，最后一个才是最终版）
        unique = list(dict.fromkeys(urls))
        return unique[-1:] if len(unique) > 1 else unique
