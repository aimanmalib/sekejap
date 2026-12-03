# Security policy

Sekejap is a buildathon entry that runs on testnets only: Base Sepolia (chain 84532) and Reactive Lasna (chain
5318007). The contracts are not audited. Do not deploy them with real money.

## Reporting a vulnerability

Please don't open a public issue. Use
[private vulnerability reporting](https://github.com/aimanmalib/sekejap/security/advisories/new); it reaches only the
maintainer. Include the contract, the chain, and a transaction hash or a failing test if you have one. I aim to reply
within seven days.

## What is in scope

- `src/`: `StopBook`, `SekejapPool` and the test token on Base Sepolia, and `SekejapReactive` on Lasna.
- `scripts/`: deployment, the demo loop, the latency measurer and the generators for the README, the form text and the
  film. A path that could print, log or commit a private key or keystore password is a vulnerability.

## How the contracts limit what a callback can do

- `StopBook.sweep` runs only when the Reactive callback proxy calls it on behalf of the reactive contract this
  deployment registered (`onlyServiceProvider` and `onlyCallbackSender`). Anyone else is refused.
- A sweep does not trust the price the reactive contract saw. For each order it reads the pool again, skips the order if
  the trigger no longer holds, and skips it if the output would be below the order's minimum (trigger price less the
  owner's slippage allowance). Skipped orders stay open and emit `OrderSkipped` with the reason.
- The pool checks the same minimum again, and the output goes straight to the order owner, never to the caller.
- One sweep handles at most `maxPerSweep` orders, set at deployment from `config/sekejap.json`.
- Only the order owner can cancel an order, and only while it is open.
- There is no proxy pattern, `delegatecall` or `selfdestruct` in `src/`.
