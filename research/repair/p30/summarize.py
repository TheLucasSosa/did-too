"""Same prompt and request. One request per measure. Extra both readout is a repeat control."""
from materials import HERE,BASE,story,tokenizer,FIELDS
from collections import Counter,defaultdict
from statistics import median
import sys,json
sys.path.insert(0,str(BASE/"morning"))
from auditlib import read_events,word,save
from statistics import mean
ARMS=("dense","reuse","both","two","four")
TIMES=("pre_ms","first_ms","end_ms","decoded_ms","checked_ms","calls","fresh","total")

def stats(groups):
    result={}
    for arm in ARMS:
        v=[x[arm] for x in groups]
        sums={f:sum(r[f] for r in v) for f in ("old","real","other","outside","letter_ok","named_ok","second_ok","valid","strict","controls","same_dense")}
        sums.update({f:median(r[f] for r in v) for f in TIMES})
        result[arm]=sums
        sums["fixed"]=sum(x["reuse"]["old"] and x[arm]["real"] for x in groups)
        sums["new_error"]=sum(x["reuse"]["real"] and not x[arm]["real"] for x in groups)
    pairs=Counter(str(x["two"]["real"])+str(x["four"]["real"]) for x in groups)
    return dict(n=len(groups),arms=result,paired=pairs,gap=(pairs["10"]-pairs["01"])/len(groups))

def crossover(groups):
    pairs=defaultdict(dict)
    for x in groups:
        r=x["dense"]
        pairs[r["family"],r["layout"],r["version"],r["current"]][r["style"]]=x
    assert all(set(x)=={2,4} for x in pairs.values())
    data=Counter()
    def direct(x):return all(r["controls"] and r["intact"] for r in x.values())
    for x in pairs.values():
        a,b=[x[j]["two"]["real"]-x[j]["four"]["real"] for j in (2,4)]
        strict=all(direct(z) and z["reuse"]["strict"] for z in x.values())
        data["signed"]+=a-b
        data["positive"]+=int(a>b)
        data["negative"]+=int(b>a)
        data["win"]+=int(a==1 and b==-1)
        data["reverse"]+=int(a==-1 and b==1)
        data["eligible"]+=int(strict)
        data["strict"]+=int(strict and a==1 and b==-1)
        data["strict_reverse"]+=int(strict and a==-1 and b==1)
    return dict(n=len(pairs),effect=data["signed"]/len(pairs),**data)

def score(p):
    tok,g,s=read_events(p,BASE,story,tokenizer,dict(read=2016,check=12,immutable=48,select=2016,
           reuse=3328,request=2016,prefill=3400,fork=2112,block=24))
    docs=json.loads((HERE/"manifest.json").read_text())["docs"]
    out={(e["key"],e["current"],e["arm"],e["target"]):word(e) for e in g["read"] if not e["rep"]}
    assert len(out)==1920 and sum("ids_identical" in e for e in g["read"])==96
    requests=defaultdict(list)
    for e in g["request"]:
        if e["target"]=="color" and not e["rep"]:requests[e["key"],e["current"],e["arm"]].append(e)
    groups=[]
    for d in docs:
        n,m=d["key"],d["mapping"]
        a,b=d["pair"]
        def answers(k,arm):return tuple(out[n,k,arm,f] for f in FIELDS)
        intact=all(answers(k,"dense")== (k.lower(),m[k],m[k],m[i]) for k,i in ((a,b),(b,a)))
        for k,i in ((a,b),(b,a)):
            sample={}
            for arm in ARMS:
                runs=requests[n,k,arm]
                assert [r["rep"] for r in runs]==[0]
                times={f:median(r[f] for r in runs) for f in TIMES}
                letter,color,u,v=answers(k,arm)
                ok=letter==k.lower() and u==m[k] and v==m[i]
                sample[arm]=dict(key=n,family=d["family"],layout=d["rotation"],style=d["style"],version=d["version"],current=k,temp=i,arm=arm,
                        letter=letter,color=color,named=u,second=v,real=int(color==m[k]),old=int(color==m[i]),
                        other=int(color in m.values() and color not in (m[k],m[i])),outside=int(color not in m.values()),
                        letter_ok=int(letter==k.lower()),named_ok=int(u==m[k]),second_ok=int(v==m[i]),controls=int(ok),
                        valid=int(letter.upper() in m)+sum(w in m.values() for w in (color,u,v)),
                        strict=int(intact and ok and color==m[i]),intact=int(intact),
                        same_dense=int(answers(k,arm)==answers(k,"dense")),**times)
            groups.append(sample)
    s["overall"]=stats(groups)
    s["cross"]=crossover(groups)
    s["templates"]={v:stats([x for x in groups if x["dense"]["style"]==v]) for v in (2,4)}
    s["families"]={f:crossover([x for x in groups if x["dense"]["family"]==f]) for f in sorted(set(d["family"] for d in docs))}
    return [r for x in groups for r in x.values()],s
if __name__=="__main__":
    p=HERE/sys.argv[1]
    rows,s=score(p)
    save(p,rows,s)
    print(s["cross"],s["families"])
