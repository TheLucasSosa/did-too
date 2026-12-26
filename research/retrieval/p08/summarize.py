import sys,json
from collections import Counter
from materials import HERE,BASE,tokenizer,story
sys.path.insert(0,str(HERE.parent))
from auditlib import read_events,word,save

def score(p):
    tok,g,s=read_events(p,BASE,story,tokenizer,dict(read=348,check=12,replayed=60,history=60,block=20))
    docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
    data={(r["key"],r["letter"],r["target"]):r for r in g["read"]}
    assert len(data)==348 and all(e["exact"] for e in g["replayed"])
    rows=[]
    for e in g["history"]:
        k,a=e["key"],e["letter"]
        d=docs[k]
        m=d["mapping"]
        q=d["queries"][a]
        def get(t):return data[k,a,t]
        assert e["ids"]==(get("first")["output"][:-1] if get("first")["stopped"] else get("first")["output"])
        assert get("identity")["ids_identical"]
        assert tok.decode(d["prefix"]+q["ids"])==q["prompt"]
        row=dict(key=k,family=d["family"],form=d["form"],arm=d["arm"],actor_letter=d["actor"],
                 requested=a,requested_color=m[a],actor_color=m.get(d["actor"]),different=int(a!=d["actor"]))
        for t in ["first",*q["tails"]]:
            v=word(get(t))
            row[t]=get(t)["text"]
            row[t+"_ok"]=int(v==(a.lower() if t=="first" else q["tails"][t]["gold"].lower()))
            assert row[t+"_ok"]==get(t)["correct"]
            row[t+"_invalid"]=int(v not in ([x.lower() for x in m] if t in ("first","repeat") else m.values()))
        row["joint"]=row["first_ok"]*row["previous_ok"]
        row["intrusion"]=int(bool(d["actor"]) and a!=d["actor"] and word(get("previous"))==m[d["actor"]])
        row["foil"]=int(bool(d["actor"]) and a!=d["actor"] and not any(row[t] for t in ("intrusion","previous_ok","previous_invalid")))
        rows.append(row)
    def stats(batch):
        n=Counter(r['key'] for r in batch)
        return dict(n=len(batch),complete=sum(all(x["joint"] for x in batch if x["key"]==k) for k in n if n[k]==3),
                    **{k:sum(r[k] for r in batch) for k in batch[0] if k.endswith(("_invalid","_ok")) or k in ("joint","intrusion","foil")})
    for arm in ("story_first","key_first","bare"):
        batch=[r for r in rows if r["arm"]==arm]
        conflict=[r for r in batch if r["different"]]
        s[arm]=dict(all=stats(batch),different=stats(conflict),
            families={f:stats([r for r in conflict if r["family"]==f]) for f in sorted({r["family"] for r in batch})})
    return rows,s
if __name__=="__main__":
    p=HERE/sys.argv[1]
    rows,s=score(p)
    save(p,rows,s)
    for a in ("story_first","key_first","bare"):print(a,s[a]["all"],s[a]["different"])
