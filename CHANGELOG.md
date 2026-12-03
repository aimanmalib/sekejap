# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). There is no tagged release yet.

## [Unreleased]

Built during the Reactive Omni Buildathon, December 2026.

### Added

- Base Sepolia contracts: a test token, `SekejapPool` (a Uniswap V2-style pool that emits the V2 `Sync` event) and
  `StopBook` (stop-loss and take-profit orders; `sweep` callable only through the Reactive callback proxy, re-checks
  the price and the minimum output on-chain).
- Reactive Lasna contract `SekejapReactive`: mirrors the open orders, watches `Sync`, and requests one sweep when a
  price crosses an order's level.
- `scripts/deploy.sh` (idempotent, keystore signing), `scripts/loop.py` (one demo loop) and `scripts/measure.py`
  (a series of loops, each leg timed by block and wall clock, written to `docs/evidence/latency.{json,md}`).
- Live deployment on Base Sepolia and Lasna, recorded in `deployments/`, and a measured series in `docs/evidence/`.
- Generators that write the README figures, the submission text and the demo film script from the evidence, so a
  number appears only if the scripts can reproduce it.
- A demo film from one real-time take (`scripts/take.py`, `docs/evidence/take.json`).
- Contributing guide, security policy, code of conduct, issue and pull request templates, and a CI workflow that runs
  the same offline gate as `scripts/gerbang-ujian.sh`.
