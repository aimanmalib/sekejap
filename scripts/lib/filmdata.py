"""Data the film draws on screen, from the evidence only (pure: data in, strings out).

Each value is a JSON string that video/index.tmpl reads from a data attribute: the take's stamped lines (replayed at
1x), the per-loop legs of the measured run (one stacked bar per loop), the three explorer captures of the take with
their chain clocks, and the contract lines the guard scene shows, cut from the source file named in config.
"""

import json
import re
from datetime import datetime, timezone

from legs import complete, legs

HASH = re.compile(r"0x[0-9a-fA-F]{64}")
SHOT_CHAIN = {"origin": "dest", "rvm": "react", "callback": "dest"}


def short(text):
    """Long hashes as 0x1234ab…cdef12, so a terminal line fits the frame (the explorer scene shows them whole)."""
    return HASH.sub(lambda m: m.group(0)[:8] + "…" + m.group(0)[-6:], text)


def utc_time(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%H:%M:%S")


def take_data(take):
    start = take["started_utc"]
    return {"start_utc": start, "start_s": _seconds_of_day(start),
            "lines": [{"t": ln["t"], "text": short(ln["text"])} for ln in take["lines"]],
            "end_t": take["lines"][-1]["t"],
            "block_s": f"{take['loop']['legs']['block_ms']['origin_to_callback'] / 1000:.1f} s"}


def _seconds_of_day(iso):
    d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return d.hour * 3600 + d.minute * 60 + d.second + d.microsecond / 1e6


def bars(evidence):
    """[send→swap seen, →Lasna seen, →callback seen] ms per complete loop, on the script's wall clock. The three
    parts add up to send→callback; when the callback was seen before the Lasna log, the last part is 0."""
    out = []
    for lp in evidence["loops"]:
        if complete(lp):
            w = legs(lp)["wall_ms"]
            origin, total = w["send_to_origin"], w["send_to_callback"]
            rvm = min(origin + w["origin_to_rvm"], total)
            out.append([origin, rvm - origin, total - rvm])
    return out


def shots(take, chains, pair, assets):
    react, dest = pair
    names = {"react": chains[react]["name"], "dest": chains[dest]["name"]}
    out = []
    for leg, side in SHOT_CHAIN.items():
        p = take["loop"][leg]
        out.append({"leg": leg, "src": f"{assets}/{leg}.png", "chain": names[side], "tx": p["tx"],
                    "block": p["block"], "time": utc_time(p["block_ts"])})
    return out


def code_lines(source, excerpt):
    """`excerpt["lines"]` lines from the first line containing `excerpt["from"]`, each with its file line number and
    whether it holds one of the `highlight` substrings."""
    rows = source.splitlines()
    start = next(i for i, r in enumerate(rows) if excerpt["from"] in r)
    return [{"n": i + 1, "text": rows[i], "hi": any(h in rows[i] for h in excerpt["highlight"])}
            for i in range(start, min(start + excerpt["lines"], len(rows)))]


def film_texts(take, evidence, chains, pair, assets, source, excerpt):
    data = {"take": take_data(take), "bars": bars(evidence), "shots": shots(take, chains, pair, assets),
            "code": code_lines(source, excerpt)}
    return {k: json.dumps(v, separators=(",", ":"), ensure_ascii=False) for k, v in data.items()}
