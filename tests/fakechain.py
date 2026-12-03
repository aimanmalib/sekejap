"""Offline stand-ins for the chains and Foundry, driven by JSON fixtures (no network, no keystore)."""

import json
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def fixture(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _int(v):
    return int(v, 16) if isinstance(v, str) else int(v)


def _match(topic_filter, topic):
    if topic_filter is None:
        return True
    if isinstance(topic_filter, list):
        return topic.lower() in [t.lower() for t in topic_filter]
    return topic.lower() == topic_filter.lower()


class FakeClient:
    """Answers eth_blockNumber (the next tip from `tips`, then the last one), eth_getLogs and eth_getBlockByNumber."""

    def __init__(self, side):
        self.tips, self.ts, self.logs_ = list(side["tips"]), side["block_ts"], side["logs"]
        self.calls = []

    def call(self, method, params=None):
        self.calls.append((method, params))
        if method == "eth_blockNumber":
            return hex(self.tips.pop(0) if len(self.tips) > 1 else self.tips[0])
        if method == "eth_getBlockByNumber":
            return {"timestamp": hex(self.ts[str(int(params[0], 16))])}
        if method == "eth_getLogs":
            q = params[0]
            lo, hi = int(q["fromBlock"], 16), int(q["toBlock"], 16)
            return [lg for lg in self.logs_ if lg["address"].lower() == q["address"].lower()
                    and lo <= _int(lg["blockNumber"]) <= hi
                    and all(_match(f, t) for f, t in zip(q["topics"], lg["topics"]))]
        raise AssertionError(method)


class FakeFoundry:
    """Records every call; `reads` maps (to, sig) -> text and `receipts` is consumed by send_receipt in order."""

    def __init__(self, reads=None, receipts=()):
        self.reads, self.receipts, self.sent = dict(reads or {}), list(receipts), []

    def call(self, rpc, to, sig, *args):
        return self.reads.get((to, sig), "0")

    def send(self, rpc, to, sig=None, args=(), value_wei=0):
        self.sent.append((to, sig, list(args), value_wei))
        return "0x" + "ab" * 32

    def send_receipt(self, rpc, to, sig=None, args=(), value_wei=0):
        self.sent.append((to, sig, list(args), value_wei))
        return self.receipts.pop(0)
