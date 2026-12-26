"""Independent ID replay, branch matching, and decoded word checks for overnight pilots."""
import json
import sys
from collections import Counter
from pathlib import Path
from time import perf_counter

t=perf_counter()
p=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(p.parent))
from materials import BASE, story, tokenizer, require

events=[json.loads(line) for line in p.read_text().splitlines()]
assert events[-1]["event"]=="complete"
assert all(story.digest(BASE/path)==digest for path,digest in events[0]["hashes"].items())
tok=tokenizer()
manifest=json.loads((p.parent/"manifest.json").read_text())
docs={d["key"]:d for d in manifest["docs"]}
kinds=Counter()
answers=Counter()
traces={}
seen=set()
for r in events:
    if r["event"] not in ("read","check"):
        continue
    out=r["output"]
    assert len(out)==r["calls"]==len(r["token_ms"])<=story.CAP
    assert (out[-1]==story.STOP)==r["stopped"] and story.STOP not in out[:-1]
    assert len(out)==story.CAP or r["stopped"]
    assert tok.decode(out[:-1] if r["stopped"] else out,skip_special_tokens=False)==r["text"]
    if r["event"]=="check":
        assert r["ids_identical"] and r["max_logit_error"]==0
        continue
    doc=docs[r["key"]]
    i=r["person"]
    q=doc["queries"][doc["names"][i]]
    assert len(q["ids"])==r["input_count"]
    assert tok.encode(q["prompt"],add_special_tokens=False)==doc["prefix"]+doc["legend"]+q["ids"]
    word=r["text"].strip().lower().removesuffix(".")
    assert (word==doc["mapping"][doc["label"]] and r["stopped"])==r["correct"]
    key=(doc["key"],r["condition"],r["donor"],i)
    assert key not in traces
    traces[key]=r
    answers[r["text"]]+=1
    kinds[r["condition"]]+=1
    for s,token in doc["colors"].items():
        assert tok.decode([token])==s
        if token==out[0]:
            assert r["scores"][s]==r["argmax"]
            seen.add(key)

for d in docs.values():
    for cond in manifest["conditions"]:
        for donor in ([None] if cond in ("clean","identity") else d["donors"]):
            for actor in (0,1):
                row=traces[d["key"],cond,donor,actor]
                if cond=="identity":
                    clean=traces[d["key"],"clean",None,actor]
                    assert row["scores"]==clean["scores"] and row["output"]==clean["output"]
    alt=next(other for other in docs.values() if other["family"]==d["family"] and
             other["form"]==d["form"] and other["label"]==d["label"] and
             other["legend_number"]!=d["legend_number"])
    assert d["prefix"]==alt["prefix"] and d["gold"]==alt["gold"]
    a,b=d["donors"]
    assert d["mapping"][a]==alt["mapping"][b] and d["mapping"][b]==alt["mapping"][a]

print(json.dumps(dict(trace=story.digest(p),counts=kinds,answers=answers,
                      generated_first_color=len(seen),total=len(traces),
                      elapsed_s=perf_counter()-t),indent=2))
