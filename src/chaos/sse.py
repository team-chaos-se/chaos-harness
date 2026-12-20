import json

from .responses import Reply, add_usage, content_text


def parse_stream(lines, on_delta=None):
    content_parts = []
    reasoning_parts = []
    calls = {}
    id_aliases = {}
    fresh_key = -1
    usage = {}
    for line in lines:
        if not line or not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if data == "[DONE]":
            break
        try:
            chunk = json.loads(data)
        except json.JSONDecodeError:
            continue
        if isinstance(chunk, dict):
            usage = add_usage(usage, chunk.get("usage"))
        try:
            delta = chunk["choices"][0]["delta"]
        except (KeyError, IndexError, TypeError):
            continue
        content = delta.get("content")
        if isinstance(content, str) and content:
            content_parts.append(content)
            if on_delta is not None:
                on_delta("content", content)
        elif isinstance(content, list):
            text = content_text(content)
            if text:
                content_parts.append(text)
                if on_delta is not None:
                    on_delta("content", text)
        reasoning = delta.get("reasoning") or delta.get("reasoning_content") or delta.get("thinking")
        if isinstance(reasoning, str) and reasoning:
            reasoning_parts.append(reasoning)
            if on_delta is not None:
                on_delta("reasoning", reasoning)
        for call in delta.get("tool_calls") or []:
            if not isinstance(call, dict):
                continue
            call_id = call.get("id")
            index = call.get("index")
            if call_id and index is not None:
                id_aliases[call_id] = ("index", index)
                if ("id", call_id) in calls and ("index", index) not in calls:
                    calls[("index", index)] = calls.pop(("id", call_id))
            if index is not None:
                key = ("index", index)
            elif call_id:
                key = id_aliases.get(call_id, ("id", call_id))
            else:
                key = ("fresh", fresh_key)
                fresh_key -= 1
            entry = calls.setdefault(
                key,
                {"id": "", "type": "function", "function": {"name": "", "arguments": ""}},
            )
            if call.get("id"):
                entry["id"] = call["id"]
            function = call.get("function") or {}
            if function.get("name"):
                entry["function"]["name"] = function["name"]
            if function.get("arguments"):
                entry["function"]["arguments"] += function["arguments"]
    return Reply(
        text="".join(content_parts),
        reasoning="".join(reasoning_parts),
        tool_calls=tuple(calls.values()),
        usage=usage,
    )
