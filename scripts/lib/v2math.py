"""Integer mirrors of SekejapPool.getAmountOut / price and StopBook.minOut (same rounding as the contracts).

The demo loop uses them to choose a trigger and the size of the price push before spending any gas; the tests use them
to prove the demo numbers in config produce a sale rather than a slippage skip.
"""

E18 = 10**18


def amount_out(r_in, r_out, amount_in, fee_bps):
    with_fee = amount_in * (10_000 - fee_bps)
    return with_fee * r_out // (r_in * 10_000 + with_fee)


def price(r_in, r_out):
    """Input-side price in output units, 1e18-scaled (SekejapPool.price)."""
    return r_out * E18 // r_in


def min_out(amount_in, trigger, slippage_bps):
    return amount_in * trigger * (10_000 - slippage_bps) // (E18 * 10_000)


def push_for(r_in, r_out, push_bps, fee_bps):
    """Smallest sale of the input token (1-token steps of a binary search) that moves the input token's price down
    by `push_bps`. Selling token1 into the pool pushes token0's price up by roughly the same amount."""
    target = price(r_in, r_out) * (10_000 - push_bps) // 10_000
    lo, hi = 0, r_in
    while hi - lo > E18:
        mid = (lo + hi) // 2
        out = amount_out(r_in, r_out, mid, fee_bps)
        if price(r_in + mid, r_out - out) <= target:
            hi = mid
        else:
            lo = mid
    return hi


def demo_order(r0, r1, orders, fee_bps, stop_loss):
    """The demo order for one loop, selling token0: a stop-loss `demo_stop_offset_bps` below the current price
    (pushed down by selling token0) or a take-profit the same distance above (pushed up by selling token1).

    Returns {"kind": 0|1, "trigger", "push_zero_for_one", "push_amount"}; kind follows StopBook.Kind."""
    p, off, push = price(r0, r1), int(orders["demo_stop_offset_bps"]), int(orders["demo_push_bps"])
    if stop_loss:
        return {"kind": 0, "trigger": p * (10_000 - off) // 10_000, "push_zero_for_one": True,
                "push_amount": push_for(r0, r1, push, fee_bps)}
    return {"kind": 1, "trigger": p * (10_000 + off) // 10_000, "push_zero_for_one": False,
            "push_amount": push_for(r1, r0, push, fee_bps)}


def after_swap(r0, r1, zero_for_one, amount_in, fee_bps):
    """Reserves after a swap (the pool keeps the fee in its reserves, as in V2)."""
    if zero_for_one:
        out = amount_out(r0, r1, amount_in, fee_bps)
        return r0 + amount_in, r1 - out
    out = amount_out(r1, r0, amount_in, fee_bps)
    return r0 - out, r1 + amount_in
