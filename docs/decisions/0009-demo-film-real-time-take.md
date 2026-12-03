# 0009 — The demo film is built around one real-time take, drawn from the evidence

Date: 2026-12-03 · Status: accepted

## Context

ADR 0006 planned the film's words and timing; the picture was still open. The Execution criterion asks to see the
reactive transaction and the callback it triggers, so the film has to show one real loop as it happens, then the same
three transactions on the public explorers, then the measured run. A screen recorder for the whole desktop is not
available on this host, and the shared video pipeline renders a Hyperframes HTML film (`video/index.tmpl`).

## Decision

1. **The take.** `scripts/take.py` runs one live loop (the same `Loop.run` as `scripts/loop.py`) and stamps every
   printed line with the seconds since the take started (`scripts/lib/takelog.py`). `Loop.run` now prints a line the
   moment each leg is seen (order placed, swap, Lasna reacted, callback landed). The take is kept in
   `docs/evidence/take.json` (start time UTC, lines, the full loop record). Take of 3 Dec 06:52:49 UTC: order 23,
   callback seen 10.0 s after the command, swap to callback 1.0 s by block time; all three receipts status 1.
2. **Replay at 1x.** The film draws the terminal from those stamps: each line appears at the second it was printed,
   the clock shows the recording's UTC time, nothing is cut or retimed. On screen: "Real time, no cuts". Hashes are
   shortened in the terminal only; the explorer scene shows them whole.
3. **Explorers.** `scripts/capture_explorers.py` screenshots the take's swap and callback on Blockscout and its
   reactive transaction on Reactscan (`video/assets/{origin,rvm,callback}.png`, waiting until Reactscan has loaded the
   transaction). Labels carry each transaction's chain, block and block time.
4. **Everything on screen comes from files.** `scripts/lib/filmdata.py` turns the take, `docs/evidence/latency.json`
   and the contract source into JSON values that `scripts/video_script.py` writes into `video/filem.json` `teks`:
   the take lines, one stacked bar per measured loop (send→swap seen, →Lasna seen, →callback seen; they add up to
   the loop's measured send→callback, and a callback seen before the Lasna log leaves the last part at 0), the three
   captures, and the lines of `StopBook._execute` cut from `src/StopBook.sol` with the three checks highlighted.
   Scene starts and lengths come from the storyboard (`at_<id>`, `len_<id>`). All on-screen words live in
   `video/storyboard.json` `texts`. A test fails when the template uses a placeholder the film file lacks.
5. **Look.** The brand's own world: ledger green `#12261F`, paper `#F4F1EA`, amber `#E8A23A` for the moment a level
   is crossed and each leg that lands; Geist for words, Geist Mono only for code, hashes and measured times (fonts
   under SIL OFL, `video/assets/FONTS.md`). The one moving moment is the take's ladder of legs lighting at their real
   seconds; the other scenes hold still apart from a short entrance.
6. **Timing.** The take ran in 10 s, faster than the 30 s the storyboard allowed, so the take scene is 20 s and the
   film 91 s; narration lines `take_a`/`take_b` were rewritten to match what the take shows. Voice: the owner's
   cloned voice through the pipeline (`pakej video suara`, 10 lines).

## Rollback

Re-record with `python3 scripts/take.py` (one loop, about 0.06 lREACT) and `scripts/capture_explorers.py`, then
`python3 scripts/video_script.py`; the film follows. To return to ADR 0006's plan, restore `video/storyboard.json`
and `video/index.tmpl` from commit `41335ab`.
