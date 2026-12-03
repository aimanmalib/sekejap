"""Reads what the live run leaves behind (deployments/<chain>.json, docs/evidence/latency.json) and turns it into
the placeholder values shared by the BUIDL form text and the video script, so both quote the same figures."""

import json

from buidltext import values


def _json(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def gather(cfg, root):
    dep_dir = root / cfg["submission"]["deployments_dir"]
    deployments = {n: d for n in cfg["chains"] if (d := _json(dep_dir / f"{n}.json"))}
    return values(cfg, deployments, _json(root / cfg["measure"]["evidence_json"]))
