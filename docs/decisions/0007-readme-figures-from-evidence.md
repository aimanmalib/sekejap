# 0007 — README figures are generated from the evidence

Date: 2026-12-03 · Status: accepted

## Context

Judges read the README first. The track asks for latency measured across the full loop and for why the idea needs
Reactive Omni; the submission asks for deployed addresses and transaction hashes. Those values exist only after the
live run, and the same values already reach the BUIDL form text (0005) and the video script (0006). A README typed by
hand would be the one place where a figure could drift from `docs/evidence/`.

## Decision

- The README keeps its hand-written prose. Four regions, `<!-- sekejap:NAME -->` … `<!-- /sekejap:NAME -->`
  (`measured`, `why-omni`, `contracts`, `loop-hashes`), are generated.
- Their words live in `docs/hantar/readme.blocks.md` (paths in `config/sekejap.json` → `readme`), filled by
  `scripts/readme.py` with `evidence.gather`, the same values as BUIDL.md and the film. Two placeholders were added
  for the «why Omni» paragraph: the median of each Reactive leg, and Base Sepolia's block time from config.
- The README and the template must name the same regions; a missing or duplicated region is an error, so a block
  cannot be dropped silently.
- A value whose source does not exist yet is a visible pending mark. `python3 scripts/readme.py --check` exits 1 while
  any mark remains or the README is stale; it is a submission gate, not part of `scripts/gerbang-ujian.sh`.
- `tests/test_readme.py` pins this on fixtures and fails when the committed README differs from what the blocks render
  (checked by hand: changing one generated word turns it red).

## Consequences

After `scripts/measure.py`, `scripts/buidl.py` and `scripts/readme.py` refresh the form text and the README from the
same numbers. The «why Omni» paragraph quotes only our own medians and the block time the organisers state; it makes
no claim about other tools. Rollback: delete the regions from the README, the template and the script.
