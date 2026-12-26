"""P16. Score all subsets in each matched history, including failed controls."""
import json,sys
from collections import Counter
from statistics import mean
from math import exp,log
from materials import HERE,BASE,FIELDS,story,tokenizer
sys.path.insert(0,str(BASE/"morning"))
from auditlib import read_events,word,save
ARMS=("clean","A","B","C","AB","AC","BC","ABC","question")
MEASURES=("old","real","spare_ok","other","letter_ok","named_ok","second_ok","valid","strict")

def tally(cases):
    return dict(n=len(cases),**{f:sum(c[f] for c in cases) for f in ("clean_ok","full_flip","joint","exclusive","all_controls")},
                singles=dict(Counter(c["singles"] for c in cases if c["full_flip"])),
                interaction=mean(c["interaction"] for c in cases),positive=sum(c["interaction"]>0 for c in cases))

def score(p):
    tok,g,s=read_events(p,BASE,story,tokenizer,dict(read=1760,check=12,immutable=440,exposed=8,colors=440,
                      isolation=48,subset=336,block=4,prefill=120))
    docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
    s["changed"]={k:sum(e["changes"][k] for e in g["isolation"]) for k in "ABC"}
    def key(e):return (e["key"],e["current"],e["order"],e["arm"])
    out={(*key(e),e["target"]):word(e) for e in g["read"]}
    scores={key(e):e["logits"] for e in g["colors"]}
    assert len(out)==1760 and len(scores)==440 and sum("ids_identical" in e for e in g["read"])==32
    rows=[]
    cases=[]
    for name,d in docs.items():
        m=d["mapping"]
        a,b=d["pair"]
        spare=next(v for v in m if v not in (a,b))
        for table in d["keys"]:
            order=table["order"]
            def read(k,arm):return tuple(out[name,k,order,arm,f] for f in FIELDS)
            intact=all(read(k,"clean")== (k.lower(),m[k],m[k],m[i]) for k,i in ((a,b),(b,a)))
            for k,i in ((a,b),(b,a)):
                batch={}
                for arm in ARMS:
                    letter,color,named,second=read(k,arm)
                    sc=scores[name,k,order,arm]
                    def mass(label):
                        start=list(m).index(label)*4
                        return sum(exp(x) for x in sc[start:start+4])
                    r=dict(key=name,family=d["family"],order=order,current=k,temp=i,spare=spare,arm=arm,
                        letter=letter,color=color,named=named,second=second,clean_ok=int(intact),old=int(color==m[i]),
                        real=int(color==m[k]),spare_ok=int(color==m[spare]),other=int(color not in m.values()),
                        letter_ok=int(letter==k.lower()),named_ok=int(named==m[k]),second_ok=int(second==m[i]),
                        valid=sum([letter.upper() in m,color in m.values(),named in m.values(),second in m.values()]),
                        margin=log(mass(i)/mass(k)))
                    r["controls"]=r["letter_ok"]*r["named_ok"]*r["second_ok"]
                    r["strict"]=r["controls"]*r["old"]*r["clean_ok"]
                    batch[arm]=r
                    rows.append(r)
                full=batch["ABC"]["strict"]
                joint=int(full and batch["AB"]["strict"] and all(batch[z]["real"] and batch[z]["controls"] for z in "ABC"))
                exclusive=int(joint and all(batch[z]["real"] and batch[z]["controls"] for z in ("AC","BC")))
                cases.append(dict(key=name,family=d["family"],order=order,current=k,temp=i,clean_ok=int(intact),full_flip=full,
                    joint=joint,exclusive=exclusive,all_controls=int(all(r["controls"] for r in batch.values())),
                    singles="".join(z for z in "ABC" if batch[z]["old"]) or "-",
                    interaction=batch["AB"]["margin"]-batch["A"]["margin"]-batch["B"]["margin"]+batch["clean"]["margin"]))
    assert len(cases)==48 and len(rows)==432
    s["arms"]={}
    for a in ARMS:
        u=[r for r in rows if r["arm"]==a]
        s["arms"][a]=dict(n=len(u),**{k:sum(r[k] for r in u) for k in MEASURES},margin=mean(r["margin"] for r in u))
    s["cases"]=cases
    s["overall"]=tally(cases)
    s["families"]={d["family"]:tally([r for r in cases if r["key"]==name]) for name,d in docs.items()}
    return rows,s

if __name__=="__main__":
    p=HERE/sys.argv[1]
    rows,s=score(p)
    save(p,rows,s)
    print(s["overall"],s["arms"])
