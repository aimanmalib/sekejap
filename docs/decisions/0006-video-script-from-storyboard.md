# 0006 — The demo film's script is generated from one storyboard

Date: 2026-12-03 · Status: accepted

## Context

The demo film goes through the shared video pipeline, which reads `video/skrip.json` (each voice line: subtitle and
the text read aloud) and `video/filem.json` (length, when each line starts, end-card texts). The film must quote the
measured loop latency, which only exists after the live run, and a figure said aloud must be the one in
`docs/evidence/latency.md`. Writing the two JSON files and a human-readable script by hand would let them drift
from each other and from the evidence.

## Decision

- `video/storyboard.json` is the only place the film's words and timing live: scenes (from/to, picture, source)
  with their voice lines (`at`, `text`). Figures are `{{placeholders}}` with the same names and values as
  `docs/hantar/buidl.template.md`; `scripts/lib/evidence.py` gathers them once for both documents.
- `scripts/video_script.py` writes `video/skrip.json`, `video/filem.json` and `docs/hantar/SKRIP-VIDEO.md`. The spoken
  text spells numbers out (`3.0 s` → "three point zero seconds") so the cloned voice does not guess how to read them.
- Before writing, the timing is checked: scenes are contiguous from 0 s, the film stays under `video.max_s` in config
  (175 s, under the 3 min the rules allow), and each line fits before the next one starts at
  `video.speech_words_per_s`. The real voice files decide the final cut; the check catches a script that cannot fit.
- `python3 scripts/video_script.py --check` exits 1 while a figure is pending, the timing does not fit, or a generated
  file is stale. Run it before `pakej video suara`, so no voice credit is spent on a pending mark. Like
  `buidl.py --check`, it is a submission gate, not part of `scripts/gerbang-ujian.sh`.
- The take scene (27–57 s) is planned as one real-time recording of `scripts/loop.py` with a UTC clock; its window is
  re-cut to the recording once the live loop exists, by editing the storyboard only.
- The rendered film, voice cache and work files stay out of git (`video/.gitignore`).

## Consequences

After `scripts/measure.py`: `scripts/buidl.py` and `scripts/video_script.py` refresh both texts; `pakej video suara`
then voices only lines whose text changed (its cache is keyed by hash). Rollback: delete the storyboard, the script
and its three outputs; BUIDL.md does not depend on them.
