"""Paired conditional task on disjoint fixtures."""
import json,sys,csv
from collections import Counter,defaultdict
from statistics import median
from materials import HERE,BASE,story,tokenizer,require

def score(path):
    events=list(map(json.loads,path.read_text().splitlines()))
    assert events[-1]["event"]=="complete"
    for f,h in events[0]["hashes"].items():assert story.digest(BASE/f)==h
    g=defaultdict(list)
    for e in events:g[e["event"]].append(e)
    for name,n in dict(read=232,history=48,replayed=32,check=12,block=8).items():assert len(g[name])==n
    assert len(g["attempt"])==244+len(g["prefill"])
    tok=tokenizer()
    docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
    records={}
    for e in g["check"]+g["read"]:
        seq=e["output"]
        assert len(seq)==e["calls"]==len(e["token_ms"])<=story.CAP and story.STOP not in seq[:-1]
        assert e["stopped"]==(seq[-1]==story.STOP)
        assert tok.decode(seq[:-1] if e["stopped"] else seq)==e["text"]
        if e["event"]=="check" or e["target"]=="identity":
            assert e["ids_identical"] and e["max_logit_error"]==0
        if e["event"]=="read":
            records[e["key"],e["first"],e.get("letter"),e["target"]]=e
    assert len(records)==232
    pairs=[]
    for e in g["history"]:
        f,k,key=e["first"],e["letter"],e["key"]
        d=docs[key]
        m=d["mapping"]
        mode="imposed" if f=="actor" else "natural"
        one=records[key,f,None,"first"]
        assert e["ids"]==(d["forced"][k] if f=="actor" else one["output"][:-1] if one["stopped"] else one["output"])
        reply=tok.decode(e["ids"])
        def norm(s): return s.strip().removesuffix(".").lower()
        valid_first=f=="actor" or (one["stopped"] and norm(reply)==k.lower())
        row=dict(key=key,family=d["family"],form=d["form"],mode=mode,actor_letter=d["actor"],target=k,
                 differ=int(k!=d["actor"]),first_reply=reply,first_ok=int(valid_first),same_ids=int(e["ids"]==d["forced"][k]))
        for t in ("actor","previous","named","repeat"):
            r=records[key,f,k,t]
            val=norm(r["text"]) if r["stopped"] else "!"
            expected={"actor":m[d["actor"]],"previous":m[k],"named":m[k],"repeat":k.lower()}[t]
            assert r["correct"]==(val==expected)
            row[t]=r["text"]
            row[t+"_ok"]=int(val==expected)
            row[t+"_invalid"]=int(val not in ([x.lower() for x in m] if t=="repeat" else m.values()))
        row["joint"]=int(valid_first and row["previous_ok"])
        pairs.append(row)
    def stats(batch):
        result=dict(n=len(batch))
        for x in ("first_ok","joint","previous_ok","actor_ok","named_ok","repeat_ok","same_ids",
                  "previous_invalid","actor_invalid","named_invalid","repeat_invalid"):
            result[x]=sum(r[x] for r in batch)
        by=defaultdict(list)
        for r in batch:by[r["key"]].append(r)
        result["all_three"]=sum(len(v)==3 and all(row["joint"] for row in v) for v in by.values())
        return result
    s=dict(trace_sha256=story.digest(path),actor_first_correct=sum(e["correct"] for e in g["read"]
            if e["target"]=="first" and e["first"]=="actor"))
    for mode in ("natural","imposed"):
        batch=[r for r in pairs if r["mode"]==mode]
        s[mode]={"all":stats(batch),"different":stats([r for r in batch if r["differ"]]),
                 "families":{name:stats([r for r in batch if r["family"]==name]) for name in sorted(set(r["family"] for r in batch))}}
    pairs.sort(key=lambda r:(r["key"],r["target"],r["mode"]))
    match=[(x,y) for x,y in zip(pairs[::2],pairs[1::2],strict=True)]
    assert all(x["key"]==y["key"] and x["target"]==y["target"] and x["mode"]=="imposed" and y["mode"]=="natural" for x,y in match)
    s["paired_counts"]={name:dict(Counter(str(x["joint"])+str(y["joint"]) for x,y in match if rule(y)))
                for name,rule in [("all",lambda y:True),("same_ids",lambda y:y["same_ids"])]}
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
    s["costs"]=costs
    return pairs,s

if __name__=="__main__":
    path=HERE/sys.argv[1]
    rows,s=score(path)
    with path.with_suffix(".pairs.csv").open("x",newline="") as out:
        w=csv.DictWriter(out,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with path.with_suffix(".summary.json").open("x") as out: json.dump(s,out,indent=2)
    print(s["natural"]["all"],s["imposed"]["all"])
