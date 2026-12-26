"""Recount P11's existing table-only cases by printed row, keeping both maps paired."""
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

root = Path(__file__).resolve().parent
docs = {d["key"]: d for d in json.loads((root / "manifest.json").read_text())["docs"]}
summary = json.loads((root / "attempt-01.summary.json").read_text())
trace = (root / "attempt-01.jsonl").read_bytes()
assert __debug__ and hashlib.sha256(trace).hexdigest() == summary["trace_sha256"]
assert hashlib.sha256((root / "manifest.json").read_bytes()).hexdigest() == json.loads(trace.splitlines()[0])["hashes"]["morning/p11/manifest.json"]
outputs = {}
for event in map(json.loads, trace.splitlines()):
    if event["event"] == "read" and event["arm"] == "table":
        sel = event["selection"]
        outputs[event["key"], sel["letter"], sel["donor"], event["target"]] = event["text"].strip().lower().removesuffix(".") if event["stopped"] else "!"
groups = defaultdict(list)
stats = defaultdict(Counter)
family = defaultdict(Counter)
with (root / "attempt-01.pairs.csv").open(newline="") as file:
    for r in csv.DictReader(file):
        if r["condition"] != "same" or r["arm"] != "table":
            continue
        k, i, f = r["visible"], r["donor"], r["family"]
        text = docs[r["key"]]["prompts"][k]["color"]["text"]
        avail = re.findall(r" ([A-Z]) is available\.", text)
        colors = dict(re.findall(r" ([A-Z]) is (?!available)([a-z]+)\.", text))
        assert len(avail) == 3 and set(avail) == set(colors)
        a, b = avail.index(i), list(colors).index(i)
        answer = lambda t: outputs[r["key"], k, i, t]
        hit = answer("color") == colors[i]
        row_hit = answer("color") == list(colors.values())[a]
        strict = hit and answer("letter") == k.lower() and answer("named_color") == colors[k] and int(r["stable"]) == 1
        assert hit == bool(int(r["donor_win"])) and strict == bool(int(r["strict"]))
        counts = dict(n=1, different_index=int(a!=b), donor=int(hit), same_index_answer=int(row_hit), strict=int(strict))
        for name in ("all",f"availability_{a+1}",f"color_{b+1}"):
            stats[name].update(counts)
        family[f].update({f"availability_{a+1}": int(hit),f"color_{b+1}": int(hit)})
        groups[f,k,i].append((a,b,colors[i],hit,strict))
assert len(groups) == 24 and stats["all"]["donor"] == 33 and stats["all"]["strict"] == 32
paired = Counter()
for x,y in groups.values():
    assert x[:2] == y[:2] and x[2] != y[2]
    paired.update(dict(pairs=1, both=int(x[3] and y[3]), both_strict=int(x[4] and y[4])))
print(json.dumps(dict(counts=stats, family_hits=family, paired=paired), indent=2, sort_keys=True))
