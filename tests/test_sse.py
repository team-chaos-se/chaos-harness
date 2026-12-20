import unittest

from chaos.sse import parse_stream


class ParseStreamTest(unittest.TestCase):
    def test_accumulates_deltas_tool_calls_and_usage_without_http(self):
        lines = [
            'data: {"choices": [{"delta": {"reasoning": "think "}}]}',
            'data: {"choices": [{"delta": {"content": [{"type": "text", "text": "hel"}]}}]}',
            'data: {"choices": [{"delta": {"content": "lo", "tool_calls": [{"index": 0, "id": "c1", "function": {"name": "read_file", "arguments": "{\\"path\\": "}}]}}]}',
            'data: {"choices": [{"delta": {"tool_calls": [{"index": 0, "function": {"arguments": "\\"a.py\\"}"}}]}}]}',
            'data: {"choices": [], "usage": {"prompt_tokens": 12, "completion_tokens": 8}}',
            "data: [DONE]",
            'data: {"choices": [{"delta": {"content": "ignored"}}]}',
        ]
        deltas = []
        reply = parse_stream(lines, on_delta=lambda field, text: deltas.append((field, text)))
        self.assertEqual(reply.text, "hello")
        self.assertEqual(reply.reasoning, "think ")
        self.assertEqual(reply.usage, {"prompt_tokens": 12, "completion_tokens": 8})
        self.assertEqual(
            reply.tool_calls,
            (
                {
                    "id": "c1",
                    "type": "function",
                    "function": {"name": "read_file", "arguments": '{"path": "a.py"}'},
                },
            ),
        )
        self.assertEqual(deltas, [("reasoning", "think "), ("content", "hel"), ("content", "lo")])

    def test_id_and_index_aliases_keep_one_tool_call(self):
        lines = [
            'data: {"choices": [{"delta": {"tool_calls": [{"id": "c1", "function": {"name": "read_file", "arguments": "{\\"path\\": "}}]}}]}',
            'data: {"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "c1", "function": {"arguments": "\\"a.py\\""}}]}}]}',
            'data: {"choices": [{"delta": {"tool_calls": [{"id": "c1", "function": {"arguments": "}"}}]}}]}',
            "data: [DONE]",
        ]
        reply = parse_stream(lines)
        self.assertEqual(len(reply.tool_calls), 1)
        self.assertEqual(reply.tool_calls[0]["function"]["arguments"], '{"path": "a.py"}')

    def test_indexless_ids_stay_separate_and_malformed_lines_are_skipped(self):
        lines = [
            "data: not json",
            'data: {"choices": [{"delta": {"tool_calls": [{"id": "c1", "function": {"name": "read_file"}}]}}]}',
            'data: {"choices": [{"delta": {"tool_calls": [{"id": "c2", "function": {"name": "list_files"}}]}}]}',
            "data: [DONE]",
        ]
        reply = parse_stream(lines)
        self.assertEqual([call["id"] for call in reply.tool_calls], ["c1", "c2"])


if __name__ == "__main__":
    unittest.main()
