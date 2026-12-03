"""Latency arithmetic for measured loops (pure functions, no I/O).

A loop has three on-chain points: the origin swap on Base Sepolia (its `Sync`), the reactive transaction on Lasna
(`SweepRequested`, which carries the origin tx hash) and the callback on Base Sepolia (`OrderExecuted`). Each point has
a block timestamp (seconds, the chain's own clock) and the wall-clock millisecond at which this script first saw it.
"""

import math

BLOCK_LEGS = (("origin_to_rvm", "origin", "rvm"), ("rvm_to_callback", "rvm", "callback"),
              ("origin_to_callback", "origin", "callback"))
WALL_LEGS = (("send_to_origin", "sent", "origin"), ("origin_to_rvm", "origin", "rvm"),
             ("rvm_to_callback", "rvm", "callback"), ("send_to_callback", "sent", "callback"))


def legs(loop):
    """{"block_ms": {...}, "wall_ms": {...}} for one loop record (see measure.py for the record shape)."""
    ts = {k: loop[k]["block_ts"] for k in ("origin", "rvm", "callback")}
    seen = {"sent": loop["sent_ms"], **{k: loop[k]["seen_ms"] for k in ("origin", "rvm", "callback")}}
    return {
        "block_ms": {name: (ts[b] - ts[a]) * 1000 for name, a, b in BLOCK_LEGS},
        "wall_ms": {name: seen[b] - seen[a] for name, a, b in WALL_LEGS},
    }


def percentile(values, p):
    """Nearest-rank percentile: the smallest value with at least p % of the values at or below it."""
    if not values:
        raise ValueError("no values")
    ordered = sorted(values)
    rank = max(1, math.ceil(p / 100 * len(ordered)))
    return ordered[rank - 1]


def summary(values, percentiles):
    out = {"n": len(values), "min": min(values), "max": max(values)}
    out.update({f"p{p}": percentile(values, p) for p in percentiles})
    return out


def complete(loop):
    """A loop counts when all three points were seen and the callback sold the order."""
    return all(loop.get(k) for k in ("origin", "rvm", "callback")) and loop["callback"].get("result") == "executed"


def summarise(loops, percentiles):
    """Per-leg statistics over the complete loops, plus counts of the loops that are not."""
    done = [lg for lg in map(lambda lp: legs(lp) if complete(lp) else None, loops) if lg]
    stats = {"loops": len(loops), "complete": len(done), "incomplete": len(loops) - len(done)}
    for clock in ("block_ms", "wall_ms"):
        names = [n for n, *_ in (BLOCK_LEGS if clock == "block_ms" else WALL_LEGS)]
        stats[clock] = {n: summary([d[clock][n] for d in done], percentiles) for n in names} if done else {}
    return stats
