"""P23. Classify the selected label where the two lists put it at different rows."""
from materials import HERE,BASE,story,tokenizer,FIELDS
import json,sys
from collections import Counter,defaultdict
sys.path.insert(0,str(BASE/"morning"))
from auditlib import read_events,word,save
ARMS=("clean","early","late","negative_early","negative_late")

def analyze(rows):
    stats={}
    for arm in ARMS:
        rs=[r for r in rows if r["arm"]==arm]
        stats[arm]={k:sum(r[k] for r in rs) for k in ("letter_ok","named_ok","second_ok","third_ok","valid","controls")}
        stats[arm]["answers"]={code:dict(Counter(r["outcome"] for r in rs if r["layout"]==code)) for code in ("00","10","01","11")}
    return stats

def pairs(cases):
    result={}
    for code in ("00","10","01","11"):
        cs=[c for c in cases if c["layout"]==code]
        result[code]={f:sum(r[f] for r in cs) for f in ("match","strict","opposite","opp_strict","negative","both_B","clean")}
    joint=defaultdict(list)
    for c in cases:joint[c["key"],c["current"],c["order"]].append(c)
    result["both_discordant"]=sum(all(x["strict"] for x in g if x["layout"] in ("01","10")) for g in joint.values())
    result["all_four"]=sum(all(x["strict"] for x in g) for g in joint.values())
    return result

def score(path):
    tok,g,s=read_events(path,BASE,story,tokenizer,dict(read=2480,check=12,immutable=496,exposed=8,colors=496,
                 isolation=400,substitution=400,block=4,prefill=392))
    s["changed"]=sum(e["changed"] for e in g["isolation"])

    docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
    def idof(e):return e["key"],e["current"],e["order"],e["layout"],e["arm"],e["target"]
    raw={idof(e):word(e) for e in g["read"]}
    assert len(raw)==2480 and sum("ids_identical" in e for e in g["read"])==80
    orig=HERE.parent/"p21"/"attempt-01.jsonl"
    old_docs=json.loads((orig.parent/"manifest.json").read_text())["docs"]
    assert all(d==docs[d["key"]] for d in old_docs if d["version"]==0)
    assert story.digest(orig)==json.loads(orig.with_suffix(".summary.json").read_text())["trace_sha256"]
    def clean(events):
        return {idof(e):e["output"] for e in events if e["event"]=="read" and e["arm"]=="clean"}
    old=clean(map(json.loads,orig.open()))
    assert len(old)==480 and old==clean(g["read"])
    s["clean_identical"]=len(old)
    rows=[]
    cases=[]
    for name,d in docs.items():
        if d["version"]:continue
        m=d["mapping"]
        foreign=docs[d["family"]+"-1"]
        donor=dict(zip(d["letters"],foreign["mapping"].values(),strict=True))
        a,b=d["pair"]
        for k,i in ((a,b),(b,a)):
            z=next(u for u in m if u not in (k,i))
            roles={k:"A",i:"B",z:"C"}
            classify={m[l]:v for l,v in roles.items()}|{donor[l]:"foreign"+v for l,v in roles.items()}
            for order,group in d["layout"][k].items():
                for code,q in group.items():
                    info=dict(key=name,family=d["family"],current=k,temp=i,spare=z,order=order,layout=code,
                            early_row=roles[q["li"][d["avail"].index(i)]],late_row=roles[q["ke"][order.index(i)]])
                    h={}
                    for arm in ARMS:
                        letter,color,one,two,three=[raw[name,k,order,code,arm,t] for t in FIELDS]
                        ok=[letter==k.lower(),one==m[k],two==m[i],three==m[z]]
                        r=dict(**info,arm=arm,letter=letter,color=color,named=one,second=two,third=three,
                             outcome=classify.get(color,"invalid"),controls=int(all(ok)),letter_ok=int(ok[0]),
                             named_ok=int(ok[1]),second_ok=int(ok[2]),third_ok=int(ok[3]),
                             valid=int(letter.upper() in m)+sum(c in m.values() for c in (color,one,two,three)))
                        rows.append(r)
                        h[arm]=r
                    early,late=h["early"],h["late"]
                    x,y=info["early_row"],info["late_row"]
                    clean=h["clean"]["controls"] and h["clean"]["outcome"]=="A"
                    valid=clean and early["controls"] and late["controls"]
                    actual=early["outcome"],late["outcome"]
                    match=actual==(x,y)
                    opposite=x!=y and actual==(y,x)
                    negative=(h["negative_early"]["outcome"],h["negative_late"]["outcome"])==(x,y)
                    cases.append(dict(**info,match=int(match),strict=int(match and valid),opposite=int(opposite),
                         opp_strict=int(opposite and valid),clean=int(clean),negative=int(negative),both_B=int(actual==("B","B"))))
    assert len(rows)==480 and len(cases)==96
    s["arms"]=analyze(rows)
    s["cases"]=cases
    s["overall"]=pairs(cases)
    s["families"]={f:pairs([c for c in cases if c["family"]==f]) for f in sorted(set(c["family"] for c in cases))}
    return rows,s

if __name__=="__main__":
    p=HERE/sys.argv[1]
    rows,s=score(p)
    save(p,rows,s)
    print(s["overall"],s["arms"])
