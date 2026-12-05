"""Fills docs/hantar/buidl.template.md into BUIDL.md (pure: template + evidence in, text out).

Placeholders are `{{name}}`. Every value comes from config, deployments/<chain>.json or latency.json; a value whose
source does not exist yet becomes a visible pending mark, so a draft can be read before the live run and
`--check` can refuse it until nothing is pending.
"""

import re

from headlinks import head_links, video_links
from legs import complete
from report import clock_skew_ms, fmt_ms, rvm_seen_late, skew_note, stats_table

PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")


def pending(sub, what):
    return f"{sub['pending_mark']}: {what}⟩"


def _contracts(cfg, deployments):
    sub = cfg["submission"]
    rows = ["| Contract | Chain | Address |", "|---|---|---|"]
    for chain_name, dep in deployments.items():
        chain, v = cfg["chains"][chain_name], cfg["verifiers"].get(chain_name, {})
        for key, rec in dep.get("contracts", {}).items():
            addr = rec["address"]
            link = rec.get("source") or v.get("link", "{address}").format(chain_id=chain["chain_id"], address=addr)
            rows.append(f"| {sub['contract_labels'].get(key, key)} | {chain['name']} | [`{addr}`]({link}) |")
    if len(rows) == 2:
        return pending(sub, "deployments/ is empty until scripts/deploy.sh runs")
    return "\n".join(rows)


def _hashes(cfg, evidence):
    sub = cfg["submission"]
    done = [lp for lp in (evidence or {}).get("loops", []) if complete(lp)][: int(sub["hash_loops"])]
    if not done:
        return pending(sub, "no complete loop in docs/evidence/latency.json yet")
    base_x, lasna_x = cfg["chains"]["base-sepolia"]["explorer_tx"], cfg["chains"]["lasna"]["explorer_tx"]
    out = []
    for lp in done:
        out += [f"{lp['kind'].capitalize()} order #{lp['order_id']}:",
                f"1. Swap that moves the price (Base Sepolia): {base_x}{lp['origin']['tx']}",
                f"2. Reactive transaction (Lasna): {lasna_x}{lp['rvm']['tx']}",
                f"3. Callback that sells the order (Base Sepolia): {base_x}{lp['callback']['tx']}", ""]
    return "\n".join(out).rstrip()


def _judge_loop(cfg, evidence):
    """The first complete loop as one line of three explorer links, for the judges' two-minute path."""
    sub = cfg["submission"]
    done = [lp for lp in (evidence or {}).get("loops", []) if complete(lp)]
    if not done:
        return pending(sub, "no complete loop in docs/evidence/latency.json yet")
    lp, base_x, lasna_x = done[0], cfg["chains"]["base-sepolia"]["explorer_tx"], cfg["chains"]["lasna"]["explorer_tx"]
    return (f"{lp['kind']} order #{lp['order_id']}: [swap on Base Sepolia]({base_x}{lp['origin']['tx']}) → "
            f"[reactive tx on Lasna]({lasna_x}{lp['rvm']['tx']}) → [sale on Base Sepolia]({base_x}{lp['callback']['tx']})")


def values(cfg, deployments, evidence):
    """Every placeholder's value. Missing sources give pending marks, never a guessed number."""
    sub, pcts = cfg["submission"], cfg["measure"]["percentiles"]
    s = (evidence or {}).get("summary") or {}
    v = {"track": sub["track"], "repo_url": sub["repo_url"],
         "video_url": sub["video_url"] or pending(sub, "the owner uploads the demo video"),
         "video_links": video_links(sub, pending(sub, "the owner uploads the demo video")),
         "contracts": _contracts(cfg, deployments), "loop_hashes": _hashes(cfg, evidence),
         "judge_loop": _judge_loop(cfg, evidence),
         "base_block": fmt_ms(cfg["chains"]["base-sepolia"]["block_seconds"] * 1000),
         "head_links": head_links(cfg, lambda what: pending(sub, what))}
    if s.get("complete"):
        md = cfg["measure"]["evidence_md"]
        v["evidence_link"] = f"[`{md}`]({md})"
        blk, wall = s["block_ms"]["origin_to_callback"], s["wall_ms"]["send_to_callback"]
        v.update(loops_complete=str(s["complete"]), loops_run=str(s["loops"]),
                 full_loop_block_p50=fmt_ms(blk["p50"]), full_loop_block_p95=fmt_ms(blk["p95"]),
                 full_loop_block_max=fmt_ms(blk["max"]), full_loop_wall_p50=fmt_ms(wall["p50"]),
                 full_loop_wall_p95=fmt_ms(wall["p95"]), rvm_seen_late=f"{rvm_seen_late(evidence['loops'])} of {s['complete']} loops",
                 clock_skew=fmt_ms(clock_skew_ms(s["block_ms"])),
                 latency_table="\n".join(stats_table(s["block_ms"], ["origin_to_rvm", "rvm_to_callback",
                                                                     "origin_to_callback"], pcts)
                                          + skew_note(s["block_ms"])))
    else:
        miss = pending(sub, "scripts/measure.py has not run")
        v["evidence_link"] = pending(sub, "scripts/measure.py writes the per-loop evidence file")
        for k in ("loops_complete", "loops_run", "full_loop_block_p50", "full_loop_block_p95", "full_loop_block_max",
                  "full_loop_wall_p50", "full_loop_wall_p95", "latency_table", "rvm_seen_late", "clock_skew"):
            v[k] = miss
    return v


def render(template, vals):
    unknown = sorted(set(PLACEHOLDER.findall(template)) - set(vals))
    if unknown:
        raise KeyError(f"template uses unknown placeholders: {', '.join(unknown)}")
    return PLACEHOLDER.sub(lambda m: vals[m.group(1)], template)


def pending_lines(text, cfg):
    mark = cfg["submission"]["pending_mark"]
    return [ln for ln in text.splitlines() if mark in ln]
