"""The YouTube thumbnail and GitHub social preview as HTML pages (pure functions, no I/O beyond reading inputs).

Every figure on a card comes from the measured evidence through the same placeholder values the BUIDL text uses;
each tick on the strip is one loop's swap-sent to order-sold time. Colours and type are the brand/deck.css tokens.
"""

import html
import json
import os

from evidence import gather
from legs import complete, legs


def loop_seconds(evidence):
    """Swap sent → order sold, in seconds, for every complete loop (the full-loop wall-clock leg)."""
    return [legs(lp)["wall_ms"]["send_to_callback"] / 1000 for lp in evidence["loops"] if complete(lp)]


def fill(template, vals):
    return template.format(**vals)


def strip_svg(seconds, median_s, cc, width, label):
    """The loop strip: an axis from 0 to axis_seconds, one amber tick per loop, a paper tick at the median."""
    axis, step = cc["axis_seconds"], cc["axis_step"]
    h, base = 124, 84

    def x(s):
        return round(min(max(s, 0), axis) / axis * width, 1)

    parts = [f'<line x1="0" y1="{base}" x2="{width}" y2="{base}" class="axis"/>']
    for s in range(0, axis + 1, step):
        anchor = "start" if s == 0 else "end" if s == axis else "middle"
        parts.append(f'<text x="{x(s)}" y="{base + 34}" text-anchor="{anchor}" class="tick-label">{s} s</text>')
    for s in seconds:
        parts.append(f'<rect x="{x(s) - 4}" y="{base - 52}" width="8" height="52" rx="4" class="loop"/>')
    mx = x(median_s)
    parts.append(f'<rect x="{mx - 2}" y="{base - 76}" width="4" height="76" rx="2" class="median"/>')
    parts.append(f'<text x="{mx + 12}" y="{base - 60}" class="median-label">{html.escape(label)}</text>')
    return f'<svg viewBox="0 0 {width} {h}" width="{width}" height="{h}" role="img">{"".join(parts)}</svg>'


CSS = """
html,body{margin:0;background:var(--bg)}
.card{box-sizing:border-box;width:%(w)spx;height:%(h)spx;padding:%(pad)spx %(padx)spx;display:flex;flex-direction:column;
  justify-content:space-between;background:var(--bg);color:var(--ink);font-family:var(--font-body);overflow:hidden}
.top{display:flex;justify-content:space-between;align-items:flex-start}
.mark{display:flex;align-items:center;gap:18px;font-size:34px;font-weight:650;letter-spacing:-0.02em}
.mark img{width:64px;height:64px;border-radius:14px;box-shadow:0 0 0 2px var(--line)}
.event{text-align:right;font-size:22px;line-height:1.35;color:var(--muted)}
.event b{display:block;color:var(--ink);font-weight:600}
h1{margin:0;font-size:%(display)spx;line-height:0.98;font-weight:700;letter-spacing:-0.045em;max-width:12ch;text-wrap:balance}
.figure{margin:%(gap)spx 0 0;font-size:30px;font-weight:500;color:var(--ink);font-variant-numeric:tabular-nums}
.strip{margin-top:6px}
.strip svg{display:block;overflow:visible}
.axis{stroke:var(--line);stroke-width:2}
.loop{fill:var(--accent);opacity:.85}
.median{fill:var(--ink)}
.tick-label,.median-label{font-family:var(--font-body);font-size:20px;fill:var(--muted);font-variant-numeric:tabular-nums}
.median-label{fill:var(--ink);font-weight:600}
.axis-note{margin:4px 0 0;font-size:18px;color:var(--muted)}
"""


def page(cfg, root, size, out_dir):
    """One card as a standalone HTML document; links (theme, logo) are relative to out_dir."""
    cc = cfg["cards"]
    vals = gather(cfg, root)
    evidence = json.loads((root / cfg["measure"]["evidence_json"]).read_text(encoding="utf-8"))
    seconds = loop_seconds(evidence)
    median_s = evidence["summary"]["wall_ms"]["send_to_callback"]["p50"] / 1000
    t = {k: html.escape(fill(v, vals)) for k, v in cc["text"].items() if not k.startswith("_")}
    w, h = size["width"], size["height"]
    scale = h / 720
    padx = 72
    css = CSS % {"w": w, "h": h, "pad": round(56 * scale), "padx": padx, "display": round(112 * scale),
                 "gap": round(22 * scale)}
    rel = lambda p: os.path.relpath(root / p, out_dir)  # noqa: E731
    strip = strip_svg(seconds, median_s, cc, w - 2 * padx, fill(cc["text"]["median_label"], vals))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{t['name']}: {size['name']}</title>
<link rel="stylesheet" href="{rel(cc['theme'])}"><style>{css}</style></head>
<body><main class="card">
<div class="top"><div class="mark"><img src="{rel('brand/logo.svg')}" alt="">{t['name']}</div>
<div class="event"><b>{t['event']}</b>{t['track']}</div></div>
<div><h1>{t['tagline']}</h1><p class="figure">{t['figure']}</p></div>
<div class="strip">{strip}<p class="axis-note">{t['axis_label']}</p></div>
</main></body></html>
"""
