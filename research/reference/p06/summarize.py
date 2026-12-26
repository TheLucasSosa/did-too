"""Validate forced turns and tabulate all-three tracking by question target."""
from collections import Counter,defaultdict
from statistics import median
import csv,json,sys
from materials import HERE,BASE,TARGETS,story,tokenizer,require

def score(p):
    tok=tokenizer()
    raw=list(map(json.loads,p.read_text().splitlines()))
    require(raw[-1]["event"]=="complete","Incomplete")
    for k,h in raw[0]["hashes"].items():
        require(story.digest(BASE/k)==h,"Hash changed")
    g=defaultdict(list)
    for e in raw:
        g[e["event"]].append(e)
    for k,count in dict(read=576,attempt=996,check=12,history=144,immutable=24,identity=24,prefill=408).items():
        require(len(g[k])==count,k)
    require(all(e["exact"] for e in g["identity"]),"Restore")
    docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
    answers={}
    replays=defaultdict(list)
    for e in g["prefill"]:
        if e["kind"]=="replay":
            seq=replays[e["key"],e["condition"],e["person"],e["label"]]
            require(len(seq)==e["index"],"History order")
            seq.append(e["token"])
    require(len(replays)==144,"Replay count")
    for e in g["check"]+g["read"]:
        ids=e["output"]
        require(e["stopped"]==(ids[-1]==story.STOP) and story.STOP not in ids[:-1]
                and len(ids)==e["calls"]==len(e["token_ms"])<=story.CAP,"IDs")
        require(tok.decode(ids[:-1] if e["stopped"] else ids)==e["text"],"Decode")
        if e["event"]=="check":
            require(e["ids_identical"] and e["max_logit_error"]==0,"Sanity")
            continue
        key,arm,who,k,target=(e[x] for x in ("key","condition","person","forced","target"))
        doc=docs[key]
        q=doc["queries"][who*2]
        tail=q["branches"][k][target]
        require(e["input_count"]==len(tail["ids"]) and
                replays[key,arm,who,k]==q["canonical"][k],"Bad prompt")
        opt=doc["mapping"] if target=="repeat" else doc["mapping"].values()
        ans=next((s for s in opt if e["stopped"] and e["text"].strip().lower() in (s.lower(),s.lower()+".")),"!")
        require(e["correct"]==(ans==tail["gold"]),"Accuracy")
        answers[key,arm,who,k,target]=ans
    require(len(answers)==576,"Duplicates")
    cases=[]
    for key,d in docs.items():
        m=d["mapping"]
        src,alt=d["label"],d["alternate"]
        third=next(k for k in m if k not in (src,alt))
        for arm in ("clean",):
            for i in (0,1):
                for target in TARGETS:
                    row=dict(key=key,family=d["family"],form=d["form"],condition=arm,person=i,
                             name=d["names"][i],target=target)
                    for field,k in zip(("source","alternate","third"),(src,alt,third)):
                        row[field]=k
                        row[field+"_color"]=m[k]
                        row[field+"_response"]=answers[key,arm,i,k,target]
                    pred=[answers[key,arm,i,k,target] for k in (src,alt,third)]
                    wanted=[k if target=="repeat" else m[k] for k in (src,alt,third)]
                    row.update(three=int(pred==wanted),tracking=sum(x==y for x,y in zip(pred,wanted)),
                               foil=int(pred[-1]==wanted[-1]),invariant=int(len(set(pred))==1 and "!" not in pred),
                               correct=sum(x==m[src] for x in pred) if target=="actor" else sum(x==y for x,y in zip(pred,wanted)),
                               invalid=pred.count("!"))
                    cases.append(row)
    def stats(group):
        return {t:{k:sum(p[k] for p in group if p["target"]==t) for k in
                    ("three","tracking","foil","invariant","correct","invalid")} for t in TARGETS}
    result=dict(sha256=story.digest(p),all=stats(cases),families={},arms={},forms={},roles={})
    for section,key in (("families","family"),("arms","condition"),("forms","form"),("roles","person")):
        result[section]={k:stats([p for p in cases if p[key]==k]) for k in sorted(set(p[key] for p in cases))}
    old=list(csv.DictReader((HERE.parent/"p05"/"attempt-01.pairs.csv").open()))
    result["paired"]={}
    for arm in ("write","read"):
        ref={(r["key"],int(r["person"]),r["target"]):r for r in old if r["condition"]==arm}
        require(len(ref)==192,"Old coverage")
        result["paired"][arm]={}
        for target in TARGETS:
            outcomes=Counter()
            for row in cases:
                if row["target"]!=target:
                    continue
                other=ref[row["key"],row["person"],target]
                for which in ("source","alternate","third"):
                    expect=row[which] if target=="repeat" else row[which+"_color"]
                    if target=="actor":
                        expect=row["source_color"]
                    require(other[which]==row[which] and other[which+"_color"]==row[which+"_color"],"Map")
                    a,b=(r[which+"_response"] for r in (row,other))
                    outcomes["clean_correct"]+=a==expect
                    outcomes["active_correct"]+=b==expect
                    outcomes["lost"]+=a==expect and b!=expect
                    outcomes["gained"]+=a!=expect and b==expect
                    outcomes["same"]+=a==b
                    outcomes[which+"_clean"]+=a==expect
            result["paired"][arm][target]=dict(outcomes)
    costs=dict(end=raw[-1],counts={k:len(v) for k,v in g.items()},
               ms={k:sum(e["ms"] for e in v) for k,v in g.items() if "ms" in v[0]},
               prefill_ids=sum(r["n"] for r in g["prefill"]),score_ms=sum(r["score_ms"] for r in g["read"]),
               warmup_ms=g["check"][0]["completion_ms"])
    for name,group in [("reads",g["read"]),("checks",g["check"])]:
        costs[name]={k:sum(r[k] for r in group) for k in ("calls","input_count","completion_ms","decode_check_ms")}
        costs[name].update(outputs=sum(len(r["output"]) for r in group),median_first=median(r["first_ms"] for r in group),
                           median_completion=median(r["completion_ms"] for r in group),caps=sum(not r["stopped"] for r in group),
                           malformed=sum(not r.get("well_formed",True) for r in group))
    result["costs"]=costs
    return cases,result

if __name__=="__main__":
    p=HERE/sys.argv[1]
    rows,r=score(p)
    with p.with_suffix(".pairs.csv").open("x",newline="") as out:
        w=csv.DictWriter(out,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with p.with_suffix(".summary.json").open("x") as out:
        json.dump(r,out,indent=2)
    print(r["all"])
