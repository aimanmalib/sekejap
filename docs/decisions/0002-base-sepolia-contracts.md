# 0002 — Base Sepolia contracts: pool, order book, callback guard

Status: accepted · 2026-12-03

## Context

The track asks for time-sensitive DeFi on Base Sepolia with reactive transactions and the callbacks they trigger
visible on-chain. Sekejap needs a pool whose price moves, a place to park stop-loss / take-profit orders, and one
entry point the reactive contract on Lasna can call through the Base Sepolia callback proxy.

## Decisions

1. **`SekejapPool` is a Uniswap V2-style constant-product pool** with the V2 `getAmountOut` formula and the exact
   V2 event `Sync(uint112,uint112)` (topic `0x1c411e9a…bbad1`, checked by a test against `config/sekejap.json`).
   The reactive contract therefore watches any V2 pair, not only ours. Demo simplifications: liquidity is added by
   the deployer only, there are no LP shares, and reserves are tracked arithmetically (no donations / `skim`), which
   lets the pool update reserves and emit `Sync` *before* any token transfer (checks-effects-interactions).
2. **Prices are "output per input", 1e18-scaled** (`pool.price(zeroForOne)`). A stop-loss sells when that price is
   `<= trigger`, a take-profit when it is `>= trigger`. Both kinds work on either side of the pair.
3. **Orders are stop-limit, not market.** `minOut = amountIn × trigger × (1 − slippageBps)`: if the price gaps past
   the trigger by more than the owner allows, `sweep` leaves the order open and emits `OrderSkipped(Slippage)` instead
   of dumping it. Every skipped id emits a reason (`NotOpen`, `NotCrossed`, `Slippage`), so each callback is explainable
   from its logs. The demo slippage in config is 500 bps; `tests/test_demo_params.py` replays the demo numbers with the
   contract's integer maths and fails if a config edit would make the live demo order skip (100 bps did).
4. **`sweep(address rvm, uint256[] ids)` is double-guarded** with the official `AbstractCallback`: `msg.sender` must be
   the callback proxy (`onlyServiceProvider`) and `rvm` — overwritten by the proxy with the requesting reactive
   contract — must equal `_CALLBACK_SENDER`. The proxy check was verified by sabotage: removing `onlyServiceProvider`
   turns `test_sweepRejectsCallerOtherThanProxy` red. `sweep` re-reads the price on-chain, so a stale or replayed
   callback cannot sell an order that is no longer crossed, and a second callback for a filled order is a no-op.
5. **Bounded work per callback.** `sweep` handles at most `maxPerSweep` ids (constructor argument from
   `orders.max_per_sweep`), keeping callback gas under `callback_gas_limit`. Triggers above `type(uint112).max` are
   rejected so `minOut` cannot overflow and revert a whole batch.
6. **The callback sender is immutable**, so the reactive contract's Lasna address must be known when `StopBook` is
   deployed. The deploy script (P3) predicts it from the deployer's Lasna nonce (`cast compute-address`) and checks
   the prediction after deploying; a mismatch means redeploying `StopBook` (new address recorded in `deployments/`).

## Consequences

- The reactive contract (P2) must also subscribe to `OrderExecuted` (in addition to `OrderPlaced` /
  `OrderCancelled`) to drop filled orders from its local book; otherwise it would keep asking for them (harmless —
  they skip as `NotOpen` — but it wastes callbacks).
- Rollback = redeploy; the contracts hold only test tokens and a little ETH for callback debt.
