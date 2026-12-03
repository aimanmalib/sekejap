"""The deployment plan as data (no network): what `scripts/deploy.sh` does, in order, and what `--kering` prints.

Values in `{braces}` are filled in while the plan runs: `{deployer}` from the keystore, contract keys from the
addresses deployed (or found in deployments/) earlier in the same plan. Order follows ADR 0002 §6: the book trusts
one reactive contract, so that contract's Lasna address is predicted from the deployer's Lasna nonce first.
"""

import re

from foundry import to_wei

SPECS = {
    "token": ("src/TestToken.sol:TestToken", "constructor(string,string,uint256,address)"),
    "pool": ("src/SekejapPool.sol:SekejapPool", "constructor(address,address,uint256)"),
    "book": ("src/StopBook.sol:StopBook", "constructor(address,address,address,uint256)"),
    "reactive": (
        "src/SekejapReactive.sol:SekejapReactive",
        "constructor(uint256,address,address,uint64,uint256,uint256,uint256)",
    ),
}
PLACEHOLDER = re.compile(r"^\{([a-z0-9_]+)\}$")


def build(cfg, react, dest):
    """Ordered steps for one deployment. `react`/`dest` are chain names in cfg["chains"]."""
    d, pool, orders, funding = cfg["chains"][dest], cfg["pool"], cfg["orders"], cfg["funding"]
    t0, t1 = pool["tokens"]
    steps = [
        {"op": "check_chains"},
        {"op": "contract", "side": dest, "key": "token0", "kind": "token",
         "args": [t0["name"], t0["symbol"], pool["token_supply"], "{deployer}"]},
        {"op": "contract", "side": dest, "key": "token1", "kind": "token",
         "args": [t1["name"], t1["symbol"], pool["token_supply"], "{deployer}"]},
        {"op": "contract", "side": dest, "key": "pool", "kind": "pool", "args": ["{token0}", "{token1}", pool["fee_bps"]]},
        {"op": "approve", "side": dest, "token": "{token0}", "spender": "{pool}", "amount": pool["initial_reserve0"]},
        {"op": "approve", "side": dest, "token": "{token1}", "spender": "{pool}", "amount": pool["initial_reserve1"]},
        {"op": "liquidity", "side": dest, "pool": "{pool}",
         "amounts": [pool["initial_reserve0"], pool["initial_reserve1"]]},
        {"op": "predict", "side": react, "key": "reactive"},
        {"op": "contract", "side": dest, "key": "book", "kind": "book",
         "args": [d["callback_proxy"], "{reactive}", "{pool}", orders["max_per_sweep"]]},
        {"op": "contract", "side": react, "key": "reactive", "kind": "reactive",
         "args": [d["chain_id"], "{pool}", "{book}", d["callback_gas_limit"], orders["max_per_sweep"],
                  orders["max_watched"], orders["retry_after_s"]],
         "value_wei": to_wei(funding["reactive_lreact"])},
        {"op": "fund", "side": react, "to": "{reactive}", "wei": to_wei(funding["reactive_lreact"])},
        {"op": "fund", "side": dest, "to": "{book}", "wei": to_wei(funding["book_eth"])},
        {"op": "verify"},
    ]
    return steps


def fill(value, known):
    """Replaces a `{name}` placeholder with known[name]; unknown names stay as `<name>` (dry run)."""
    m = PLACEHOLDER.match(str(value))
    if not m:
        return str(value)
    return known.get(m.group(1), f"<{m.group(1)}>")


def describe(step, known):
    """One human line per step, for `--kering` and the run log."""
    f = lambda v: fill(v, known)  # noqa: E731
    op = step["op"]
    if op == "check_chains":
        return "read chain ids of every RPC; refuse any chain whose id differs from config"
    if op == "contract":
        contract, sig = SPECS[step["kind"]]
        value = f" value {step['value_wei']} wei" if step.get("value_wei") else ""
        return f"{step['side']}: forge create {contract} {sig} args [{', '.join(f(a) for a in step['args'])}]{value}"
    if op == "approve":
        return f"{step['side']}: {f(step['token'])}.approve({f(step['spender'])}, {step['amount']}) if allowance lower"
    if op == "liquidity":
        return f"{step['side']}: {f(step['pool'])}.addLiquidity({', '.join(map(str, step['amounts']))}) if reserves are 0"
    if op == "predict":
        return f"{step['side']}: predict {step['key']} address = cast compute-address <deployer> --nonce <Lasna nonce>"
    if op == "fund":
        return f"{step['side']}: top up {f(step['to'])} to {step['wei']} wei by plain transfer"
    if op == "verify":
        return "verify sources (Blockscout on Base Sepolia, Sourcify on Lasna) unless --no-verify"
    raise ValueError(f"unknown step {op}")
