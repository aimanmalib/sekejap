# 0005 — Submission form text is generated from the evidence

Date: 2026-12-03 · Status: accepted

## Context

The DoraHacks form asks for deployed addresses, a few transaction hashes showing the full loop and, for this track,
measured latency. Those values only exist after the live deployment and the measured series. Typing them by hand into
a draft invites the usual failure: a number in the form that no file in the repository can reproduce.

## Decision

- The words live in `docs/hantar/buidl.template.md`, with `{{placeholders}}` for every value.
- `scripts/buidl.py` fills the template into `docs/hantar/BUIDL.md` from `config/sekejap.json` (track, repo link, video
  link, contract labels, how many loops to list), `deployments/<chain>.json` and `docs/evidence/latency.json`. Figures
  are formatted by the same `fmt_ms` and statistics table as `latency.md`, so both documents always agree.
- A value whose source does not exist yet becomes a visible `⟨pending: …⟩` mark, never a guess. The listed hashes are the
  first complete loops only (callback result `executed`).
- `python3 scripts/buidl.py --check` exits 1 while anything is pending or `BUIDL.md` is stale. It is the submission
  gate, not part of `scripts/gerbang-ujian.sh`, because it is expected to fail until the live run.
- `tests/test_buidl.py` pins the behaviour on fixtures (no network) and fails when the committed `BUIDL.md` differs from
  what the template renders.

## Consequences

After `scripts/measure.py`, one command refreshes the form text. Changing the words means editing the template and
re-running the script. Rollback: delete the two files and the script; nothing else depends on them.
