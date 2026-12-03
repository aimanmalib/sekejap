"""scripts/deploy.sh against a fake Foundry that keeps chain state: full plan once, nothing on the second run, the
reactive address predicted from the Lasna nonce, a missed prediction retires the book, and wrong chains are refused."""

import copy
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "lib"))

import deployer  # noqa: E402
from common import load_config  # noqa: E402

ME = "0x4Bc8AcBeE5E43fED77F49B566f149A5dFB1d52f0"


class ChainFoundry:
    """Fake forge/cast with state: code, nonces, allowances, reserves, balances per RPC."""

    def __init__(self, cfg, skew=0):
        self.ids = {c["rpc"]: c["chain_id"] for c in cfg["chains"].values()}
        self.code, self.nonce_, self.state, self.txs = set(), {r: 0 for r in self.ids}, {}, []
        self.skew = skew  # extra Lasna transactions sneaking in between prediction and deployment

    def _addr(self, rpc, n):
        return "0x" + format(self.ids[rpc] * 1000 + n, "040x")

    def address(self):
        return ME

    def chain_id(self, rpc):
        return self.ids[rpc]

    def has_code(self, rpc, a):
        return (rpc, a.lower()) in self.code

    def nonce(self, rpc, a):
        return self.nonce_[rpc]

    def compute_address(self, me, n):
        return self._addr(next(r for r, i in self.ids.items() if i == 5318007), int(n))

    def balance(self, rpc, a):
        return self.state.get((rpc, a.lower(), "bal"), 0)

    def call(self, rpc, to, sig, *args):
        return str(self.state.get((rpc, to.lower(), sig, *args), 0))

    def receipt_block(self, rpc, tx):
        return 1

    def create(self, rpc, contract, args, value_wei=0):
        if self.ids[rpc] == 5318007:
            self.nonce_[rpc] += self.skew
        addr = self._addr(rpc, self.nonce_[rpc])
        self.nonce_[rpc] += 1
        self.code.add((rpc, addr.lower()))
        self.txs.append(("create", contract))
        return addr, "0x" + "c" * 64

    def send(self, rpc, to, sig=None, args=(), value_wei=0):
        self.nonce_[rpc] += 1
        self.txs.append(("send", sig))
        if sig == "approve(address,uint256)":
            self.state[(rpc, to.lower(), "allowance(address,address)(uint256)", ME, args[0])] = int(args[1])
        elif sig == "addLiquidity(uint256,uint256)":
            self.state[(rpc, to.lower(), "reserve0()(uint112)")] = int(args[0])
        elif sig is None:
            key = (rpc, to.lower(), "bal")
            self.state[key] = self.state.get(key, 0) + value_wei
        return "0x" + "5" * 64


class FlakyExplorer(ChainFoundry):
    """Blockscout refuses (rate limit), Sourcify accepts."""

    def verify(self, address, contract, chain_id, sig, args, verifier, url=None):
        self.txs.append(("verify", verifier))
        if verifier == "blockscout":
            raise RuntimeError("Too many requests\nmore context")


class Deploy(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config()
        self.rpcs = {n: c["rpc"] for n, c in self.cfg["chains"].items()}
        self.out = tempfile.TemporaryDirectory()
        self.addCleanup(self.out.cleanup)

    def deploy(self, f, cfg=None):
        return deployer.Deployer(f, cfg or self.cfg, self.rpcs, self.out.name, verify=False, log=lambda *_: None)

    def test_second_run_sends_nothing(self):
        f = ChainFoundry(self.cfg)
        first = self.deploy(f).run()
        kinds = [c.split(":")[1] for op, c in f.txs if op == "create"]
        self.assertEqual(kinds, ["TestToken", "TestToken", "SekejapPool", "StopBook", "SekejapReactive"])
        self.assertEqual(first, 10)  # 5 contracts, 2 approvals, liquidity, 2 fundings
        self.assertEqual(self.deploy(f).run(), 0)

    def test_verification_falls_back_to_sourcify(self):
        f = FlakyExplorer(self.cfg)
        d = deployer.Deployer(f, self.cfg, self.rpcs, self.out.name, verify=True, log=lambda *_: None)
        d.run()
        book = d.sides["base-sepolia"].contracts["book"]
        self.assertTrue(book["verified"])
        self.assertEqual(book["source"], f"https://repo.sourcify.dev/84532/{book['address']}")
        self.assertIn(("verify", "blockscout"), f.txs)

    def test_book_trusts_the_reactive_contract(self):
        f = ChainFoundry(self.cfg)
        d = self.deploy(f)
        d.run()
        book = d.sides["base-sepolia"].contracts["book"]
        self.assertEqual(book["args"][1].lower(), d.sides["lasna"].contracts["reactive"]["address"].lower())
        self.assertEqual(book["args"][0], self.cfg["chains"]["base-sepolia"]["callback_proxy"])

    def test_missed_prediction_retires_the_book_and_rerun_heals(self):
        f = ChainFoundry(self.cfg, skew=1)
        with self.assertRaises(deployer.DeployError):
            self.deploy(f).run()
        f.skew = 0
        d = self.deploy(f)
        d.run()
        book = d.sides["base-sepolia"]
        self.assertEqual(book.data["retired"][0]["key"], "book")
        self.assertEqual(book.contracts["book"]["args"][1].lower(), d.sides["lasna"].contracts["reactive"]["address"])

    def test_wrong_chain_is_refused_before_any_transaction(self):
        f = ChainFoundry(self.cfg)
        f.ids[self.rpcs["base-sepolia"]] = 8453  # Base mainnet
        with self.assertRaises(deployer.DeployError):
            self.deploy(f).run()
        self.assertEqual(f.txs, [])

    def test_keystore_must_be_the_configured_deployer(self):
        cfg = copy.deepcopy(self.cfg)
        cfg["deployer"]["address"] = "0x" + "1" * 40
        with self.assertRaises(deployer.DeployError):
            self.deploy(ChainFoundry(cfg), cfg).run()

    def test_dry_run_prints_the_plan_without_network(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(deployer.main(["--kering"]), 0)
        text = buf.getvalue()
        self.assertEqual(len(text.strip().splitlines()), 13)
        self.assertIn("predict reactive address", text)
        self.assertIn(self.cfg["chains"]["base-sepolia"]["callback_proxy"], text)


if __name__ == "__main__":
    unittest.main()
