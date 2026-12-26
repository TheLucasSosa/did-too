"""Screen formats using intact answers only. Select by the rule in EXPERIMENTS.md."""
from materials import HERE,BASE,tokenizer,story
from tags import gold,FIELDS,FORMATS
import sys,json
from collections import defaultdict
sys.path.insert(0,str(BASE/"morning"))
from auditlib import read_events,word,save

def score(path):
    tok,g,s=read_events(path,BASE,story,tokenizer,dict(check=12,read=216,immutable=54,block=24,prefill=192))
    docs=json.loads((HERE/"manifest.json").read_text())["docs"]
    out={(r["key"],r["current"],r["arm"],r["target"]):word(r) for r in g["read"]}
    assert len(out)==216 and sum("ids_identical" in r for r in g["read"])==24
    rows=[]
    for d in docs:
        for k in d["alphabet"][:2]:
            z=dict(key=d["key"],family=d["family"],style=d["style"],layout=d["layout"],version=d["version"],current=k)
            good=gold(d,k)
            for t in FIELDS:
                r=out[d["key"],k,"clean",t]
                z[t]=r
                z[t+"_ok"]=int(r==good[t].lower())
                z[t+"_valid"]=int(r.upper() in d["alphabet"] if t in ("old","new") else r in d["palette"].values())
                z[t+"_expected"]=good[t]
            z["perfect"]=int(all(z[t+"_ok"] for t in FIELDS))
            rows.append(z)
    s["formats"]={}
    for name in FORMATS:
        q=[r for r in rows if r["style"]==name]
        groups=defaultdict(list)
        for r in q:groups[r["family"],r["layout"]].append(r["perfect"])
        assert len(q)==16 and len(groups)==4 and all(len(v)==4 for v in groups.values())
        acc={t:sum(r[t+"_ok"] for r in q) for t in FIELDS}
        valid=sum(r[t+"_valid"] for r in q for t in FIELDS)
        perfect=sum(all(v) for v in groups.values())
        s["formats"][name]=dict(**acc,total=sum(acc.values()),complete=perfect,valid=valid,
                                passes=min(acc.values())>=14 and valid>=61 and perfect>=1)
    best=max(FORMATS,key=lambda name:tuple(s["formats"][name][t] for t in ("complete","color","total")))
    s["selected"]=next((name for name in FORMATS if s["formats"][name]["passes"]),best)
    s["pass"]=s["formats"][s["selected"]]["passes"]
    return rows,s
if __name__=="__main__":
    p=HERE/sys.argv[1]
    rows,s=score(p)
    save(p,rows,s)
    print(s["formats"],s["selected"],s["pass"])
