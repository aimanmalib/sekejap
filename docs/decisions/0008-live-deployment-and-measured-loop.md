# 0008 — Live deployment, first measured series, and what the numbers can and cannot say

Date: 2026-12-03 · Status: accepted

## Context

Test ETH reached the deployer on Base Sepolia. The plan (0004) was: swap a little ETH for lREACT, run
`scripts/deploy.sh`, one demo loop, then `scripts/measure.py` for n ≥ 20.

## What happened

- ETH → lREACT at the faucet contract (`request(address)`, Base Sepolia): trial 0.01 ETH returned exactly 1 lREACT on
  Lasna within one poll, then 0.03 ETH returned 3. The rate in config (`lreact_per_eth` = 100) holds.
- `scripts/deploy.sh` deployed all five contracts in one run (9 transactions). The reactive address predicted from the
  Lasna nonce matched, so the book trusts the right contract on the first try.
- One demo loop (`scripts/loop.py`) sold a stop-loss; then `scripts/measure.py` ran 20 loops, stop-loss and take-profit
  alternating: 20 of 20 complete. Every figure is in `docs/evidence/latency.md`, from `latency.json`.
- The reactive contract spent about 0.06 lREACT per loop, so 1 lREACT would not cover 20 loops plus the demo.
  `funding.reactive_lreact` is now 2.5; `deploy.sh` tops the contract up to that by a plain transfer.

## Decisions

1. **Quote the loop whole, not leg by leg.** Two measured facts make per-leg figures misleading:
   - Lasna block timestamps ran up to 2 s *behind* the Base Sepolia block they reacted to (a negative leg), so a
     cross-chain leg by block time carries clock offset. The full loop starts and ends on Base Sepolia: one clock.
   - In 6 of 20 loops the public Lasna RPC showed the reactive transaction only after the callback was already
     visible on Base Sepolia, so a wall-clock split measures RPC visibility, not the event.
   `latency.md` now shows a `min` column and states both facts whenever the data shows them (`report.skew_note`,
   `report.late_note`); the README «why Omni» paragraph quotes the full loop by Base Sepolia's clock and as a user waits
   it, and names the count of late RPC sightings instead of quoting per-leg medians.
2. **Verification falls back to Sourcify.** Blockscout's API answered "Too many requests" for the pool and the book on
   every retry. A verifier may list `fallback` verifiers in config; `deploy.sh` tries them in order and records the
   link of the one that succeeded. The pool and the book are an exact match on Sourcify, which Blockscout also reads.

## Rollback

Redeploy: change constructor inputs in config or delete a contract's record in `deployments/<chain>.json` and run
`scripts/deploy.sh`; the old record moves to `retired`. Run `scripts/measure.py` again to replace the evidence.
