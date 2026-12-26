"""Same metrics as P01. Match shared arms between processes before aggregation."""
import sys
import csv
from collections import Counter,defaultdict
from statistics import mean,median
import importlib.util
import json
from materials import BASE, HERE, P01, story, require, CONDITIONS, FORMS

spec=importlib.util.spec_from_file_location("p01pairs",P01/"summarize.py")
previous=importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)

def summarize(path):
    g=defaultdict(list)
    events=list(map(json.loads,path.read_text().splitlines()))
    require(events[-1]["event"]=="complete","Incomplete")
    for name,value in events[0]["hashes"].items():
        require(story.digest(BASE/name)==value,"Changed input "+name)
    for e in events:
        g[e["event"]].append(e)
    for k,n in dict(check=12,read=1632,prefill=600,restore=96,attempt=2244,influence=480).items():
        require(len(g[k])==n,k)
    require(all(r["exact"] for r in g["restore"]),"Incomplete restores")
    old=[e for e in map(json.loads,(P01/"attempt-02.jsonl").open()) if e["event"]=="read"]
    def key(r):
        return r["key"],r["condition"],r["donor"],r["person"]
    rows={key(e):e for e in g["read"]}
    require(len(rows)==1632,"Duplicate")
    shared=[r for r in old if r["condition"] in ("clean","identity","both","source")]
    require(len(shared)==576,"Shared arm mismatch")
    mismatches=[key(e) for e in shared if any(e[f]!=rows[key(e)][f] for f in ("output","scores","argmax"))]
    docs=json.loads((HERE/"manifest.json").read_text())["docs"]
    lookup={d["key"]:d for d in docs}
    pairs=[previous.paired(d,a,c,rows) for d in docs for a in d["donors"] for c in CONDITIONS]
    require(len(pairs)==864,"Incomplete pairs")
    results=dict(sha256=story.digest(path),shared=len(shared),mismatches=mismatches)
    for form in FORMS:
        results[form]={}
        for cond in CONDITIONS:
            batch=[p for p in pairs if p["form"]==form and p["condition"]==cond]
            counts={k:sum(p[k] for p in batch) for k in
                    ("clean_pair","correct","selective","foil_only","signed","mirror","both_wrong","both_donor")}
            counts.update(n=len(batch),from_clean=sum(p["selective"]*p["clean_pair"] for p in batch),
                          actor_donor=[sum(p[k]==p["target"] for p in batch) for k in ("first","second")],
                          actor_gold=[sum(p[k]==p["gold"] for p in batch) for k in ("first","second")],
                          shift={k:mean(p[k] for p in batch) for k in ("title0","title1","lower0","lower1")})
            for name,fields in [("cross",("family","source","donor")),("dual",("key",))]:
                groups=defaultdict(list)
                for p in batch:
                    groups[tuple(p[x] for x in fields)].append(p)
                require(len(groups)==24 and all(len(v)==2 for v in groups.values()),"Incomplete crossover")
                counts[name]=sum(all(p["selective"] for p in v) for v in groups.values())
            results[form][cond]=counts
    results["family"]={}
    for item in sorted(set(p["family"] for p in pairs)):
        family={}
        for form in FORMS:
            batch=[p for p in pairs if p["family"]==item and p["form"]==form]
            def signed(cond):
                return mean(p["signed"] for p in batch if p["condition"]==cond)
            family[form]=dict(stale_minus_clean=signed("stale")-signed("clean"),
                              predicate_advantage=signed("fresh_neutral")-signed("fresh_phrase"))
        family["difference"]={k:family["ellipsis"][k]-family["overt"][k] for k in family["ellipsis"]}
        results["family"][item]=family
    results["controls"]={c:dict(n=len(group),maxerr=max(r["max_logit_error"] for r in group),
                              changed=sum(not r["ids_identical"] for r in group))
                            for c in ("identity","reset") for group in [[e for e in g["read"] if e["condition"]==c]]}
    results["influenced"]=Counter(e["part"] for e in g["influence"] if e["changed"])
    results["costs"]=dict(end=events[-1],counts={k:len(v) for k,v in g.items()},
                          ms={k:sum(e["ms"] for e in v) for k,v in g.items() if "ms" in v[0]},
                          prefill_ids=sum(r["n"] for r in g["prefill"]),
                          score_ms=sum(r["score_ms"] for r in g["read"]))
    for name,group in [("main",[r for r in g["read"] if r["condition"] in CONDITIONS]),
                       ("reads",g["read"]),("checks",g["check"])]:
        stats={k:sum(r[k] for r in group) for k in ("calls","input_count","completion_ms","decode_check_ms")}
        stats.update(n=len(group),outputs=sum(len(r["output"]) for r in group),
                     median_first=median(r["first_ms"] for r in group),
                     median_completion=median(r["completion_ms"] for r in group),
                     capped=sum(not r["stopped"] for r in group))
        if name!="checks":
            stats.update(malformed=sum(not r["well_formed"] for r in group),
                         invalid=Counter(r["condition"] for r in group if
                          r["text"].strip().lower().removesuffix(".") not in lookup[r["key"]]["mapping"].values()))
        results["costs"][name]=stats
    return pairs,results

if __name__=="__main__":
    path=HERE/sys.argv[1]
    pairs,results=summarize(path)
    with path.with_suffix(".pairs.csv").open("x",newline="") as out:
        w=csv.DictWriter(out,fieldnames=list(pairs[0]))
        w.writeheader()
        w.writerows(pairs)
    with path.with_suffix(".summary.json").open("x") as out:
        json.dump(results,out,indent=2)
    print("P01/P02 shared mismatches:",len(results["mismatches"]))
