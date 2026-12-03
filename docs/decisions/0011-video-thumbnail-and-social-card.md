# 0011 — YouTube thumbnail and GitHub social preview drawn from the measured loops

Date: 2026-12-03 · Status: accepted

## Context

YouTube picks a middle frame as the thumbnail when none is uploaded, and that frame is the face of the video in the
DoraHacks gallery and wherever the link is shared. GitHub shows a generic card for a repository without its own social
preview. Both are seen before anyone opens the entry, so both should carry the one claim the track asks us to earn:
how many seconds from the swap to the sale. Like the README, the BUIDL text and the deck, they must not quote a figure
the evidence cannot reproduce.

## Decision

- `scripts/cards.py` writes one HTML page per card into `docs/media/cards/` and renders it with Playwright Chromium at
  the exact platform size: `youtube-thumbnail.jpg` 1280×720 (YouTube limit 2 MB) and `social-preview.png` 1280×640
  (GitHub limit 1 MB). Sizes, limits, words and axis live in `config/sekejap.json` `cards`.
- The look is the existing identity: `brand/deck.css` tokens (deep green field, paper ink, amber), Geist, the logo
  tile. The memorable element is a strip with one amber tick per measured loop (swap sent → order sold, wall clock)
  on a 0–8 s axis and a paper tick at the median — the twenty real loops, not a decorative chart.
- Figures come through `evidence.gather`, the same placeholder values the BUIDL text uses; ticks come from
  `docs/evidence/latency.json` through `legs.legs`.
- `docs/media/cards/JANA.json` records the source commit and the sha256 of every page, image and input (theme, logo,
  evidence). `tests/test_cards.py` fails when a committed page differs from what the generator writes today, when an
  image differs from the record or misses its size or byte limit, when an input changed after the render, or when the
  tick count differs from the complete loops.
- Uploading is outside the repo: the thumbnail goes up with the video (YouTube Studio), the social preview in the
  repository settings once the repo is public.

## Consequences

Any re-measure or wording change needs `python3 scripts/cards.py` before the gate is green. Rollback: delete
`docs/media/cards/`, the `cards` config block, the script, the library module and the test.
