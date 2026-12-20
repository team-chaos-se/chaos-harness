from typing import NamedTuple


class LLMError(Exception):
    pass


class Reply(NamedTuple):
    text: str
    reasoning: str = ""
    tool_calls: tuple = ()
    events: tuple = ()
    usage: dict = {}


def add_usage(total, usage):
    """Merge one response's usage dict into an accumulated total; numeric fields only."""
    merged = dict(total or {})
    if not isinstance(usage, dict):
        return merged
    for key, value in usage.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        merged[key] = merged.get(key, 0) + value
    return merged


def content_text(content):
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        texts = []
        for part in content:
            if isinstance(part, str):
                texts.append(part)
            elif isinstance(part, dict) and part.get("type", "text") == "text":
                texts.append(part.get("text", ""))
        return "".join(texts)
    raise LLMError(f"unsupported content type: {type(content).__name__}")
