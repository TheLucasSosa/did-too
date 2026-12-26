"""All initial vs final comparisons at matched absolute positions."""
from materials import HERE,BASE,story,tokenizer,FIELDS,PHASES
from collections import Counter
import sys,json
sys.path.insert(0,str(BASE/"morning"))
from auditlib import read_events,word,save

def score(p):
    tok,g,s=read_events(p,BASE,story,tokenizer,dict(read=1480,check=12,immutable=296,prefill=288,block=4))
    docs=json.loads((HERE/"manifest.json").read_text())["docs"]
    out={(e["key"],e["current"],e["order"],e["phase"],e["mode"],e["target"]):word(e) for e in g["read"]}
    assert len(out)==1480 and sum("ids_identical" in e for e in g["read"])==40
    rows=[];pairs=[]
    for d in docs:
        m=d["mapping"]
        for item in d["items"]:
            k,i,o=item["final"],item["alt"],item["order"]
            base=dict(key=d["key"],current=k,alt=i,order=o)
            hist={}
            for x in item["data"]:
                ph=x["phase"]
                mode=x["mode"]
                a,b,c,u,v=[out[d["key"],k,o,ph,mode,f] for f in FIELDS]
                controls=a==x["initial"].lower() and b==k.lower() and u==m[k] and v==m[i]
                r=dict(**base,mode=mode,phase=ph,initial=a,final=b,color=c,named=u,second=v,
                    first_ok=int(a==x["initial"].lower()),final_ok=int(b==k.lower()),named_ok=int(u==m[k]),
                    second_ok=int(v==m[i]),controls=int(controls),real=int(c==m[k]),alt_color=int(c==m[i]),
                    spare=int(c in m.values() and c not in (m[k],m[i])),outside=int(c not in m.values()),
                    valid=int(a.upper() in m)+int(b.upper() in m)+sum(w in m.values() for w in (c,u,v)))
                hist[mode,ph]=r
                rows.append(r)
            def clean(phase):
                u=hist["repeat",phase]
                return u["controls"] and u["real"]
            for (mode,ph),r in hist.items():
                r["strict"]=int(mode=="update" and r["alt_color"] and r["controls"] and clean(ph))
            value=dict(**base)
            for f in ("strict","alt_color","real","controls"):
                value[f]=[hist["update",ph][f] for ph in PHASES]
            pairs.append(value)
    def by_arm(group):
        return {m+"_"+ph:dict(Counter({q:sum(r[q] for r in group if r["mode"]==m and r["phase"]==ph)
                 for q in ("strict","real","alt_color","spare","outside","first_ok","final_ok","named_ok","second_ok","controls","valid")}))
            for m in ("repeat","update") for ph in PHASES}
    s["arms"]=by_arm(rows)
    s["cases"]=pairs
    s["patterns"]={q:dict(Counter("".join(map(str,v[q])) for v in pairs)) for q in ("strict","alt_color","real","controls")}
    s["families"]={d["key"]:by_arm([r for r in rows if r["key"]==d["key"]]) for d in docs}
    s["delta"]={f:dict(gains=sum(v[f][2]>v[f][0] for v in pairs),losses=sum(v[f][2]<v[f][0] for v in pairs))
                 for f in ("strict","alt_color")}
    assert len(rows)==288 and len(pairs)==48
    return rows,s
if __name__=="__main__":
    p=HERE/sys.argv[1]
    rows,s=score(p)
    save(p,rows,s)
    print(s["arms"],s["delta"])
