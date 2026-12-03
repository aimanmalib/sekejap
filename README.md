<p align="center"><img src="brand/logo-512.png" width="112" height="112" alt="Sekejap"></p>

<h1 align="center">Sekejap</h1>

<p align="center"><a href="LICENSE"><img src="https://img.shields.io/badge/licence-MIT-f2b84b" alt="Licence: MIT"></a> <img src="https://img.shields.io/badge/network-testnet%20only-3a4a60" alt="Testnet only"></p>

<p align="center"><b>Stop orders that fire in a moment.</b> · <i>Pesanan henti yang tercetus sekejap.</i><br>
<a href="#how-it-works">How it works</a> · <a href="#measured-loop">Measured loop</a> · <a href="#run-it">Run it</a> · <a href="#limits">Limits</a> · <a href="docs/decisions/">Decisions</a> · <a href="README.ms.md">Bahasa Melayu</a> · Built in Malaysia by Aiman Malib · Sasa Teguh</p>

<p align="center"><img src="docs/media/loop.svg" width="840" alt="The Sekejap loop: a swap on Base Sepolia emits Sync, the reactive contract on Lasna sees the price cross a stop, and a callback sells the order on Base Sepolia"></p>

A stop-loss is only as good as the seconds between the price crossing your level and the sale. On most chains
that gap is filled by an off-chain bot: a server that polls a node, decides, signs and sends. If the bot is slow,
rate-limited, out of gas or simply offline, the order is a promise nobody keeps, and the price keeps moving.

Sekejap moves that watcher on-chain. A reactive contract on Reactive Lasna subscribes to the `Sync` event of a
Uniswap V2-style pool on Base Sepolia. Every swap that changes the reserves reaches it as a log. When the new price
crosses the nearest stop-loss or take-profit level in the order book, it emits a callback, and Reactive Network
delivers that callback to the order book contract on Base Sepolia, which sells the position. No server, no keeper
key, no cron. "Sekejap" is Malay for "in a moment".

The track this entry targets is called «Every Second Counts», so the claim we have to earn is a number: how many
seconds from the swap that moves the price to the sale that protects the position. Sekejap measures every leg of
that loop and publishes the raw timestamps and transaction hashes, not only a median.

## How it works

<p align="center"><img src="docs/media/trigger.svg" width="840" alt="How an order triggers: a stop-loss sells when the pool price falls through its level, a take-profit sells when the price rises through its level; between the two nothing happens and nothing is billed"></p>

Three contracts make up the loop:

- **SekejapPool** (Base Sepolia) is a small constant-product pool with the same `Sync(uint112,uint112)` event
  signature as a Uniswap V2 pair. Because the reactive side only reads that event, it works with any V2 pair, not
  just ours.
- **StopBook** (Base Sepolia) holds the orders. Placing or cancelling an order emits an event the reactive contract
  also follows. `sweep` can only be called by the Reactive callback proxy on behalf of our own reactive contract,
  checks the pool price again on-chain before it sells, and enforces a minimum output so a sale never fills worse
  than the owner allowed. A sweep handles a bounded number of orders so it always fits in one callback.
- **SekejapReactive** (Reactive Lasna) keeps the nearest stop and take levels in its own state. A `Sync` that does
  not cross a level does nothing, so it costs nothing beyond the reaction itself. A crossing emits exactly one
  callback.

The measurer records four wall-clock and block timestamps per loop: swap sent, `Sync` mined on Base Sepolia, reactive
transaction on Lasna, callback mined on Base Sepolia. Base Sepolia now produces a block every 200 ms, so every timer
and deadline in this project uses timestamps, never block counts.

## Measured loop

<!-- sekejap:measured -->
⟨pending: scripts/measure.py has not run⟩ complete loops out of ⟨pending: scripts/measure.py has not run⟩ run on Base Sepolia and Reactive Lasna, each from the swap that
moved the price through an order's level to the callback that sold it. Chain clock (block timestamps, exact to ±1 s):

⟨pending: scripts/measure.py has not run⟩

Full loop as a user waits it, from sending the swap to seeing the sale on the measuring machine: median
⟨pending: scripts/measure.py has not run⟩, p95 ⟨pending: scripts/measure.py has not run⟩. Every loop with its three transaction hashes:
⟨pending: scripts/measure.py writes the per-loop evidence file⟩.
<!-- /sekejap:measured -->

## Why it needs Reactive Omni

<!-- sekejap:why-omni -->
Base Sepolia now produces a block every 200 ms. On a chain that fast, most of a stop order's delay is the
watcher, not the chain: an off-chain bot adds its polling interval, its node round trips and its signing queue, and it
stops when its server does. Sekejap has no bot. Reactive Network carries the pool's `Sync` log from Base Sepolia to the
reactive contract on Lasna, and carries the callback from Lasna back to Base Sepolia. Medians by block timestamps:
swap → reactive transaction ⟨pending: scripts/measure.py has not run⟩, reactive transaction → sale ⟨pending: scripts/measure.py has not run⟩, full
loop ⟨pending: scripts/measure.py has not run⟩. The reactive side reads only the V2 `Sync` event, so the same contract can watch any V2
pair the Reactive Network follows, without a server per pool.
<!-- /sekejap:why-omni -->

## Deployed contracts

<!-- sekejap:contracts -->
⟨pending: deployments/ is empty until scripts/deploy.sh runs⟩
<!-- /sekejap:contracts -->

## Transactions showing the full loop

<!-- sekejap:loop-hashes -->
⟨pending: no complete loop in docs/evidence/latency.json yet⟩
<!-- /sekejap:loop-hashes -->

## Status

Built during the Reactive Omni Buildathon. The contracts, the deployment script and the loop measurer are written and
tested offline. The four sections above are filled by `scripts/readme.py` from `docs/evidence/` and `deployments/`,
written by the scripts in this repository, so anyone can run them again. A «pending» mark means the live run has not
produced that value yet; this README never quotes a number the evidence cannot reproduce.

## Run it

You need [Foundry](https://getfoundry.sh) and Python 3.10 or later (standard library only).

```sh
git clone --recurse-submodules https://github.com/aimanmalib/sekejap
cd sekejap
bash scripts/gerbang-ujian.sh
bash scripts/deploy.sh --kering    # print the deployment plan; no network, no key
```

With a funded Foundry keystore (`cast wallet import sekejap`), `bash scripts/deploy.sh` deploys both sides
(idempotent), `python3 scripts/loop.py` runs one stop-loss loop and prints its three transactions, and
`python3 scripts/measure.py` runs the measured series into `docs/evidence/latency.{json,md}`. How the legs are
timed: [decision 0004](docs/decisions/0004-deploy-and-latency-scripts.md). `python3 scripts/readme.py` then refreshes the
figures in this README ([decision 0007](docs/decisions/0007-readme-figures-from-evidence.md)).

## Tests

`scripts/gerbang-ujian.sh` is the one gate for local runs and CI. It checks shell syntax and Solidity formatting,
builds the contracts, runs the Foundry tests (fork tests excluded) and the Python tests, which pin the shape of the
configuration and, as the scripts land, the latency statistics on known fixtures. It needs no network and no keys.

Every address, RPC endpoint and threshold lives in
`config/sekejap.json`; scripts read it and contracts receive the values as constructor arguments.

## Limits

- Testnets only: Base Sepolia and Reactive Lasna. Nothing here has been audited; do not point it at real funds.
- The pool is a minimal test pool with two test tokens, so prices move when we push them, not with a real market.
- A reactive loop is fast, not instant. The order sells at the pool price when the callback lands, which can be
  worse than the level; the minimum output protects the owner, and an order that would fill below it stays open.
- Unichain Sepolia is out of scope for now.

## Credits

The design follows the public stop-order demos in
[Reactive-Network/reactive-smart-contract-demos](https://github.com/Reactive-Network/reactive-smart-contract-demos)
(inspired by, no code copied). Contracts inherit from
[reactive-lib-omni](https://github.com/Reactive-Network/reactive-lib-omni) and test with
[forge-std](https://github.com/foundry-rs/forge-std), both pinned as submodules. See
[decision 0001](docs/decisions/0001-scaffold-references-licence-language.md).

## AI disclosure

An AI coding agent (Claude Code) wrote the contracts, tests, scripts and this README under rules I set, and I review
what it builds before anything is submitted. The wallets are mine. Every measured number will come from scripts in
this repository that read the chain.

## Licence

[MIT](LICENSE) © 2026 Muhammad Aiman.
