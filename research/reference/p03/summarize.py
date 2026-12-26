"""Count phase-specific contradictions and the paired reversal across the same two questions."""
import csv, json, sys
from collections import Counter,defaultdict
from statistics import median
from materials import ATTR, BASE, CONDITIONS, FORMS, HERE, require, story, tokenizer

def score(path):
    events=list(map(json.loads,path.read_text().splitlines()))
    require(events[-1]["event"]=="complete","Incomplete")
    for name,h in events[0]["hashes"].items():
        require(story.digest(BASE/name)==h,"Changed file "+name)
    g=defaultdict(list)
    for r in events:
        g[r["event"]].append(r)
    for k,n in dict(check=12,read=1728,prefill=216,restore=96,attempt=1956,immutable=432).items():
        require(len(g[k])==n,k)
    require(all(r["exact"] for r in g["restore"]),"Restores")
    tok=tokenizer()
    docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
    data={}
    quality=Counter()
    for r in g["check"]+g["read"]:
        out=r["output"]
        require(len(out)==r["calls"]==len(r["token_ms"])<=story.CAP and story.STOP not in out[:-1]
                and (out[-1]==story.STOP)==r["stopped"] and (r["stopped"] or len(out)==story.CAP),"IDs")
        require(tok.decode(out[:-1] if r["stopped"] else out)==r["text"],"Decode")
        if r["event"]=="check" or r["condition"] in ("identity","reset"):
            require(r["ids_identical"] and r["max_logit_error"]==0,"Control drift")
        if r["event"]=="check":
            continue
        key,c,d,i,a=(r[k] for k in ("key","condition","donor","person","attr"))
        doc=docs[key]
        q=doc["queries"][2*i+ATTR.index(a)]
        require(len(q["ids"])==r["input_count"] and
                tok.encode(q["prompt"],add_special_tokens=False)==doc["prefix"]+doc["legend"]+q["ids"],"Prompt")
        word=r["text"].strip().casefold().removesuffix(".")
        require(r["well_formed"]==(word.isalpha() and r["stopped"]),"Format")
        require(r["correct"]==(r["well_formed"] and word==q["gold"].casefold()),"Score")
        answer=word.upper() if a=="letter" else word
        valid=r["well_formed"] and answer in (doc["mapping"] if a=="letter" else doc["mapping"].values())
        if not valid:
            quality[c+"_"+a+"_invalid"]+=1
        else:
            require(any(id==out[0] and r["scores"][w]==r["argmax"] for w,id in doc["answers"].items())
                    or tok.decode(out[:1]).strip()=="","First ID")
        data[key,c,d,i,a]=answer if valid else "!"
    require(len(data)==1728,"Duplicate")
    rows=[]
    for key,doc in docs.items():
        m=doc["mapping"]
        s=doc["label"]
        for alt in doc["donors"]:
            other=f'{doc["family"]}-{doc["form"]}-{alt}-{doc["legend_number"]}'
            require(docs[other]["mapping"]==m and docs[other]["legend"]==doc["legend"],"Donor lookup")
            for i in (0,1):
                def answers(arm,k=key):
                    return tuple(data[k,arm,alt if arm in ("write","read","both") else None,i,a] for a in ATTR)
                current=(s,m[s])
                donor=(alt,m[alt])
                clean,full,write,read,both=answers("clean"),answers("clean",other),answers("write"),answers("read"),answers("both")
                require(clean==answers("identity")==answers("reset"),"Control mismatch")
                w=write==(s,m[alt])
                r=read==(alt,m[s])
                validated=clean==current and full==donor and both==donor
                row=dict(key=key,family=doc["family"],form=doc["form"],legend=doc["legend_number"],person=i,
                         name=doc["names"][i],source=s,source_color=m[s],donor=alt,donor_color=m[alt],
                         write_split=int(w),read_split=int(r),reversal=int(w and r),
                         coherent_controls=int(validated),strict=int(w and r and validated))
                for cond,pair in dict(clean=clean,full=full,write=write,read=read,both=both).items():
                    for a,value in zip(ATTR,pair):
                        row[cond+"_"+a]=value
                    row[cond+"_conflict"]=int("!" not in pair and m[pair[0]]!=pair[1])
                rows.append(row)
    require(len(rows)==192,"Reversal pairs")
    def stats(batch):
        counts={k:sum(p[k] for p in batch) for k in ("write_split","read_split","reversal","coherent_controls",
                "strict","write_conflict","read_conflict","clean_conflict","both_conflict")}
        counts["n"]=len(batch)
        for a,k in (("letter",""),("color","_color")):
            for c in ("clean","write","read","both"):
                col=c+"_"+a
                counts[col]={role:sum(p[col]==p[role+k] for p in batch) for role in ("source","donor")}
                counts[col]["invalid"]=sum(p[col]=="!" for p in batch)
                counts[col]["third"]=len(batch)-sum(counts[col].values())
        return counts
    report=dict(sha256=story.digest(path),all=stats(rows),quality=quality,
                changed=sum(r["changed"] for r in g["restore"]),family={},forms={},roles={},grouped={})
    for family in sorted({p["family"] for p in rows}):
        report["family"][family]=stats([p for p in rows if p["family"]==family])
    for f in FORMS:
        report["forms"][f]=stats([p for p in rows if p["form"]==f])
        for i in (0,1):
            report["roles"][f+str(i)]=stats([p for p in rows if p["form"]==f and p["person"]==i])
    for kind,fields in dict(actors=("key","donor"),legends=("family","form","source","donor","person"),
                            donors=("key","person")).items():
        grouped=defaultdict(list)
        for p in rows:
            grouped[tuple(p[k] for k in fields)].append(p)
        require(len(grouped)==96 and all(len(v)==2 for v in grouped.values()),kind)
        report["grouped"][kind]={k:sum(all(p[k] for p in v) for v in grouped.values()) for k in ("strict","reversal")}
    costs=dict(end=events[-1],counts={k:len(v) for k,v in g.items()},
               ms={k:sum(e["ms"] for e in v) for k,v in g.items() if "ms" in v[0]},
               prefill_ids=sum(r["n"] for r in g["prefill"]),score_ms=sum(r["score_ms"] for r in g["read"]),
               warmup_ms=g["check"][0]["completion_ms"])
    for name,group in [("reads",g["read"]),("checks",g["check"])]:
        costs[name]={k:sum(r[k] for r in group) for k in ("calls","input_count","completion_ms","decode_check_ms")}
        costs[name].update(outputs=sum(len(r["output"]) for r in group),median_first=median(r["first_ms"] for r in group),
                           median_completion=median(r["completion_ms"] for r in group),caps=sum(not r["stopped"] for r in group),
                           malformed=sum(not r.get("well_formed",True) for r in group))
    report["costs"]=costs
    return rows,report

if __name__=="__main__":
    path=HERE/sys.argv[1]
    rows,r=score(path)
    with path.with_suffix(".pairs.csv").open("x",newline="") as out:
        w=csv.DictWriter(out,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with path.with_suffix(".summary.json").open("x") as out:
        json.dump(r,out,indent=2)
    print(r["all"])
