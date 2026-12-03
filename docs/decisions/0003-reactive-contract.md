# 0003 — Reactive contract on Lasna: mirror the book, watch `Sync`, request one sweep

Status: accepted · 2026-12-03

## Context

`StopBook` on Base Sepolia (ADR 0002) only sells when the callback proxy calls `sweep` on behalf of the reactive
contract it trusts. That contract runs on Reactive Lasna. It must notice the price move fast — the track scores the
measured latency of the whole loop — without asking for callbacks that cannot do anything.

## Decisions

1. **Four subscriptions, made in the constructor**: the pool's Uniswap V2 `Sync(uint112,uint112)` and the book's
   `OrderPlaced`, `OrderCancelled`, `OrderExecuted`. Topic 1–3 are `REACTIVE_IGNORE`. Because the trigger is the
   standard V2 `Sync`, the same contract works on any V2-style pair. Topic hashes are written as signature strings
   and a test compares them with `StopBook`'s own event selectors, so a renamed event turns the suite red.
2. **Local mirror of open orders** (side, kind, trigger) built from `OrderPlaced`, removed on `OrderCancelled` or
   `OrderExecuted`. Size is capped by `orders.max_watched` (config); an order beyond the cap emits `BookFull` and is not
   watched. The mirror is a hint only: `sweep` re-reads the pool price, so a stale mirror can waste a callback but
   cannot sell an order whose trigger is not crossed.
3. **Price comes from the `Sync` payload** (`r1·1e18/r0` selling token0, the inverse selling token1) — the same
   formula as `SekejapPool.price`, so no extra read is needed. A fuzz test checks that the mirror's decision equals
   `StopBook.crossed` for random triggers and price moves.
4. **One callback per crossing `Sync`**, carrying up to `orders.max_per_sweep` order ids:
   `StopBook.sweep(address(0), ids)`; the proxy overwrites the first argument with this contract's address (RVM id).
   Callbacks are requested with `SYSTEM.requestCallbackV_1_0`, not the deprecated `Callback` event (the library marks
   the event as deprecated; the author's earlier Pelita entry ran the same call on Lasna). A refused request emits
   `SweepRefused` and is not counted, so the next `Sync` retries.
5. **No duplicate requests inside `orders.retry_after_s`** (Lasna `block.timestamp`, never block counts). Base Sepolia
   produces a block every 200 ms, so a price move is often several `Sync` logs; without the window each would ask for
   the same sweep. An order skipped on-chain for slippage stays open and is retried after the window.
6. **`react()` never reverts** on a log it does not handle (wrong chain, wrong contract, replayed `OrderPlaced`):
   a reverted reactive transaction is still billed. `SweepRequested` carries the origin transaction hash and block
   so the latency script (P3) can join origin → Lasna → callback without guessing.

## Consequences

- The deploy order stays as in ADR 0002 §6: predict this contract's Lasna address, deploy `StopBook` with it, then
  deploy this contract with the pool and book addresses.
- Tests feed the reactive contract the real logs emitted by `SekejapPool` and `StopBook` in the same test
  (`vm.recordLogs`), and deliver the requested payload to `StopBook` the way the proxy does — a full offline loop.
  Sabotage: deleting the trigger check turns `test_noCrossingMeansNoCallback` red; changing the payload's first
  argument turns `test_crossingRequestsOneCallbackWithExactPayload` red.
- Rollback = redeploy (new address in `deployments/`); `withdraw` returns unspent lREACT to the deployer.
