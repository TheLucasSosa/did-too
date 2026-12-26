"""Score equal-budget alternatives within each individual prompt."""
from materials import HERE,BASE,story,tokenizer,FIELDS
from collections import Counter,defaultdict
from statistics import median
import sys,json
sys.path.insert(0,str(BASE/"morning"))
from auditlib import read_events,word,save
from itertools import combinations
from statistics import mean
PAIRS=tuple(map("".join,combinations("ABCDE",2)))
ARMS=("none",)+PAIRS+("all","whole")

def stats(rows):
    byarm={}
    groups=defaultdict(dict)
    for r in rows:groups[r["key"],r["current"],r["order"]][r["arm"]]=r
    for arm in ARMS:
        v=[x[arm] for x in groups.values()]
        byarm[arm]={f:sum(r[f] for r in v) for f in ("old","real","other","outside","letter_ok","named_ok","second_ok","valid","strict","controls")}
        byarm[arm]["fixed"]=sum(x["none"]["old"] and x[arm]["real"] for x in groups.values())
        byarm[arm]["new_error"]=sum(x["none"]["real"] and not x[arm]["real"] for x in groups.values())
        for ref in ("all","whole"):
            byarm[arm]["same_"+ref]=sum(all(x[arm][f]==x[ref][f] for f in FIELDS) for x in groups.values())
    contrasts={}
    for u,v in [("AB",a) for a in ARMS if a!="AB"]+[("all","whole")]:
        contrasts[u+"-"+v]={f:dict(Counter(str(x[u][f])+str(x[v][f]) for x in groups.values())) for f in ("old","strict","real")}
    fixed=Counter()
    for x in groups.values():
        assert {x[a]["pos"] for a in PAIRS}==set("".join(a) for a in combinations("12345",2))
        for a in PAIRS:
            fixed[x[a]["pos"]]+=x[a]["real"]
    effects=[x["AB"]["real"]-mean(x[a]["real"] for a in ("CD","CE","DE")) for x in groups.values()]
    return dict(n=len(effects),avg_gap=mean(effects),wins=sum(x>0 for x in effects),losses=sum(x<0 for x in effects),
                fixed_position=fixed,arms=byarm,paired=contrasts)

def score(p):
    tok,g,s=read_events(p,BASE,story,tokenizer,dict(read=2592,check=12,immutable=648,colors=648,
           select=312,reuse=840,policy=312,branch=624,prefill=1416,block=12))
    docs=json.loads((HERE/"manifest.json").read_text())["docs"]
    out={(e["key"],e["current"],e["order"],e["arm"],e["target"]):word(e) for e in g["read"]}
    assert len(out)==2592 and sum("ids_identical" in e for e in g["read"])==96
    rows=[]
    for d in docs:
        m=d["mapping"]
        a,b=d["pair"]
        for tab in d["keys"]:
            o=tab["order"]
            def answers(k,arm):return tuple(out[d["key"],k,o,arm,f] for f in FIELDS)
            intact=all(answers(k,"all")== (k.lower(),m[k],m[k],m[i]) for k,i in ((a,b),(b,a)))
            for k,i in ((a,b),(b,a)):
                for arm in ARMS:
                    letter,color,u,v=answers(k,arm)
                    spare=iter("CDE")
                    roles="".join("A" if v==k else "B" if v==i else next(spare) for v in d["order"])
                    pos="".join(str(j+1) for j,r in enumerate(roles) if arm in ("all","whole") or r in arm)
                    ok=letter==k.lower() and u==m[k] and v==m[i]
                    rows.append(dict(key=d["key"],family=d["family"],order=o,current=k,temp=i,arm=arm,pos=pos,layout=d["rotation"],listing=d["order"],
                        letter=letter,color=color,named=u,second=v,real=int(color==m[k]),old=int(color==m[i]),
                        other=int(color in m.values() and color not in (m[k],m[i])),outside=int(color not in m.values()),
                        letter_ok=int(letter==k.lower()),named_ok=int(u==m[k]),second_ok=int(v==m[i]),controls=int(ok),
                        valid=int(letter.upper() in m)+sum(w in m.values() for w in (color,u,v)),
                        strict=int(intact and ok and color==m[i]),intact=int(intact)))
    assert len(rows)==624
    s["overall"]=stats(rows)
    s["families"]={f:stats([r for r in rows if r["family"]==f]) for f in sorted(set(d["family"] for d in docs))}
    s["layouts"]={j:stats([r for r in rows if r["layout"]==j]) for j in range(3)}
    s["timing"]={}
    cost={(e["key"],e["current"],e["arm"]):e["whole_ms"] for e in g["policy"]}
    for ref in ("all","whole"):
        gap=[v-cost[n,k,ref] for (n,k,a),v in cost.items() if a=="AB"]
        s["AB_minus_"+ref]=dict(median_ms=median(gap),slower=sum(z>0 for z in gap),n=len(gap))
    for arm in ARMS:
        def times(kind):return [r["whole_ms"] for r in g[kind] if r["arm"]==arm]
        s["timing"][arm]=dict(median_policy_ms=median(times("policy")),median_table_and_four_questions_ms=median(times("branch")),
           selection_ms=sum(r["ms"] for r in g["select"] if r["arm"]==arm),
           reused_ms=sum(r["ms"] for r in g["reuse"] if r["arm"]==arm),
           replay_ms=sum(r["ms"] for r in g["prefill"] if r["kind"]=="replay" and r["arm"]==arm))
    return rows,s
if __name__=="__main__":
    p=HERE/sys.argv[1]
    rows,s=score(p)
    save(p,rows,s)
    print(s["overall"]["avg_gap"],s["overall"]["fixed_position"],s["AB_minus_whole"])
