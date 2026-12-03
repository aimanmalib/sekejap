"""Fills the generated regions of README.md (pure: text in, text out).

A region is `<!-- sekejap:NAME -->` … `<!-- /sekejap:NAME -->`. The template file holds one region per block with
`{{placeholders}}`; each is filled with the same values as BUIDL.md and the video script (evidence.gather) and
replaces the README region of the same name. Words outside the regions stay hand-written.
"""

import re

from buidltext import render

REGION = re.compile(r"<!-- sekejap:([\w-]+) -->\n(.*?)<!-- /sekejap:\1 -->", re.S)


def blocks(text):
    """{name: body} for every region in `text`; a name used twice is an error."""
    out = {}
    for m in REGION.finditer(text):
        if m.group(1) in out:
            raise ValueError(f"region {m.group(1)} appears twice")
        out[m.group(1)] = m.group(2)
    return out


def fill(readme, template, vals):
    """README text with every region replaced by its rendered template block. The README and the template must name
    the same regions, so a block cannot be silently dropped or left behind."""
    want, have = blocks(template), blocks(readme)
    if set(want) != set(have):
        raise KeyError(f"README regions {sorted(have)} differ from template regions {sorted(want)}")
    rendered = {name: render(body, vals) for name, body in want.items()}
    return REGION.sub(lambda m: f"<!-- sekejap:{m.group(1)} -->\n{rendered[m.group(1)]}<!-- /sekejap:{m.group(1)} -->",
                      readme)
