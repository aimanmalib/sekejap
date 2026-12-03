# Sekejap

Stop-loss and take-profit orders for Uniswap V2-style pools on Base Sepolia, executed by a reactive contract on
Reactive Lasna — with the latency of every leg of the loop measured.

Reactive Omni Buildathon entry, «Every Second Counts» track. Work in progress.

## Build and test (offline)

```sh
git submodule update --init --recursive
bash scripts/gerbang-ujian.sh
```

Configuration (addresses, RPC endpoints, thresholds): `config/sekejap.json`. Decisions: `docs/decisions/`.
