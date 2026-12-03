"""JSON-RPC client: falls back to the next endpoint when one refuses, keeps the one that answered, and reports the
node's own error instead of hiding it behind a fallback."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts" / "lib"))

from rpc import Client, RpcError, Unavailable  # noqa: E402


def post_from(answers):
    seen = []

    def post(url, body, ua, timeout):
        seen.append((url, ua))
        a = answers[url]
        if isinstance(a, Exception):
            raise a
        return json.dumps(a).encode()

    return post, seen


class Rpc(unittest.TestCase):
    def test_fallback_then_sticks_to_the_answering_endpoint(self):
        post, seen = post_from({"a": OSError("429"), "b": {"result": "0x10"}})
        c = Client(["a", "b"], "sekejap-test", post=post)
        self.assertEqual(c.call("eth_blockNumber"), "0x10")
        self.assertEqual(c.call("eth_blockNumber"), "0x10")
        self.assertEqual([u for u, _ in seen], ["a", "b", "b"])
        self.assertEqual(seen[0][1], "sekejap-test")

    def test_node_error_is_raised_not_retried(self):
        post, seen = post_from({"a": {"error": {"code": -32000, "message": "bad"}}, "b": {"result": "0x1"}})
        with self.assertRaises(RpcError):
            Client(["a", "b"], "ua", post=post).call("eth_call")
        self.assertEqual(len(seen), 1)

    def test_all_endpoints_down(self):
        post, _ = post_from({"a": OSError("down"), "b": ValueError("not json")})
        with self.assertRaises(Unavailable):
            Client(["a", "b"], "ua", post=post).call("eth_blockNumber")


if __name__ == "__main__":
    unittest.main()
