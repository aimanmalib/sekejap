<p align="center"><img src="brand/logo-512.png" width="112" height="112" alt="Sekejap"></p>

<h1 align="center">Sekejap</h1>

<p align="center"><a href="LICENSE"><img src="https://img.shields.io/badge/licence-MIT-f2b84b" alt="Licence: MIT"></a> <img src="https://img.shields.io/badge/network-testnet%20only-3a4a60" alt="Testnet only"></p>

<p align="center"><b>Stop orders that fire in a moment.</b> · <i>Pesanan henti yang tercetus sekejap.</i><br>
Built in Malaysia by <a href="https://aimanmalib.com">Aiman Malib</a> · <a href="https://sasateguh.com">Sasa Teguh</a></p>

<!-- sekejap:head -->
<p align="center">▶︎ <a href="https://youtu.be/ISTUlPnQxDk"><b>demo video, 91 s</b></a> (<a href="https://github.com/aimanmalib/sekejap/releases/download/v1.0.0/sekejap-demo.mp4">MP4</a>) · <a href="#how-it-works">How it works</a> · <a href="#measured-loop">Measured loop</a> · <a href="#run-it">Run it</a> · <a href="#limits">Limits</a> · <a href="docs/hantar/sekejap-deck.pdf">Judge deck (PDF)</a> · <a href="docs/decisions/">Decisions</a> · <a href="README.ms.md">Bahasa Melayu</a></p>

<p align="center"><a href="https://youtu.be/ISTUlPnQxDk"><img src="https://i.ytimg.com/vi/ISTUlPnQxDk/maxresdefault.jpg" width="640" alt="Sekejap demo video"></a></p>
<!-- /sekejap:head -->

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

## Judges in 2 minutes

<!-- sekejap:judges -->
No wallet, no install, nothing to fund. 20 of 20 measured loops complete; median full loop
1.0 s by Base Sepolia block timestamps, 5.2 s as a user waits it (swap sent → sale seen).

1. **One loop on the explorers** (30 s): stop-loss order #2: [swap on Base Sepolia](https://base-sepolia.blockscout.com/tx/0x8a34861653c79c31370829e061907c7e1b4d16e28ed2ee50f592c6017eb6b79e) → [reactive tx on Lasna](https://lasna.reactscan.net/tx/0x50b87ba26d1fce8e45cbf373732df7450d492e31c49479ed010465f1e147cb17) → [sale on Base Sepolia](https://base-sepolia.blockscout.com/tx/0x412ff1f279a002af7378b37d2596d220e8b53b007d2dc0c75edf552490390755).
2. **Every loop, raw** (30 s): [`docs/evidence/latency.md`](docs/evidence/latency.md) lists each loop's timestamps and three hashes, and its
   summary table is computed from those records.
3. **The two functions that close the loop** (30 s): `react` in [SekejapReactive.sol](src/SekejapReactive.sol) and
   `sweep` in [StopBook.sol](src/StopBook.sol).
4. **The judge deck** (30 s): problem, loop, numbers, [PDF](docs/hantar/sekejap-deck.pdf).

With more time, `bash scripts/gerbang-ujian.sh` runs every test offline, without keys ([Run it](#run-it)).
<!-- /sekejap:judges -->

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
20 complete loops out of 20 run on Base Sepolia and Reactive Lasna, each from the swap that
moved the price through an order's level to the callback that sold it. Chain clock (block timestamps, exact to ±1 s):

| Leg | min | p50 | p95 | max |
|---|---:|---:|---:|---:|
| Base Sepolia swap → Lasna reactive tx | -2.0 s | 0 ms | 0 ms | 0 ms |
| Lasna reactive tx → Base Sepolia callback | 1.0 s | 2.0 s | 2.0 s | 2.0 s |
| Full loop: swap → callback | 0 ms | 1.0 s | 2.0 s | 2.0 s |

Cross-chain rows compare two clocks: a Lasna block was stamped up to 2.0 s *before* the Base Sepolia block it reacted to, which is impossible in real time, so those two rows carry that much clock offset. The full-loop row starts and ends on Base Sepolia, one clock, and has no offset.

Full loop as a user waits it, from sending the swap to seeing the sale on the measuring machine: median
5.2 s, p95 6.7 s. Every loop with its three transaction hashes:
[`docs/evidence/latency.md`](docs/evidence/latency.md).
<!-- /sekejap:measured -->

## Why it needs Reactive Omni

<!-- sekejap:why-omni -->
Base Sepolia now produces a block every 200 ms. On a chain that fast, most of a stop order's delay is the
watcher, not the chain: an off-chain bot adds its polling interval, its node round trips and its signing queue, and it
stops when its server does. Sekejap has no bot. Reactive Network carries the pool's `Sync` log from Base Sepolia to the
reactive contract on Lasna, and carries the callback from Lasna back to Base Sepolia. End to end, by Base Sepolia's
own block timestamps, swap block → sale block: median 1.0 s, worst 2.0 s; as a user
waits it, median 5.2 s. We quote the loop whole, not leg by leg: Lasna stamps blocks on its own clock,
and in 6 of 20 loops the public Lasna RPC showed the reactive transaction only after the sale was already on Base
Sepolia. The reactive side reads only the V2 `Sync` event, so the same contract can watch any V2
pair the Reactive Network follows, without a server per pool.
<!-- /sekejap:why-omni -->

## Deployed contracts

<!-- sekejap:contracts -->
| Contract | Chain | Address |
|---|---|---|
| SekejapReactive | Reactive Lasna | [`0x63A7F1f9399b4c55601F44F3E6D8232494d2f325`](https://repo.sourcify.dev/5318007/0x63A7F1f9399b4c55601F44F3E6D8232494d2f325) |
| Test token SKA | Base Sepolia | [`0x109e3088B274df34bdA07254439a66156BF9D541`](https://base-sepolia.blockscout.com/address/0x109e3088B274df34bdA07254439a66156BF9D541?tab=contract) |
| Test token SKB | Base Sepolia | [`0x75d8327d40625E1aDF742cb9e979A39208Fe4b05`](https://base-sepolia.blockscout.com/address/0x75d8327d40625E1aDF742cb9e979A39208Fe4b05?tab=contract) |
| SekejapPool (V2-style pool) | Base Sepolia | [`0xD126A2e3D37557D438783bc86a9d2BE756bD7dD7`](https://repo.sourcify.dev/84532/0xD126A2e3D37557D438783bc86a9d2BE756bD7dD7) |
| StopBook (orders + sweep) | Base Sepolia | [`0x529d338166668a67E494573414C33b37F0371A3C`](https://repo.sourcify.dev/84532/0x529d338166668a67E494573414C33b37F0371A3C) |
<!-- /sekejap:contracts -->

## Transactions showing the full loop

<!-- sekejap:loop-hashes -->
Stop-loss order #2:
1. Swap that moves the price (Base Sepolia): https://base-sepolia.blockscout.com/tx/0x8a34861653c79c31370829e061907c7e1b4d16e28ed2ee50f592c6017eb6b79e
2. Reactive transaction (Lasna): https://lasna.reactscan.net/tx/0x50b87ba26d1fce8e45cbf373732df7450d492e31c49479ed010465f1e147cb17
3. Callback that sells the order (Base Sepolia): https://base-sepolia.blockscout.com/tx/0x412ff1f279a002af7378b37d2596d220e8b53b007d2dc0c75edf552490390755

Take-profit order #3:
1. Swap that moves the price (Base Sepolia): https://base-sepolia.blockscout.com/tx/0xc56c444915ffd3a86d7223c8bf3e739b4c410fc03475e82f0bac0d0bfea09517
2. Reactive transaction (Lasna): https://lasna.reactscan.net/tx/0xc1c55474b3915961ccf4ea08d13630e0fa2b15dea6f2b7dec14173e552d3ec25
3. Callback that sells the order (Base Sepolia): https://base-sepolia.blockscout.com/tx/0xb8ddc90146beae81ff36badf0c09c9273d64a1083b6654867b3ec5c125a499d6

Stop-loss order #4:
1. Swap that moves the price (Base Sepolia): https://base-sepolia.blockscout.com/tx/0x570b1c422cd89733e1f87fbd9920c695cadf238af8da2add496566b2be19edc9
2. Reactive transaction (Lasna): https://lasna.reactscan.net/tx/0x12a58feace64063fd818872860e78332de5288b97245ea3c015f6c18b2fd35f6
3. Callback that sells the order (Base Sepolia): https://base-sepolia.blockscout.com/tx/0x019cc3c895ee8a1e439a7f66e02a3392be477fa1e1c0ccbdbacc51a1127ed064
<!-- /sekejap:loop-hashes -->

## Status

Built during the Reactive Omni Buildathon. The contracts are deployed on Base Sepolia and Reactive Lasna, and the
measured series above ran against them. The four sections above are filled by `scripts/readme.py` from
`docs/evidence/` and `deployments/`, written by the scripts in this repository, so anyone can run them again; this
README never quotes a number the evidence cannot reproduce. Changes are listed in [CHANGELOG.md](CHANGELOG.md).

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

`scripts/gerbang-ujian.sh` is the one gate for local runs and [CI](.github/workflows/ci.yml). It checks shell syntax and Solidity formatting,
builds the contracts, runs the Foundry tests (fork tests excluded) and the Python tests, which pin the shape of the
configuration, the latency statistics on known fixtures and the generated README, form and film text. It needs no network and no keys.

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

An AI coding agent (Claude Code) wrote the contracts, tests, scripts and this README under rules I set. The wallets are
mine. Every measured number comes from scripts in this
repository that read the chain.

## Licence

[MIT](LICENSE) © 2026 Muhammad Aiman.

Contributions: [CONTRIBUTING.md](CONTRIBUTING.md) · security reports: [SECURITY.md](SECURITY.md) ·
[code of conduct](.github/CODE_OF_CONDUCT.md).
