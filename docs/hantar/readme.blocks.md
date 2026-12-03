# Sekejap: generated README blocks

`scripts/readme.py` fills each region below with the same values as [BUIDL.md](BUIDL.md) and replaces the README
region of the same name. Edit the words here, not in the README. Every figure comes from
`docs/evidence/latency.json` and every address from `deployments/`;
`python3 scripts/readme.py --check` fails while anything is still pending.

<!-- sekejap:head -->
{{head_links}}<!-- /sekejap:head -->

<!-- sekejap:judges -->
No wallet, no install, nothing to fund. {{loops_complete}} of {{loops_run}} measured loops complete; median full loop
{{full_loop_block_p50}} by Base Sepolia block timestamps, {{full_loop_wall_p50}} as a user waits it (swap sent → sale seen).

1. **One loop on the explorers** (30 s): {{judge_loop}}.
2. **Every loop, raw** (30 s): {{evidence_link}} lists each loop's timestamps and three hashes, and its
   summary table is computed from those records.
3. **The two functions that close the loop** (30 s): `react` in [SekejapReactive.sol](src/SekejapReactive.sol) and
   `sweep` in [StopBook.sol](src/StopBook.sol).
4. **The judge deck** (30 s): problem, loop, numbers, [PDF](docs/hantar/sekejap-deck.pdf).

With more time, `bash scripts/gerbang-ujian.sh` runs every test offline, without keys ([Run it](#run-it)).
<!-- /sekejap:judges -->

<!-- sekejap:measured -->
{{loops_complete}} complete loops out of {{loops_run}} run on Base Sepolia and Reactive Lasna, each from the swap that
moved the price through an order's level to the callback that sold it. Chain clock (block timestamps, exact to ±1 s):

{{latency_table}}

Full loop as a user waits it, from sending the swap to seeing the sale on the measuring machine: median
{{full_loop_wall_p50}}, p95 {{full_loop_wall_p95}}. Every loop with its three transaction hashes:
{{evidence_link}}.
<!-- /sekejap:measured -->

<!-- sekejap:why-omni -->
Base Sepolia now produces a block every {{base_block}}. On a chain that fast, most of a stop order's delay is the
watcher, not the chain: an off-chain bot adds its polling interval, its node round trips and its signing queue, and it
stops when its server does. Sekejap has no bot. Reactive Network carries the pool's `Sync` log from Base Sepolia to the
reactive contract on Lasna, and carries the callback from Lasna back to Base Sepolia. End to end, by Base Sepolia's
own block timestamps, swap block → sale block: median {{full_loop_block_p50}}, worst {{full_loop_block_max}}; as a user
waits it, median {{full_loop_wall_p50}}. We quote the loop whole, not leg by leg: Lasna stamps blocks on its own clock,
and in {{rvm_seen_late}} the public Lasna RPC showed the reactive transaction only after the sale was already on Base
Sepolia. The reactive side reads only the V2 `Sync` event, so the same contract can watch any V2
pair the Reactive Network follows, without a server per pool.
<!-- /sekejap:why-omni -->

<!-- sekejap:contracts -->
{{contracts}}
<!-- /sekejap:contracts -->

<!-- sekejap:loop-hashes -->
{{loop_hashes}}
<!-- /sekejap:loop-hashes -->
