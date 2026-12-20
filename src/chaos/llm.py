import json

import requests

from . import config as config_mod
from .responses import LLMError, Reply, add_usage, content_text as _content_text
from .sse import parse_stream

__all__ = ["LLMError", "Reply", "add_usage", "chat", "chat_stream"]


def chat(*, base_url, api_key, model, messages, tools=None, timeout=120):
    """One OpenAI-compatible chat completion call; returns the assistant text and any tool calls."""
    url = base_url.rstrip("/") + "/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {"model": model, "messages": messages}
    if tools:
        payload["tools"] = tools
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=timeout)
    except requests.RequestException as exc:
        raise LLMError(
            config_mod.redact(f"request to {url} failed: {type(exc).__name__}: {str(exc)[:200]}", (api_key,))
        ) from exc
    if response.status_code != 200:
        raise LLMError(
            config_mod.redact(f"API error {response.status_code} from {url}: {response.text[:300]}", (api_key,))
        )
    try:
        data = response.json()
        message = data["choices"][0]["message"]
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise LLMError(
            config_mod.redact(f"unexpected response from {url}: {exc}", (api_key,))
        ) from exc
    return Reply(
        text=_content_text(message.get("content")),
        reasoning=_reasoning_text(message),
        tool_calls=_tool_calls(message),
        usage=_usage(data),
    )


def chat_stream(*, base_url, api_key, model, messages, tools=None, timeout=120, on_delta=None, max_tokens=None):
    """Streaming variant of chat(): parses SSE chunks and calls on_delta(field, text) for each
    streamed chunk (field is "content" or "reasoning"); returns the accumulated Reply.

    If the API answers with a plain (non-SSE) completion, it is parsed like chat().
    """
    url = base_url.rstrip("/") + "/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": messages,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    if tools:
        payload["tools"] = tools
    if max_tokens is not None:
        payload["max_tokens"] = max_tokens
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=timeout, stream=True)
    except requests.RequestException as exc:
        raise LLMError(
            config_mod.redact(f"request to {url} failed: {type(exc).__name__}: {str(exc)[:200]}", (api_key,))
        ) from exc
    if response.status_code != 200:
        raise LLMError(
            config_mod.redact(f"API error {response.status_code} from {url}: {response.text[:300]}", (api_key,))
        )
    if "text/event-stream" not in response.headers.get("Content-Type", ""):
        try:
            data = response.json()
            message = data["choices"][0]["message"]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMError(
                config_mod.redact(f"unexpected response from {url}: {exc}", (api_key,))
            ) from exc
        return Reply(
            text=_content_text(message.get("content")),
            reasoning=_reasoning_text(message),
            tool_calls=_tool_calls(message),
            usage=_usage(data),
        )
    return parse_stream(response.iter_lines(decode_unicode=True), on_delta=on_delta)


def _usage(payload):
    """The response's top-level usage block ({prompt_tokens, completion_tokens, total_tokens, ...})."""
    usage = payload.get("usage") if isinstance(payload, dict) else None
    return dict(usage) if isinstance(usage, dict) else {}


def _tool_calls(message):
    """Normalize tool_calls to the canonical spec shape ({id, type, function: {name, arguments}}),
    so echoing them back into the history is accepted by strictly-validating APIs."""
    calls = message.get("tool_calls") or []
    parsed = []
    for call in calls:
        if not isinstance(call, dict):
            continue
        function = call.get("function") or {}
        arguments = function.get("arguments", "")
        if not isinstance(arguments, str):
            arguments = json.dumps(arguments)
        parsed.append(
            {
                "id": call.get("id") or "",
                "type": "function",
                "function": {"name": function.get("name") or "", "arguments": arguments},
            }
        )
    return tuple(parsed)


def _reasoning_text(message):
    reasoning = (
        message.get("reasoning") or message.get("reasoning_content") or message.get("thinking") or ""
    )
    return reasoning if isinstance(reasoning, str) else ""
