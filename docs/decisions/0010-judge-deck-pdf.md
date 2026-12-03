# 0010 — A seven-slide judge deck, rendered from the evidence by the shared deck engine

Date: 2026-12-03 · Status: accepted

## Context

Judges skim. A short PDF they can open from the README head, next to the demo video, is cheap to make and common on
winning entries, even where the rules do not ask for one. Like the README and the BUIDL text, it must not quote a
number the evidence cannot reproduce, and it must look like Sekejap rather than a template.

## Decision

- Content lives in `docs/hantar/deck/kandungan.json`: seven slides (what it is, the problem, how the loop works, the
  measured figures, one loop to check on the explorers, why Reactive Omni, limits). The sources it cites are
  `README.md` and `docs/evidence/latency.md`; the engine refuses to render a slide number that is not in them.
- Look comes from `brand/deck.css`: the logo and film palette (deep green field, paper ink, amber accent) and Geist,
  embedded from `video/assets/`. The engine owns layout; we supply tokens and words only.
- The same shared pipeline that rendered the film renders the deck in a headless browser with the network blocked and
  rejects overflow, console errors and oversize files. Output stays inside `docs/hantar/`: the PDF is
  `docs/hantar/sekejap-deck.pdf`; `docs/hantar/deck/` holds the HTML, slide metadata and `JANA.json` (engine version,
  sha256 of the PDF and of the content file).
- `tests/test_deck.py` fails when the PDF differs from `JANA.json`, when the content changed after the last render, when
  a headline figure is no longer in its source, or when either README head stops linking the PDF.
- The README head row gets «Judge deck (PDF)» from `config/sekejap.json` `readme.head_links`; the Malay README links it
  as English-only.

## Consequences

Any change to the evidence that moves a headline figure, or to the slide text, needs a re-render before the gate is
green again. Rollback: drop the head link from config, delete `docs/hantar/deck/` and the PDF, delete the test.
