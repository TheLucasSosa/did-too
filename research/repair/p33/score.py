"""Frozen P33 paired scoring. All 24 pairs stay in each denominator."""
from collections import Counter,defaultdict
import csv,json,sys
from statistics import median
from materials import ROOT,HERE,FIELDS,ARMS,require,story
from parse import parse,software

def classify(d,p,z):
    now,a,b=d["letters"]
    m=p["mapping"]
    q=z["q"]
    k,c=parse(z["text"],z["stopped"],q,m)
    require((k,c)==(z["label"],z["city"]),"Parser mismatch")
    if not (k or c):
        return "malformed" if z["stopped"] else "cap"
    if q=="id":
        return "correct" if k==now else "wrong_id"
    if q in FIELDS[3:]:
        return "correct" if c==m[dict(city=now,current=now,a=a,b=b)[q]] else "wrong_city"
    if k==now:
        return "correct" if c==m[now] else "correct_id_wrong_city"
    return "consistent_wrong" if m[k]==c else "other_mismatch"

def score(docs,answers):
    rows={}
    cells=defaultdict(Counter)
    for z in answers:
        key,r,k,arm,q=(z[f] for f in ("key","r","old","arm","q"))
        d=docs[key]
        p=d["palettes"][r]
        ix=(key,r,k,arm,q)
        require(ix not in rows,"Duplicate")
        cat=classify(d,p,z)
        rows[ix]=z,cat
        cells[arm,q][cat]+=1
        if q=="id":
            require(z["result"]==software(z["label"],p["mapping"]),"Lookup mismatch")
    require(len(rows)==1008,"Answer count")
    checks=[]
    for arm in ARMS:
        for q in FIELDS:
            c=cells[arm,q]
            require(c.total()==48,"Cell size")
            gate=c["cap"]+c["malformed"]<=2 and (c["correct"]>=41 or (arm!="dense" and q in FIELDS[:2]+("city",)))
            checks.append(dict(arm=arm,q=q,passed=gate,counts=dict(c)))
    pairs=[]
    for key,d in docs.items():
        now,a,b=d["letters"]
        for r,p in enumerate(d["palettes"]):
            m=p["mapping"]
            def control(arm,qs):
                return all(rows[key,r,k,arm,q][1]=="correct" for k in (a,b) for q in qs)
            clean=control("dense",FIELDS)
            for arm in ARMS:
                direct=control(arm,("id","current","a","b"))
                for q in ("id_first","city_first","city","lookup"):
                    def reply(k):
                        z,cat=rows[key,r,k,arm,"id" if q=="lookup" else q]
                        if q=="lookup":
                            return z["result"],m.get(z["label"]),cat=="correct",[]
                        city=z["city"] if q=="city" or z["label"]==now else None
                        return z["text"],city,cat=="correct",z["prefix_ids"]
                    x,ca,okx,pa=reply(a)
                    y,cb,oky,pb=reply(b)
                    same_prefix=bool(pa and pa==pb and x.partition("|")[0]==y.partition("|")[0])
                    matched=ca==m[a] and cb==m[b]
                    reverse=ca==m[b] and cb==m[a]
                    strict=clean and direct and matched and (q!="id_first" or same_prefix)
                    pairs.append(dict(key=key,family=d["family"],r=r,arm=arm,q=q,now=now,
                        old_a=a,old_b=b,correct=m[now],prior_a=m[a],prior_b=m[b],reply_a=x,reply_b=y,
                        clean=clean,direct=direct,same_prefix=same_prefix,predicted=matched,reverse=reverse,
                        common_error=bool(ca and ca==cb and ca!=m[now]),strict=strict,
                        right_a=okx,right_b=oky,both_right=okx and oky))
    stats=[]
    fams=sorted({d["family"] for d in docs.values()})
    for arm in ARMS:
        for q in ("id_first","city_first","city","lookup"):
            v=[p for p in pairs if p["arm"]==arm and p["q"]==q]
            require(len(v)==24,"Pairs")
            counts={k:sum(p[k] for p in v) for k in
                    ("clean","direct","same_prefix","predicted","reverse","common_error","strict","both_right")}
            by={f:sum(p["strict"] for p in v if p["family"]==f) for f in fams}
            stats.append(dict(arm=arm,q=q,**counts,by_family=by,
                              right=sum(p["right_a"]+p["right_b"] for p in v)))
    primary=next(z for z in stats if z["arm"]=="stale" and z["q"]=="id_first")
    failures=[z for z in checks if not z["passed"]]
    decision="inconclusive" if failures else "advance" if sum(n>0 for n in primary["by_family"].values())>=3 else "stop"
    return dict(checks=checks,stats=stats,failures=failures,decision=decision),pairs

def main(path):
    trace=[json.loads(l) for l in path.read_text().splitlines()]
    require(trace[-1]["event"]=="complete","Incomplete")
    for f,h in trace[0]["hashes"].items():
        require(story.digest(ROOT/f)==h,f)
    docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
    answers=[z for z in trace if z["event"]=="answer"]
    info,pairs=score(docs,answers)
    info["events"]=dict(Counter(z["event"] for z in trace))
    info["timing"]=[]
    for arm in ARMS:
        for q in FIELDS:
            records=[z for z in answers if z["arm"]==arm and z["q"]==q]
            metrics={f:median(z[f] for z in records) for f in
                     ("fresh","calls","serial","first_total_ms","stop_total_ms","finished_ms","checked_ms","lookup_ms")}
            info["timing"].append(dict(arm=arm,q=q,**metrics))
    with path.with_suffix(".pairs.csv").open("x") as fp:
        writer=csv.DictWriter(fp,fieldnames=pairs[0])
        writer.writeheader()
        writer.writerows(pairs)
    with path.with_suffix(".summary.json").open("x") as fp:
        json.dump(info,fp,indent=2)
    print(info["decision"],info["failures"],info["events"])
    for z in info["stats"]:
        print(z["arm"],z["q"],z["right"],z["predicted"],z["strict"],z["by_family"])
if __name__=="__main__":
    main(HERE/sys.argv[1])
