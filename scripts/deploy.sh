#!/usr/bin/env bash
# Deploys Sekejap: test tokens + V2-style pool + StopBook on Base Sepolia, SekejapReactive on Reactive Lasna.
# Idempotent: a second run sends no transaction. Writes deployments/<chain>.json after every step.
#
# Key: Foundry keystore `sekejap` + ~/.config/sekejap/keystore.pass (SEKEJAP_ACCOUNT / SEKEJAP_KEYSTORE /
# SEKEJAP_PASSWORD_FILE override). RPC: SEKEJAP_RPC_LASNA / SEKEJAP_RPC_BASE_SEPOLIA override config.
# Options: --kering (alias --dry-run: print the plan, no network)  --no-verify  --out <dir>
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
exec python3 "$here/lib/deployer.py" "$@"
