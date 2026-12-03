"""One measured loop on the live deployment: place an order, push the pool price across it, wait for the reactive
transaction on Lasna and the callback that sells the order on Base Sepolia.

Transactions go through Foundry (keystore, see foundry.py); reads go through JSON-RPC (watch.py). Times: `*_ms` are
wall-clock milliseconds (time.time) when this script first saw each point; `block_ts` is the chain's own clock.
"""

import time

from v2math import demo_order
from watch import Scanner, to_int, wait_for, word

MAX_UINT = str(2**256 - 1)
SIG = {
    "placed": "OrderPlaced(uint256,address,bool,uint8,uint256,uint256,uint16)",
    "executed": "OrderExecuted(uint256,address,uint256,uint256,uint256)",
    "skipped": "OrderSkipped(uint256,uint8,uint256)",
    "sweep": "SweepRequested(uint256,uint256,uint256,uint256,uint256[])",
}


LEG_SEEN = {"rvm": "Lasna reacted", "callback": "callback landed on Base Sepolia"}


class LoopError(Exception):
    pass


def now_ms():
    return int(time.time() * 1000)


def order_id(receipt, book, placed_topic):
    """The order id (topic 1 of `OrderPlaced`) from a `place` receipt."""
    for lg in receipt.get("logs", []):
        if lg["address"].lower() == book.lower() and lg["topics"][0].lower() == placed_topic:
            return to_int(lg["topics"][1])
    raise LoopError(f"no OrderPlaced in {receipt.get('transactionHash')}")


def point(chain, log, seen_ms):
    block = to_int(log["blockNumber"])
    return {"tx": log["transactionHash"], "block": block, "block_ts": chain.block_ts(block), "seen_ms": seen_ms}


class Loop:
    """Holds the live addresses and config for repeated loops. `base`/`lasna` are watch.Chain objects."""

    def __init__(self, foundry, cfg, base, lasna, base_rpc, addrs, deployer, clock=now_ms, sleep=time.sleep):
        self.f, self.cfg, self.base, self.lasna, self.rpc = foundry, cfg, base, lasna, base_rpc
        self.a, self.me, self.clock, self.sleep = addrs, deployer, clock, sleep
        self.topic = {k: cfg["topics"][s].lower() for k, s in SIG.items()}

    def approvals(self):
        """token0 -> book (escrow), token0/token1 -> pool (price pushes). Max allowance, set once."""
        for token, spender in ((self.a["token0"], self.a["book"]), (self.a["token0"], self.a["pool"]),
                               (self.a["token1"], self.a["pool"])):
            have = int(self.f.call(self.rpc, token, "allowance(address,address)(uint256)", self.me, spender))
            if have < 2**255:
                self.f.send(self.rpc, token, "approve(address,uint256)", [spender, MAX_UINT])

    def reserves(self):
        return [int(self.f.call(self.rpc, self.a["pool"], f"reserve{i}()(uint112)")) for i in (0, 1)]

    def run(self, stop_loss, log=print):
        cfg, m = self.cfg, self.cfg["measure"]
        r0, r1 = self.reserves()
        o = demo_order(r0, r1, cfg["orders"], cfg["pool"]["fee_bps"], stop_loss)
        rec = {"kind": "stop-loss" if stop_loss else "take-profit", "trigger": str(o["trigger"])}
        placed = self.f.send_receipt(self.rpc, self.a["book"], "place(bool,uint8,uint128,uint256,uint16)",
                                     ["true", o["kind"], cfg["orders"]["demo_amount"], o["trigger"],
                                      cfg["orders"]["default_slippage_bps"]])
        rec["order_id"], rec["place_tx"] = order_id(placed, self.a["book"], self.topic["placed"]), placed["transactionHash"]
        log(f"  placed {rec['kind']} order {rec['order_id']}: {placed['transactionHash']}")
        # The reactive contract mirrors the order from OrderPlaced before it can trigger on the push.
        lasna_from = self.lasna.tip()
        rec["sent_ms"] = self.clock()
        push = self.f.send_receipt(self.rpc, self.a["pool"], "swap(bool,uint256,uint256,address)",
                                   [str(o["push_zero_for_one"]).lower(), o["push_amount"], 0, self.me])
        origin_seen = self.clock()
        origin_block = to_int(push["blockNumber"])
        rec["origin"] = {"tx": push["transactionHash"], "block": origin_block,
                         "block_ts": self.base.block_ts(origin_block), "seen_ms": origin_seen}
        log(f"  {rec['kind']} order {rec['order_id']}: push {push['transactionHash']}")
        rvm = Scanner(self.lasna, self.a["reactive"], [self.topic["sweep"], word(push["transactionHash"])], lasna_from)
        cb = Scanner(self.base, self.a["book"], [[self.topic["executed"], self.topic["skipped"]], word(rec["order_id"])],
                     origin_block)
        rec["rvm"], rec["callback"] = None, None
        timeout, every = float(m["callback_timeout_s"]), float(m["poll_interval_s"])
        scans = {"rvm": (self.lasna, rvm), "callback": (self.base, cb)}
        hits = {}

        def poll_both():
            # Both legs are polled every round, so a callback that lands before the Lasna log is seen keeps its time.
            for key, (chain, scan) in scans.items():
                if key not in hits:
                    found = scan.poll()
                    if found is not None:
                        hits[key] = found
                        rec[key] = point(chain, found, self.clock())
                        log(f"  {LEG_SEEN[key]}: {found['transactionHash']}")
            return True if len(hits) == len(scans) else None

        if wait_for(poll_both, timeout, every, sleep=self.sleep) is None:
            log(f"  incomplete after {timeout:.0f} s: seen {sorted(hits) or 'nothing'}")
            return rec
        found = hits["callback"]
        rec["callback"]["result"] = "executed" if found["topics"][0].lower() == self.topic["executed"] else "skipped"
        log(f"  rvm {rec['rvm']['tx']} -> callback {rec['callback']['tx']} ({rec['callback']['result']})")
        return rec
