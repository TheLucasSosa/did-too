"""Shared decoding checks and timings for the morning experiments. Run with assertions enabled."""
import csv,json
from collections import defaultdict
from statistics import median

def read_events(path,base,story,tokenizer,counts):
    if not __debug__: raise RuntimeError("Enable assertions")
    events=list(map(json.loads,path.read_text().splitlines()))
    assert events[-1]["event"]=="complete"
    for f,h in events[0]["hashes"].items():assert story.digest(base/f)==h,f
    g=defaultdict(list)
    for e in events:g[e["event"]].append(e)
    for name,n in counts.items():assert len(g[name])==n,(name,len(g[name]),n)
    assert len(g["attempt"])==sum(len(g[k]) for k in ("read","check","prefill"))
    tok=tokenizer()
    for r in g["read"]+g["check"]:
        seq=r["output"]
        assert len(seq)==r["calls"]==len(r["token_ms"])<=story.CAP and story.STOP not in seq[:-1]
        assert r["stopped"]==(seq[-1]==story.STOP) and (r["stopped"] or len(seq)==story.CAP)
        assert tok.decode(seq[:-1] if r["stopped"] else seq)==r["text"]
        if r["event"]=="check" or "ids_identical" in r:
            assert r["ids_identical"] and r["max_logit_error"]==0
    costs=dict(end=events[-1],counts={k:len(v) for k,v in g.items()},
               ms={k:sum(e["ms"] for e in v) for k,v in g.items() if "ms" in v[0]},
               prefill_ids=sum(r["n"] for r in g["prefill"]),score_ms=sum(r["score_ms"] for r in g["read"]),
               warmup_ms=g["check"][0]["completion_ms"])
    for kind in ("read","check"):
        rows=g[kind]
        costs[kind]={k:sum(r[k] for r in rows) for k in ("calls","input_count","completion_ms","decode_check_ms")}
        costs[kind].update(outputs=sum(len(r["output"]) for r in rows),median_first=median(r["first_ms"] for r in rows),
                           median_completion=median(r["completion_ms"] for r in rows),caps=sum(not r["stopped"] for r in rows),
                           malformed=sum(not r.get("well_formed",True) for r in rows))
    return tok,g,dict(trace_sha256=story.digest(path),costs=costs)

def word(r):
    return r["text"].strip().casefold().removesuffix(".") if r["stopped"] else "!"

def save(path,rows,data):
    with path.with_suffix(".pairs.csv").open("x",newline="") as out:
        w=csv.DictWriter(out,fieldnames=list(dict.fromkeys(key for row in rows for key in row)))
        w.writeheader()
        w.writerows(rows)
    with path.with_suffix(".summary.json").open("x") as out:json.dump(data,out,indent=2)
