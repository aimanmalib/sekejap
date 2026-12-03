# 0004 — Deploy script and loop-latency measurement

Status: accepted · 2026-12-03

## Context

The track asks for «latency numbers measured across the full loop». The loop is: a swap on Base Sepolia moves the
pool price (`Sync`) → `SekejapReactive` on Lasna requests a sweep (`SweepRequested`) → the callback proxy calls
`StopBook.sweep` on Base Sepolia, which sells the order (`OrderExecuted`). Deployment has an ordering constraint
(ADR 0002 §6): the book trusts one reactive contract that does not exist yet.

## Decisions

1. **Plan as data.** `scripts/lib/plan.py` lists the deployment steps from `config/sekejap.json`; the executor
   (`scripts/lib/deployer.py`, called by `scripts/deploy.sh`) runs them, and `deploy.sh --kering` (alias
   `--dry-run`) prints the same plan without network or key. Every step reads the chain first, so a second run
   sends no transaction; `deployments/<chain>.json` is written after every step.
2. **Predicted reactive address.** The deployer's Lasna nonce gives the next contract address (`cast
   compute-address`); `StopBook` is deployed trusting it, then `SekejapReactive` is created and its address compared.
   A miss retires the book in `deployments/` and fails the run; the next run deploys a fresh pair. The existing
   reactive contract is reused only while it still watches the current pool and the current book trusts it.
3. **Wrong chain = no transaction.** Every RPC's chain id is compared with config before anything is sent, and the
   keystore address must equal `deployer.address` in config.
4. **Three points, two clocks.** For each loop the script records the origin swap, the Lasna reactive transaction
   (found by `SweepRequested.originTx` = the swap's hash, so the join is exact, not by time) and the callback
   (`OrderExecuted`/`OrderSkipped` with the order id). Each point keeps its **block timestamp** (the chain's own clock,
   whole seconds) and the **wall-clock millisecond** this machine first saw it. Both legs are polled in the same
   round, so a callback that lands before the Lasna log is seen keeps its own time.
5. **Statistics:** nearest-rank percentiles (p50, p95 from config) and max over complete loops only; a loop whose
   callback skipped or timed out is counted as incomplete and listed, never dropped silently.
6. **Alternate stop-loss and take-profit** across measured loops: the price swings down and back up instead of
   drifting, and both order kinds are shown on-chain. `tests/test_demo_params.py` replays all `measure.loops` loops
   with the contracts' integer maths and fails if any would not sell.
7. **Event topics live in config** (stdlib Python has no keccak); `test/ConfigTopics.t.sol` recomputes each one and
   compares it with the contracts' event selectors.
8. **Borrowed patterns.** The keystore-only Foundry wrapper, idempotent steps, atomic JSON writes and incremental log
   windows follow the author's earlier Pelita entry (MIT, built during this event); the code here is rewritten for
   this contract set, nothing is imported from that repository.

## Consequences

- `scripts/measure.py` rewrites `docs/evidence/latency.json` after every loop; `--report` re-renders `latency.md`
  from it, so every figure in the README can be traced to raw records.
- Tests are offline: a stateful fake Foundry for deployment, JSON fixtures shaped like `eth_getLogs` and
  `cast send --json` for the loop.
- Rollback = run `scripts/deploy.sh` after changing config; old addresses move to `retired` in `deployments/`.
