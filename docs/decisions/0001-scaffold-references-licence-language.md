# 0001 — Scaffold, references, licences and README language

Status: accepted · 2026-12-03

## Context

Sekejap is a stop-loss / take-profit guard for Uniswap V2-style pools on Base Sepolia, triggered by a reactive
contract on Reactive Lasna, built for the Reactive Omni Buildathon track «Every Second Counts». The rules ask for
work built during the event; prior work may come in as a dependency only.

## Decisions

1. **Toolchain.** Foundry (`solc 0.8.29`, `evm_version = cancun`), same settings as the author's earlier entry
   Pelita so both entries build with one toolchain. Dependencies are git submodules pinned to exact commits:
   - `lib/forge-std` — foundry-rs/forge-std `620536f` (v1.16.1), MIT/Apache-2.0.
   - `lib/reactive-lib-omni` — Reactive-Network/reactive-lib-omni `3ade0dc` (v0.1.0). The repository has no
     licence file and its sources carry `SPDX-License-Identifier: UNLICENSED`; it is the official base library
     every Reactive contract inherits from, so it is used as an unmodified dependency, never copied into `src/`.
2. **Reference design, not code.** Reactive-Network/reactive-smart-contract-demos (`main` @ `6fd02ce`,
   last commit 2026-10-07) contains `uniswap-v2-stop-order` and `uniswap-v2-stop-take-profit-order`. The
   repository has no licence file; its files carry `GPL-2.0-or-later` headers. We read it as a blueprint only
   (which events to subscribe to, callback shape) and write every contract ourselves under MIT. The README will
   say «inspired by» with a link.
3. **Borrowed patterns from Pelita.** Pelita (same author, MIT, built during this buildathon) supplies the shape
   of the offline test gate, the idempotent deployer and the loop-latency measurer, plus the chain facts it
   re-read on-chain (evidence E-001, 2026-11-16): Lasna system contract, Base Sepolia callback proxy, lREACT
   faucet. They are copied and adapted here, not imported.
4. **One config file.** `config/sekejap.json` holds every address, RPC endpoint and threshold. Scripts read it;
   contracts take these values as constructor arguments. `tests/test_config.py` pins its shape (testnets only).
5. **Keys.** The deployer is a Foundry encrypted keystore named `sekejap`; scripts pass
   `--account sekejap --password-file <file outside the repo>`. No private key is ever passed on a command line
   or stored in the repository. The public deployer address is in the config.
6. **README language.** The buildathon is international and judged in English, so the README and docs are
   English only. A short Malay summary (`README.ms.md`) may be added later if the publishing check asks for it.
7. **Provisional thresholds.** `callback_gas_limit`, `max_per_sweep` and the demo order sizes in the config are
   first guesses; they are revisited with measurements when the contracts and the live loop exist.

## Rollback

Everything here is a file in git; contracts are redeployable test contracts (new addresses are recorded in
`deployments/` and a new decision record).
