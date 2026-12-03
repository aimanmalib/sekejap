"""Idempotent Sekejap deployment (scripts/deploy.sh). Pattern from the author's Pelita entry, rewritten for this plan.

Every step reads the chain first and does nothing when the state is already there, so a second run sends no
transaction. deployments/<chain>.json is rewritten atomically after every step, so an interrupted run resumes where
it stopped. `--kering` (dry run) prints the plan from config and touches no network and no key.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import plan as planmod  # noqa: E402
from common import ROOT, chain_pair, load_config, rpc_for, write_json  # noqa: E402


class DeployError(Exception):
    pass


def _addresses(args):
    return [str(a).lower() for a in args if str(a).startswith("0x")]


class Side:
    """One chain: its config, RPC and deployments file."""

    def __init__(self, name, chain, rpc, out_dir):
        self.name, self.chain, self.rpc = name, chain, rpc
        self.path = Path(out_dir) / f"{name}.json"
        self.data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        self.data.setdefault("chain_id", chain["chain_id"])
        self.data.setdefault("contracts", {})

    @property
    def contracts(self):
        return self.data["contracts"]

    def save(self):
        for key, rec in self.contracts.items():
            self.data[key] = rec["address"]
        write_json(self.path, self.data)


class Deployer:
    def __init__(self, foundry, cfg, rpcs, out_dir, verify=True, log=print):
        self.f, self.cfg, self.verify_on, self.log = foundry, cfg, verify, log
        react, dest = chain_pair(cfg)
        self.sides = {n: Side(n, cfg["chains"][n], rpcs[n], out_dir) for n in (react, dest)}
        self.react, self.dest = react, dest
        self.known, self.sent = {}, 0

    def run(self):
        self.known["deployer"] = self.f.address()
        if self.known["deployer"].lower() != self.cfg["deployer"]["address"].lower():
            raise DeployError(f"keystore address {self.known['deployer']} != config deployer address")
        for step in planmod.build(self.cfg, self.react, self.dest):
            getattr(self, "do_" + step["op"])(step)
        return self.sent

    def _fill(self, value):
        out = planmod.fill(value, self.known)
        if out.startswith("<"):
            raise DeployError(f"plan uses {value} before it is known")
        return out

    # --- steps -------------------------------------------------------------------------------------------------
    def do_check_chains(self, _step):
        """Refuse to touch any chain whose id differs from config (no mainnet by accident)."""
        for side in self.sides.values():
            got = self.f.chain_id(side.rpc)
            if got != side.chain["chain_id"]:
                raise DeployError(f"{side.name}: RPC chain id {got} != config {side.chain['chain_id']}")

    def do_contract(self, step):
        side, key, kind = self.sides[step["side"]], step["key"], step["kind"]
        want = [self._fill(a) for a in step["args"]]
        rec = side.contracts.get(key)
        if rec and rec["args"] == want and self.f.has_code(side.rpc, rec["address"]):
            self.log(f"= {side.name} {key} {rec['address']}")
            self.known[key] = rec["address"]
            return
        if rec:
            self.log(f"~ {side.name} {key}: constructor args changed or code gone; deploying a new one")
            side.data.setdefault("retired", []).append(dict(rec, key=key))
        expected = self.known.get(key)
        addr, tx = self.f.create(side.rpc, planmod.SPECS[kind][0], want, step.get("value_wei", 0))
        self.sent += 1
        side.contracts[key] = {"address": addr, "tx": tx, "block": self.f.receipt_block(side.rpc, tx), "kind": kind,
                               "args": want, "verified": False}
        side.save()
        self.log(f"+ {side.name} {key} {addr} tx {tx}")
        if expected and expected.lower() != addr.lower():
            self._retire_dependents(addr)
            raise DeployError(f"{key} landed at {addr}, predicted {expected}; the book trusting the prediction was "
                              "retired, run deploy.sh again")
        self.known[key] = addr

    def _retire_dependents(self, actual):
        dest = self.sides[self.dest]
        book = dest.contracts.pop("book", None)
        if book:
            dest.data.setdefault("retired", []).append(dict(book, key="book"))
            dest.data.pop("book", None)
            dest.save()

    def do_predict(self, step):
        """Reuse the deployed reactive contract while it still watches this pool and the book still trusts it;
        otherwise predict the next one from the deployer's Lasna nonce (the book is then redeployed too)."""
        side, key = self.sides[step["side"]], step["key"]
        rec, book = side.contracts.get(key), self.sides[self.dest].contracts.get("book")
        pool = self.known["pool"].lower()
        if rec and book and rec["args"][1].lower() == pool and book["args"][1].lower() == rec["address"].lower() \
                and self.f.has_code(side.rpc, rec["address"]):
            self.known[key] = rec["address"]
            self.log(f"= {side.name} {key} keeps {rec['address']}")
            return
        nonce = self.f.nonce(side.rpc, self.known["deployer"])
        self.known[key] = self.f.compute_address(self.known["deployer"], nonce)
        self.log(f"? {side.name} {key} predicted {self.known[key]} (nonce {nonce})")

    def do_approve(self, step):
        side = self.sides[step["side"]]
        token, spender = self._fill(step["token"]), self._fill(step["spender"])
        have = int(self.f.call(side.rpc, token, "allowance(address,address)(uint256)", self.known["deployer"], spender))
        if have >= int(step["amount"]):
            self.log(f"= {side.name} allowance {token} -> {spender}")
            return
        self._send(side, token, "approve(address,uint256)", [spender, step["amount"]], f"approve {token}")

    def do_liquidity(self, step):
        side, pool = self.sides[step["side"]], self._fill(step["pool"])
        if int(self.f.call(side.rpc, pool, "reserve0()(uint112)")) > 0:
            self.log(f"= {side.name} pool {pool} has liquidity")
            return
        self._send(side, pool, "addLiquidity(uint256,uint256)", step["amounts"], "addLiquidity")

    def do_fund(self, step):
        side, to = self.sides[step["side"]], self._fill(step["to"])
        have = self.f.balance(side.rpc, to)
        if have >= step["wei"]:
            self.log(f"= {side.name} {to} holds {have} wei")
            return
        self._send(side, to, None, [], f"fund {to} +{step['wei'] - have} wei", value_wei=step["wei"] - have)

    def do_verify(self, _step):
        if not self.verify_on:
            return
        for side in self.sides.values():
            for key, rec in side.contracts.items():
                if rec.get("verified"):
                    continue
                link = self._verify_one(side, key, rec)
                if not link:  # an explorer outage must not undo a finished deployment
                    continue
                rec["verified"], rec["source"] = True, link
                side.save()
                self.log(f"+ {side.name} {key} verified: {link}")

    def _verify_one(self, side, key, rec):
        """The chain's verifier, then each config `fallback` in turn (Blockscout rate-limits its API, and it shows a
        Sourcify match on the address page too). Returns the source link of the first that succeeds, else None."""
        contract, sig = planmod.SPECS[rec["kind"]]
        primary, cid = self.cfg["verifiers"][side.name], side.chain["chain_id"]
        for v in [primary, *primary.get("fallback", [])]:
            try:
                self.f.verify(rec["address"], contract, cid, sig, rec["args"], v["verifier"], v.get("verifier_url"))
            except Exception as e:
                self.log(f"! {side.name} {key} not verified by {v['verifier']}: {str(e).splitlines()[0]}")
                continue
            return v["link"].format(chain_id=cid, address=rec["address"])
        return None

    def _send(self, side, to, sig, args, label, value_wei=0):
        tx = self.f.send(side.rpc, to, sig, [str(a) for a in args], value_wei)
        self.sent += 1
        self.log(f"+ {side.name} {label} tx {tx}")
        return tx


def dry_run(cfg, out=print):
    """Prints the plan with what config already knows (deployer address); no RPC, no keystore."""
    react, dest = chain_pair(cfg)
    known = {"deployer": cfg["deployer"]["address"]}
    for i, step in enumerate(planmod.build(cfg, react, dest), 1):
        out(f"{i:2d}. {planmod.describe(step, known)}")
    return 0


def main(argv=None):
    import argparse

    from foundry import Foundry, auth_from_env

    ap = argparse.ArgumentParser(description="Deploy Sekejap (idempotent). RPCs: SEKEJAP_RPC_<CHAIN> overrides config.")
    ap.add_argument("--out", default=str(ROOT / "deployments"), help="folder for <chain>.json")
    ap.add_argument("--no-verify", action="store_true", help="skip source verification")
    ap.add_argument("--kering", "--dry-run", dest="dry", action="store_true",
                    help="print the transaction plan; no network, no key")
    a = ap.parse_args(argv)
    cfg = load_config()
    if a.dry:
        return dry_run(cfg)
    rpcs = {n: rpc_for(n, c) for n, c in cfg["chains"].items()}
    d = Deployer(Foundry(auth_from_env(cfg["deployer"]["account"]), cwd=ROOT), cfg, rpcs, a.out,
                 verify=not a.no_verify)
    try:
        sent = d.run()
    except Exception as e:
        print(f"deploy: FAILED: {e}", file=sys.stderr)
        return 1
    print(f"deploy: OK ({sent} transactions sent; files in {a.out})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
