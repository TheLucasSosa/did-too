"""Decode actual answers and pair natural vs isolated completions without dropping failures."""
from collections import Counter,defaultdict
import json,csv,sys
from statistics import median
from materials import BASE,HERE,story,require,tokenizer,ARMS,ATTR

def summarize(path):
    events=list(map(json.loads,path.read_text().splitlines()))
    require(events[-1]["event"]=="complete","Incomplete")
    for name,value in events[0]["hashes"].items():
        require(story.digest(BASE/name)==value,"Input changed")
    g=defaultdict(list)
    for r in events:
        g[r["event"]].append(r)
    for name,n in dict(read=1152,check=12,immutable=72,restore=24,replay_check=288).items():
        require(len(g[name])==n,name)
    require(len(g["attempt"])==len(g["prefill"])+1164,"Lost attempts")
    require(all(e["exact"] for e in g["restore"]+g["replay_check"]),"Control")
    docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
    tok=tokenizer()
    reads={}
    invalid=Counter()
    for r in g["read"]+g["check"]:
        out=r["output"]
        require(len(out)==r["calls"]==len(r["token_ms"])<=story.CAP and
                (out[-1]==story.STOP)==r["stopped"] and story.STOP not in out[:-1],"Stop")
        require(tok.decode(out[:-1] if r["stopped"] else out)==r["text"],"Decode")
        if "ids_identical" in r:
            require(r["ids_identical"] and r["max_logit_error"]==0,"No-op")
        if r["event"]=="check":
            continue
        d=docs[r["key"]]
        rowkey=tuple(r[k] for k in ("key","condition","person","first","turn","forced"))
        q=d["queries"][2*r["person"]+ATTR.index(r["first"])]
        if r["turn"]==1:
            require(all(r[k]==v for k,v in q["expected"][r["condition"]].items()),"P03 mismatch")
        require(r["input_count"]==len(q["ids" if r["turn"]==1 else "follow"]),"Length")
        word=r["text"].strip().removesuffix(".").casefold()
        values=d["mapping"] if r["attr"]=="letter" else d["mapping"].values()
        answer=next((v for v in values if word==v.lower() and r["stopped"]),"!")
        if answer=="!":
            invalid["forced" if r["forced"] else "turn"+str(r["turn"])]+=1
        reads[rowkey]=answer
    require(len(reads)==1152,"Duplicate")
    pairs=[]
    for key,d in docs.items():
        mapping=d["mapping"]
        orig,alt=d["label"],d["alternate"]
        third=next(k for k in mapping if k not in (orig,alt))
        for arm in ARMS:
            for person in (0,1):
                for first,other in (ATTR,ATTR[::-1]):
                    def get(a,turn,forced=None):
                        return reads[key,arm,person,a,turn,forced]
                    def expected(k,a):
                        return k if a=="letter" else mapping[k]
                    a=get(first,1)
                    isolated=get(other,1)
                    natural=get(first,2)
                    def agree(b):
                        return any(a==expected(k,first) and b==expected(k,other) for k in mapping)
                    def match(k,b):
                        return a==expected(k,first) and b==expected(k,other)
                    valid=a!="!" and isolated!="!"
                    conflict=valid and not agree(isolated)
                    row=dict(key=key,family=d["family"],form=d["form"],person=person,name=d["names"][person],
                             source=orig,alternate=alt,third=third,condition=arm,first=first,
                             answer=a,isolated=isolated,natural=natural,
                             initially_conflicting=int(conflict),isolated_agree=int(agree(isolated)),
                             natural_agree=int(agree(natural)),both_correct=int(match(orig,natural)),
                             both_alternate=int(match(alt,natural)),isolated_correct=int(match(orig,isolated)),
                             second_changed=int(natural!=isolated),resolved=int(conflict and agree(natural)),
                             resolved_correct=int(conflict and match(orig,natural)),
                             resolved_alternate=int(conflict and match(alt,natural)),
                             lost_agreement=int(agree(isolated) and not agree(natural)),
                             first_invalid=int(a=="!"),second_invalid=int(natural=="!"))
                    if arm!="clean":
                        ok=[]
                        for label,k in [("source",orig),("alternate",alt),("third",third)]:
                            result=get(first,2,k)
                            row[label+"_forced_first"]=expected(k,first)
                            row[label+"_forced_second"]=result
                            row[label+"_follow"]=int(result==expected(k,other))
                            ok.append(row[label+"_follow"])
                        row["follow_all"]=int(all(ok))
                    pairs.append(row)
    def stats(group):
        keys=["initially_conflicting","isolated_agree","natural_agree","both_correct","both_alternate",
              "isolated_correct","second_changed","resolved","resolved_correct","resolved_alternate",
              "lost_agreement","first_invalid","second_invalid","source_follow","alternate_follow",
              "third_follow","follow_all"]
        return dict(n=len(group),**{k:sum(p[k] for p in group) for k in keys if k in group[0]})
    report=dict(sha256=story.digest(path),by_arm={},families={},forms={},invalid=invalid,
                forced_noops=sum("ids_identical" in r for r in g["read"]))
    for a in ATTR:
        for arm in ARMS:
            report["by_arm"][arm+"_"+a]=stats([p for p in pairs if p["condition"]==arm and p["first"]==a])
        active=[p for p in pairs if p["condition"]!="clean" and p["first"]==a]
        report["by_arm"]["active_"+a]=stats(active)
        for field,section in (("family","families"),("form","forms")):
            for name in sorted(set(p[field] for p in active)):
                report[section][name+"_"+a]=stats([p for p in active if p[field]==name])
    costs=dict(end=events[-1],counts={k:len(v) for k,v in g.items()},
               ms={k:sum(e["ms"] for e in v) for k,v in g.items() if "ms" in v[0]},
               prefill_ids=sum(r["n"] for r in g["prefill"]),prefill_types=Counter(e["kind"] for e in g["prefill"]),
               score_ms=sum(r["score_ms"] for r in g["read"]),warmup_ms=g["check"][0]["completion_ms"])
    for name,group in [("first",[e for e in g["read"] if e["turn"]==1]),
                       ("natural",[e for e in g["read"] if e["turn"]==2 and e["forced"] is None]),
                       ("forced",[e for e in g["read"] if e["forced"]]),("checks",g["check"])]:
        costs[name]={k:sum(r[k] for r in group) for k in ("calls","input_count","completion_ms","decode_check_ms")}
        costs[name].update(n=len(group),outputs=sum(len(r["output"]) for r in group),
                           median_first=median(r["first_ms"] for r in group),
                           median_completion=median(r["completion_ms"] for r in group),
                           caps=sum(not r["stopped"] for r in group),
                           malformed=sum(not r.get("well_formed",True) for r in group))
    report["costs"]=costs
    return pairs,report

if __name__=="__main__":
    path=HERE/sys.argv[1]
    rows,s=summarize(path)
    with path.with_suffix(".pairs.csv").open("x",newline="") as out:
        w=csv.DictWriter(out,fieldnames=list(max(rows,key=len)))
        w.writeheader()
        w.writerows(rows)
    with path.with_suffix(".summary.json").open("x") as out:
        json.dump(s,out,indent=2)
    for name,v in s["by_arm"].items():
        print(name,v["natural_agree"],v["both_correct"],v.get("follow_all"))
