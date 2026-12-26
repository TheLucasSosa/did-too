"""Descriptive row counts for two related pilot arms, with separate denominators."""
import csv
import hashlib
import json
from pathlib import Path
import re

here = Path(__file__).resolve().parent
results = {}
for pilot, arms, total in (("p10", ("both","neither"),21),("p12", ("list","rest"),19)):
    root = here / pilot
    trace = (root / "attempt-01.jsonl").read_bytes()
    manifest = (root / "manifest.json").read_bytes()
    summary = json.loads((root / "attempt-01.summary.json").read_text())
    assert __debug__ and hashlib.sha256(trace).hexdigest() == summary["trace_sha256"]
    assert hashlib.sha256(manifest).hexdigest() == json.loads(trace.splitlines()[0])["hashes"][f"morning/{pilot}/manifest.json"]
    docs = {d["key"]:d for d in json.loads(manifest)["docs"]}
    out = {a:[dict(n=0,hit=0,strict=0) for _ in range(3)] for a in arms}
    matched = {a:set() for a in arms}
    with (root / "attempt-01.pairs.csv").open(newline="") as fp:
        for r in csv.DictReader(fp):
            d = docs[r["key"]]
            visible = r["visible"]
            prompt = d["prompts"][visible]
            if pilot == "p10":
                arm = r["condition"]
                if r["conflict"]!="1" or arm not in arms:continue
                temporary = r["early"]
                text = prompt["color"]["text"]
                flag = int(r["early_win"])
            else:
                arm = r["arm"]
                if r["condition"]!="same" or arm not in arms:continue
                temporary = r["donor"]
                text = prompt["tails"]["color"]["text"]
                flag = int(r["donor_win"])
            m = dict(re.findall(r" ([A-Z]) is (?!available)([a-z]+)\.", text))
            assert len(m)==3 and (m[temporary] == r["color"])==bool(flag)
            matched[arm].add((r["family"],visible,temporary))
            cell = out[arm][list(m).index(temporary)]
            cell["n"] += 1
            cell["hit"] += flag
            cell["strict"] += int(r["strict"])
    assert all(c["n"]==8 for v in out.values() for c in v)
    assert [sum(c["hit"] for c in v) for v in out.values()] == [total,0]
    assert matched[arms[0]]==matched[arms[1]] and len(matched[arms[0]])==24
    results[pilot] = out
print(json.dumps(results,indent=2))
