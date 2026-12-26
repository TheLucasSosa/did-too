"""Offline paired reconstruction. Never counts shared baselines as independent items."""
import csv
import json
from pathlib import Path
import sys
from collections import Counter, defaultdict
from statistics import mean,median
from materials import HERE,BASE,CONDITIONS,FORMS,story,require

def paired(doc,alt,cond,rows):
    def get(arm,person):
        return rows[doc["key"],arm,None if arm in ("clean","identity") else alt,person]
    gold=doc["gold"]
    target=doc["mapping"][alt]
    foil=next(c for c in doc["mapping"].values() if c not in (gold,target))
    def answer(r):
        return r["text"].strip().casefold().removesuffix(".") if r["well_formed"] else "!"
    first,second=(answer(get(cond,i)) for i in range(2))
    selective=int(first==gold and second==target)
    third=int(first==gold and second==foil)
    out=dict(key=doc["key"],family=doc["family"],form=doc["form"],source=doc["label"],donor=alt,
             legend=doc["legend_number"],condition=cond,gold=gold,target=target,foil=foil,
             first=first,second=second,clean_pair=int(all(get("clean",i)["correct"] for i in range(2))),
             correct=int(first==gold and second==gold),selective=selective,foil_only=third,
             signed=selective-third,mirror=int(first==target and second==gold),
             both_wrong=int(first!=gold and second!=gold),both_donor=int(first==second==target))
    for i in range(2):
        for name,func in (("title",str.title),("lower",str.lower)):
            def margin(arm):
                sc=get(arm,i)["scores"]
                return sc[func(target)]-sc[func(foil)]
            out[name+str(i)]=margin(cond)-margin("clean")
    return out

def summary(filepath):
    events=list(map(json.loads,filepath.read_text().splitlines()))
    require(events[-1]["event"]=="complete","Incomplete run")
    for name,value in events[0]["hashes"].items():
        require(story.digest(BASE/name)==value,"Changed input "+name)
    groups=defaultdict(list)
    for r in events:
        groups[r["event"]].append(r)
    reads=groups["read"]
    require(len(reads)==1536 and len(groups["check"])==12,"Missing generations")
    require(len(groups["restore"])==288 and all(r["exact"] for r in groups["restore"]),"Restores")
    require(len(groups["prefill"])==552,"Missing prefill")
    require(len(groups["attempt"])==len(groups["check"])+len(reads)+len(groups["prefill"]),"Attempts")
    rows={(r["key"],r["condition"],r["donor"],r["person"]):r for r in reads}
    require(len(rows)==len(reads),"Duplicate")
    docs=json.loads((HERE/"manifest.json").read_text())["docs"]
    pairs=[paired(doc,d,c,rows) for doc in docs for d in doc["donors"] for c in CONDITIONS]
    result={}
    for f in FORMS:
        result[f]={}
        for cond in CONDITIONS:
            batch=[p for p in pairs if p["form"]==f and p["condition"]==cond]
            counts={k:sum(p[k] for p in batch) for k in
                    ("clean_pair","correct","selective","foil_only","signed","mirror","both_wrong","both_donor")}
            by=defaultdict(list)
            for p in batch:
                by[p["family"],p["source"],p["donor"]].append(p)
            require(len(by)==24 and all(len(v)==2 for v in by.values()),"Pair group missing")
            counts["cross"]=sum(all(p["selective"] for p in v) for v in by.values())
            counts["from_clean"]=sum(p["selective"]*p["clean_pair"] for p in batch)
            counts["actor_gold"]=[sum(p[k]==p["gold"] for p in batch) for k in ("first","second")]
            counts["actor_donor"]=[sum(p[k]==p["target"] for p in batch) for k in ("first","second")]
            counts["shift"]={k:mean(p[k] for p in batch) for k in ("title0","title1","lower0","lower1")}
            counts["shift"]["title_diff"]=counts["shift"]["title1"]-counts["shift"]["title0"]
            result[f][cond]=counts
    family={}
    for item in sorted(set(p["family"] for p in pairs)):
        family[item]={}
        for f in FORMS:
            group=[p for p in pairs if p["family"]==item and p["form"]==f]
            def signed(c):
                return mean(p["signed"] for p in group if p["condition"]==c)
            family[item][f]=signed("write")-signed("neutral")
        family[item]["contrast"]=family[item]["ellipsis"]-family[item]["overt"]
    clean=[r for r in reads if r["condition"]=="clean"]
    source=[r for r in reads if r["condition"]=="source"]
    main=[r for r in reads if r["condition"] in CONDITIONS]
    result["families"]=family
    result["control"]={cond:dict(n=len(sub),changed_ids=sum(not r["ids_identical"] for r in sub),
                              maxerr=max(r["max_logit_error"] for r in sub))
                       for cond in ("joined","identity","reset")
                       for sub in [[r for r in reads if r["condition"]==cond]]}
    result["propagation"]={k:sum(r["changed"] for r in groups["influence"] if r["part"]==k)
                           for k in ("phrase","neutral","cue","source")}
    result["quality"]=dict(main=len(main),clean=len(clean),correct=sum(r["correct"] for r in clean),
                           malformed=sum(not r["well_formed"] for r in main),caps=sum(r["capped"] for r in main),
                           all_malformed=sum(not r["well_formed"] for r in reads),all_caps=sum(r["capped"] for r in reads))
    costs=dict(end=events[-1],counts={k:len(v) for k,v in groups.items()},
               ms={k:sum(e["ms"] for e in v) for k,v in groups.items() if "ms" in v[0]},
               prefill_ids=sum(r["n"] for r in groups["prefill"]))
    for kind,gen in (("main",main),("all_reads",reads),("checks",groups["check"])):
        costs[kind]={k:sum(r[k] for r in gen) for k in ("input_count","calls","first_ms","completion_ms","decode_check_ms")}
        costs[kind]["outputs"]=sum(len(r["output"]) for r in gen)
        costs[kind]["median_first"]=median(r["first_ms"] for r in gen)
        costs[kind]["median_completion"]=median(r["completion_ms"] for r in gen)
    costs["score_ms"]=sum(r["score_ms"] for r in reads)
    costs["warmup_ms"]=groups["check"][0]["completion_ms"]
    result["costs"]=costs
    result["run_sha256"]=story.digest(filepath)
    return pairs,result

if __name__=="__main__":
    p=HERE/sys.argv[1]
    pairs,data=summary(p)
    with p.with_suffix(".pairs.csv").open("x",newline="") as fp:
        writer=csv.DictWriter(fp,fieldnames=list(pairs[0]))
        writer.writeheader()
        writer.writerows(pairs)
    with p.with_suffix(".summary.json").open("x") as fp:
        json.dump(data,fp,indent=2)
    print(json.dumps(data["quality"]))
