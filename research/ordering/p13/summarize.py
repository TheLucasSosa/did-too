"""P13. Hold the true row fixed for the primary contrasts and the temporary row fixed for mirrors."""
import json,sys
from collections import Counter,defaultdict
from statistics import mean
from materials import HERE,BASE,FIELDS,story,tokenizer
sys.path.insert(0,str(BASE/"morning"))
from auditlib import read_events,word,save
ARMS="clean","table","question","other","other_clean"

def measures(rows):
    return dict(n=len(rows),**{f:sum(r[f] for r in rows) for f in
        ("hit","strict","visible","letter_ok","named_ok","outside","in_set","invalid_letter","invalid_named")})

def pairs(rows,move):
    fixed="current_pos" if move=="temp_pos" else "temp_pos"
    grouped=defaultdict(dict)
    for r in rows:
        if r[fixed]==2:continue
        k=r["key"],r["current"],r[fixed]
        cell=grouped[k].setdefault("middle" if r[move]==2 else "edge",{})
        assert r["arm"] not in cell
        cell[r["arm"]]=r
    result=[]
    for (k,current,f),data in grouped.items():
        a,b=data["middle"],data["edge"]
        assert len(a)==len(b)==len(ARMS)
        x=dict(key=k,family=a["table"]["family"],fixed=f,current=current,middle=a["table"]["order"],edge=b["table"]["order"])
        for t in ("hit","strict"):
            for arm in ARMS:
                x[arm+"_"+t]=a[arm][t]-b[arm][t]
            x[t]=x["table_"+t]-x["question_"+t]
        result.append(x)
    return result

def contrast(p):
    return dict(n=len(p),**{t:dict(net=sum(r[t] for r in p),mean=mean(r[t] for r in p),
                                    gains=sum(r[t]>0 for r in p),losses=sum(r[t]<0 for r in p))
            for t in ("hit","strict","table_hit","question_hit","table_strict","other_hit","clean_hit")})

def aggregate(rows):
    arms={a:[r for r in rows if r["arm"]==a] for a in ARMS}
    result=dict(arms={a:measures(group) for a,group in arms.items()})
    for pos in ("temp_pos","current_pos","list_pos"):
        result[pos]={a:[measures([r for r in group if r[pos]==j]) for j in (1,2,3)] for a,group in arms.items()}
    for pos in ("temp_pos","current_pos"):
        p=pairs(rows,pos)
        result["move_"+pos]={"pooled":contrast(p),**{str(j):contrast([v for v in p if v["fixed"]==j]) for j in (1,3)}}
    return result

def score(path):
    tok,g,s=read_events(path,BASE,story,tokenizer,dict(read=2232,check=12,immutable=744,exposed=48,
                      isolation=288,block=12,prefill=696))
    s["changed_keys"]=sum(r["changed"] for r in g["isolation"])
    docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
    out={}
    for r in g["read"]:
        d=docs[r["key"]]
        k=r["current"]
        t=r["target"]
        assert len(d["queries"][k][t])==r["input_count"]
        sig=r["key"],k,r["order"],r["arm"],t
        assert sig not in out
        out[sig]=word(r)
        assert r["correct"]==(word(r)==(k.lower() if t=="letter" else d["mapping"][k]))
    assert sum("ids_identical" in r for r in g["read"])==72
    rows=[]
    for name,d in docs.items():
        m=d["mapping"]
        a,b=d["pair"]
        for j,table in enumerate(d["keys"]):
            order=table["order"]
            def get(k,arm,t):return out[name,k,order,arm,t]
            def stable(arm):
                return all(get(k,arm,t)==(k.lower() if t=="letter" else m[k]) for k in (a,b) for t in FIELDS)
            for k,i in ((a,b),(b,a)):
                if not j:assert all(get(k,"identity",t)==get(k,"clean",t) for t in FIELDS)
                for arm in ARMS:
                    letter,color,named=[get(k,arm,t) for t in FIELDS]
                    ok=stable("other_clean" if arm.startswith("other") else "clean")
                    r=dict(key=name,family=d["family"],verb=d["verb"],current=k,temp=i,order=order,arm=arm,
                        current_pos=order.index(k)+1,temp_pos=order.index(i)+1,
                        list_pos=(d["letters"].index(i)-d["rotation"])%3+1,
                        expected=m[k],temporary=m[i],letter=letter,color=color,named=named,
                        hit=int(color==m[i]),visible=int(color==m[k]),outside=int(color not in m.values()),
                        letter_ok=int(letter==k.lower()),named_ok=int(named==m[k]),stable=int(ok),
                        invalid_letter=int(letter.upper() not in m),invalid_named=int(named not in m.values()))
                    r["strict"]=int(ok and r["letter_ok"] and r["named_ok"] and r["hit"])
                    r["in_set"]=3-r["outside"]-r["invalid_letter"]-r["invalid_named"]
                    rows.append(r)
    assert len(rows)==720
    s["overall"]=aggregate(rows)
    s["families"]={f:aggregate([r for r in rows if r["family"]==f]) for f in sorted({r["family"] for r in rows})}
    s["contrasts"]=pairs(rows,"temp_pos")
    s["timing"]={t:dict(Counter(str(u[t])+str(v[t]) for u,v in zip(rows[1::5],rows[2::5],strict=True))) for t in ("hit","strict")}
    return rows,s
if __name__=="__main__":
    p=HERE/sys.argv[1]
    rows,s=score(p)
    save(p,rows,s)
    print(s["overall"]["arms"],s["overall"]["move_temp_pos"]["pooled"])
