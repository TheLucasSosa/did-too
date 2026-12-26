"""Prespecified paired scoring. The unit within a family is a pair of prior IDs."""
import json
import sys
import csv
from collections import Counter
from statistics import mean,median
from materials import HERE, ROOT, QUESTIONS, ARMS, OVERLAPS, require, story

BASELINES=("dense","clean")

def score(plan,answers):
    docs={d["key"]:d for d in plan["docs"]}
    lookup={}
    counts=Counter()
    for row in answers:
        key,k,r,arm,q=(row[f] for f in ("key","old","r","arm","q"))
        d=docs[key]
        p=d["palettes"][r]
        word=row["text"].strip().lower().removesuffix(".") if row["stopped"] else ""
        expected=p["gold"][q].lower()
        allowed=list(d["keys"].lower()) if q=="id" else list(p["mapping"].values())
        ok=word==expected
        require(ok==row["correct"],"Score mismatch")
        require((key,k,r,arm,q) not in lookup, "Duplicate")
        lookup[key,k,r,arm,q]=(word,ok)
        cell=(arm,d["overlap"],q)
        for f,v in (("n",1),("valid",word in allowed),("correct",ok),("cap",row["capped"]),
                    ("malformed",not row["well_formed"]),("former",q=="chosen" and word==p["mapping"][k])):
            counts[cell,f]+=int(v)
    require(len(lookup)==2880,"Missing answers")
    checks=[]
    for arm in ARMS:
        for group in OVERLAPS:
            for q in QUESTIONS:
                stats={f:counts[(arm,group,q),f] for f in ("n","correct","valid","cap","malformed","former")}
                n=stats["n"]
                require(n==48,"Missing cell")
                passed=(stats["valid"]>=.95*n and
                        ((arm not in BASELINES and q=="chosen") or stats["correct"]>=.85*n))
                checks.append(dict(arm=arm,overlap=group,q=q,**stats,passed=passed))
    pairs=[]
    for key,d in docs.items():
        now,a,b=d["keys"]
        for r,p in enumerate(d["palettes"]):
            m=p["mapping"]
            def get(k,arm,q):
                return lookup[key,k,r,arm,q]
            baseline=all(get(k,z,q)[1] for z in BASELINES for q in QUESTIONS for k in (a,b))
            for arm in ARMS:
                direct=all(get(k,arm,q)[1] for k in (a,b) for q in QUESTIONS[:-1])
                x,y=[get(k,arm,"chosen")[0] for k in (a,b)]
                expected=(x,y)==(m[a],m[b])
                inverse=(x,y)==(m[b],m[a])
                pairs.append(dict(key=key,family=d["family"],order=d["order"],overlap=d["overlap"],
                                  palette=r,arm=arm,current=now,old_a=a,old_b=b,gold=m[now],
                                  expected_a=m[a],expected_b=m[b],actual_a=x,actual_b=y,
                                  clean=baseline,direct=direct,predicted=expected,
                                  strict=expected and direct and baseline,reverse=inverse,
                                  strict_reverse=inverse and direct and baseline,
                                  same=x==y and x in m.values(),both_correct=x==y==m[now]))
    families=sorted({d["family"] for d in docs.values()})
    results={}
    for arm in ARMS:
        z={(p["family"],p["order"],p["palette"],p["overlap"]):p for p in pairs if p["arm"]==arm}
        conditions={}
        for group in OVERLAPS:
            rows=[p for p in z.values() if p["overlap"]==group]
            counts={name:sum(p[name] for p in rows) for name in
                    ("strict","predicted","reverse","strict_reverse","same","both_correct","direct","clean")}
            counts["family"]={f:sum(p["strict"] for p in rows if p["family"]==f) for f in families}
            counts["all_three"]=sum(all(z[f,o,r,group]["strict"] for r in range(3))
                                    for f in families for o in range(2))
            conditions[group]=counts
        discord=Counter()
        for f in families:
            for o in range(2):
                for r in range(3):
                    s,h=[z[f,o,r,g]["strict"] for g in OVERLAPS]
                    discord["both" if s and h else "shared_only" if s else "disjoint_only" if h else "neither"]+=1
        delta={f:(conditions["shared"]["family"][f]-conditions["disjoint"]["family"][f])/6
               for f in families}
        results[arm]=dict(**conditions,discordant=dict(discord),by_family=delta,mean_difference=mean(delta.values()))
    failures=[c for c in checks if not c["passed"]]
    p=results["early"]
    decision=("inconclusive" if failures else "advance" if p["mean_difference"]>0 and
              sum(v>0 for v in p["by_family"].values())>=3 else "stop")
    return dict(decision=decision,failures=failures,results=results,checks=checks),pairs

def main(path):
    rows=[json.loads(l) for l in path.read_text().splitlines()]
    require(rows[-1]["event"]=="complete","Incomplete")
    for f,h in rows[0]["hashes"].items():
        require(story.digest(ROOT/f)==h,f)
    grouped={e:[l for l in rows if l["event"]==e] for e in {l["event"] for l in rows}}
    answers=grouped["answer"]
    plan=json.loads((HERE/"manifest.json").read_text())
    summary,pairs=score(plan,answers)
    summary["counts"]={k:len(v) for k,v in grouped.items()}
    seq=answers+grouped["check"]+grouped["negative"]
    summary["cost"]=dict(wall_ms=rows[-1]["wall_ms"],io_ms=rows[-1]["io_ms"],peak=rows[-1]["peak"],
        calls=len(grouped["prefill"])+sum(x["calls"] for x in seq),
        output_ids=sum(len(x["output"]) for x in seq),
        fresh_input=sum(len(x["ids"]) for x in grouped["prefill"])+sum(x["input_count"] for x in seq),
        medians={arm:{f:median(z[f] for z in answers if z["arm"]==arm)
                    for f in ("first_total_ms","end_total_ms","calls","input_count")} for arm in ARMS},
        totals_ms={e:sum(z["ms"] for z in grouped[e]) for e in
                   ("prefill","copy","provenance","mask","isolation","load","backend","verified")},
        scoring_ms=sum(z["score_ms"] for z in answers),select_ms=sum(z["select_ms"] for z in answers))
    summary["clean_exact"]=sum(x["ids_identical"] for x in answers if "ids_identical" in x)
    with path.with_suffix(".pairs.csv").open("x") as fp:
        w=csv.DictWriter(fp,fieldnames=pairs[0])
        w.writeheader()
        w.writerows(pairs)
    with path.with_suffix(".summary.json").open("x") as fp:
        json.dump(summary,fp,indent=2)
    print(summary["decision"],"gates failed",summary["failures"])
    for k,v in summary["results"].items():
        print(k,v["shared"]["strict"],v["disjoint"]["strict"],v["by_family"])
    print(summary["cost"])

if __name__=="__main__":
    main(HERE/sys.argv[1])
