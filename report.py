"""Verify a run pair and export a standalone HTML replay using just Python."""
import argparse
import itertools
import json
from math import isfinite
from pathlib import Path
from story import (CHECKS, COLORS, FORMS, PEOPLE, ROOT, SITES, STOP, digest,
                   require, score)


def read(path):
    events = [json.loads(s) for s in path.read_text().splitlines()]
    require(events and events[-1]["event"] == "complete" and
            not any(e["event"] == "error" for e in events), f"Incomplete run: {path}")
    return events


def collect(run, audit):
    log, checks = read(run), read(audit)
    require(checks[0]["run"] == digest(run) and checks[0]["audit"] == digest(ROOT / "audit.py"),
            "Audit and run are not a pair")
    for filename, expected in log[0]["hashes"].items():
        require(digest(ROOT / filename) == expected, f"Snapshot changed: {filename}")
    docs = json.loads((ROOT / "inputs.json").read_text())
    sanity = [r for r in log if r["event"] == "check"]
    require(len(sanity) == len(CHECKS)*3 and all(r["ids_identical"] and
            r["max_logit_error"] == 0 for r in sanity), "Unstable sanity checks")
    rows = {}
    for r in log + checks:
        if r["event"] not in ("readout", "color_swap"):
            continue
        key = r["form"], r["new"], r.get("site", "source"), r["person"]
        require(key not in rows, "Duplicate readout")
        require(r["calls"] == len(r["output"]) and r["stopped"] == (r["output"][-1] == STOP),
                "Output length or stop mismatch")
        for k, val in score(r["text"], r["stopped"], r["new"]).items():
            require(r[k] == val, f"Inconsistent {k}")
        if r["event"] == "readout":
            require(r["margin"] == r["logits"][r["new"]] - r["logits"][r["old"]], "Margin mismatch")
        rows[key] = r
    require(set(rows) == set(itertools.product(FORMS, COLORS, (*SITES, "source"), PEOPLE)),
            "Missing condition")
    for form, color, person in itertools.product(FORMS, COLORS, PEOPLE):
        clean, identity, suffix, swap = (rows[form, color, s, person]
                                         for s in ("clean", "identity", "suffix", "source"))
        require(clean["output"] == identity["output"] and identity["max_logit_error"] == 0,
                "Identity intervention failed")
        require(swap["kv_equal"] and swap["reproduced"] and swap["output"] == suffix["output"]
                and swap["logits"] == suffix["logits"], "Complement failed")
        for site in SITES:
            trial = rows[form, color, site, person]
            require(trial["pull"] == clean["margin"] - trial["margin"], "Pull mismatch")
    maps = {e["form"]:e["values"] for e in checks if e["event"] == "distances"}
    for form, pair in docs.items():
        doc = pair[COLORS[0]]
        pos = doc["edit"]
        require(len(maps[form]) == 36, "Missing layers")
        for i, layer in enumerate(maps[form]):
            require(len(layer) == len(doc["prefix"]) and all(isfinite(d) and 0 <= d <= 2 for d in layer),
                    "Invalid map")
            require(not any(layer[:pos]) and (i or not any(layer[pos+1:])), "Causal invariant failed")
    # This page tells the v1 story. Do not silently attach its claims to contrary data.
    require(all(r["correct"] for r in rows.values()), "Answers changed. Review the narrative first.")
    return dict(docs=docs, maps=maps, rows=[{k:r[k] for k in
                ("form", "new", "person", "text", "output", "logits")} | {"site":s}
                for (_, _, s, _), r in rows.items()])


def page(data):
    template = (ROOT / "viewer.html").read_text()
    payload = json.dumps(data, separators=(",", ":"), allow_nan=False).replace("<", r"\u003c")
    require(template.count("/*RUN_DATA*/") == 1, "Missing data slot")
    return template.replace("/*RUN_DATA*/", payload)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, default=ROOT / "runs/v1.jsonl")
    parser.add_argument("--audit", type=Path, default=ROOT / "runs/audit.jsonl")
    parser.add_argument("--out", type=Path, default=ROOT / "index.html")
    args = parser.parse_args()
    data = collect(args.run, args.audit)
    args.out.write_text(page(data))
    print(f"Verified {len(data['rows'])} readouts including audits. Wrote {args.out.name}")
