"""Shared helpers for Sekejap's scripts (standard library only): repo root, config, atomic JSON writes, RPC choice."""

import json
import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config" / "sekejap.json"


def load_config(path=CONFIG):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path, data):
    """Writes `data` to `path` atomically (temp file + rename), so an interrupted run never leaves half a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def rpc_for(name, chain, env=None):
    """The chain's RPC from config; SEKEJAP_RPC_<CHAIN> (e.g. SEKEJAP_RPC_BASE_SEPOLIA) overrides it."""
    env = os.environ if env is None else env
    return env.get("SEKEJAP_RPC_" + name.upper().replace("-", "_"), chain["rpc"])


def chain_pair(cfg):
    """(reactive chain name, destination chain name) — exactly one of each in config."""
    react = [n for n, c in cfg["chains"].items() if c["reactive"]]
    dest = [n for n, c in cfg["chains"].items() if not c["reactive"]]
    if len(react) != 1 or len(dest) != 1:
        raise ValueError("config must list exactly one reactive chain and one destination chain")
    return react[0], dest[0]
