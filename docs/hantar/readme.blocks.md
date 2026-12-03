# Sekejap: generated README blocks

`scripts/readme.py` fills each region below with the same values as [BUIDL.md](BUIDL.md) and replaces the README
region of the same name. Edit the words here, not in the README. Every figure comes from
[`docs/evidence/latency.json`](../evidence/latency.json) and every address from [`deployments/`](../../deployments/);
`python3 scripts/readme.py --check` fails while anything is still pending.

<!-- sekejap:measured -->
{{loops_complete}} complete loops out of {{loops_run}} run on Base Sepolia and Reactive Lasna, each from the swap that
moved the price through an order's level to the callback that sold it. Chain clock (block timestamps, exact to ±1 s):

{{latency_table}}

Full loop as a user waits it, from sending the swap to seeing the sale on the measuring machine: median
{{full_loop_wall_p50}}, p95 {{full_loop_wall_p95}}. Every loop with its three transaction hashes:
[`docs/evidence/latency.md`](docs/evidence/latency.md).
<!-- /sekejap:measured -->

<!-- sekejap:why-omni -->
Base Sepolia now produces a block every {{base_block}}. On a chain that fast, most of a stop order's delay is the
watcher, not the chain: an off-chain bot adds its polling interval, its node round trips and its signing queue, and it
stops when its server does. Sekejap has no bot. Reactive Network carries the pool's `Sync` log from Base Sepolia to the
reactive contract on Lasna, and carries the callback from Lasna back to Base Sepolia. Medians by block timestamps:
swap → reactive transaction {{leg_origin_to_rvm_p50}}, reactive transaction → sale {{leg_rvm_to_callback_p50}}, full
loop {{full_loop_block_p50}}. The reactive side reads only the V2 `Sync` event, so the same contract can watch any V2
pair the Reactive Network follows, without a server per pool.
<!-- /sekejap:why-omni -->

<!-- sekejap:contracts -->
{{contracts}}
<!-- /sekejap:contracts -->

<!-- sekejap:loop-hashes -->
{{loop_hashes}}
<!-- /sekejap:loop-hashes -->
