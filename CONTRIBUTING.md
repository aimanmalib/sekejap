# Contributing

Thanks for helping. Sekejap sells someone's tokens when a price crosses their level, so a change to when or at what
price it sells gets extra scrutiny.

## Set up

[Foundry](https://getfoundry.sh) 1.8.7 and Python 3.10 or later (standard library only; nothing to install with pip).

```sh
git clone --recurse-submodules https://github.com/aimanmalib/sekejap
cd sekejap
bash scripts/gerbang-ujian.sh       # shell syntax, Solidity format, build, Solidity tests, Python tests (offline)
bash scripts/deploy.sh --kering     # print the deployment plan; no network, no key
```

If Foundry is not in your `PATH`, set `FOUNDRY_BIN` to the folder that holds `forge` and `cast`.

## Before you open a pull request

- Run `bash scripts/gerbang-ujian.sh`; CI runs the same script.
- `SekejapReactive.react()` should not revert on an ordinary log: the network bills a reverted reaction too.
- `StopBook.sweep` must re-check the pool price and the minimum output itself. A change to either needs a test that fails
  without your change.
- No proxy pattern, `delegatecall` or `selfdestruct` in the contracts.
- Addresses, RPC endpoints, limits and timings live in `config/sekejap.json`, not in code.
- Figures in the README, the form text and the film come from `docs/evidence/` through the generators
  (`scripts/readme.py`, `scripts/buidl.py`, `scripts/video_script.py`); don't edit a generated number by hand.
- Never put a private key, keystore or password in a command line, a log, a test fixture or a commit. Scripts sign
  with a Foundry keystore (`--account`), never `--private-key`.
- One topic per pull request; describe how you tested it.

## Decisions

Each technical choice has a short record in [docs/decisions/](docs/decisions/). If your change reverses one, add a new
record that says why.
