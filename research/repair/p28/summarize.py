"""Same prompt and request. Compare per-case repeat medians."""
from materials import HERE,BASE,story,tokenizer,FIELDS
from collections import Counter,defaultdict
from statistics import median
import sys,json
sys.path.insert(0,str(BASE/"morning"))
from auditlib import read_events,word,save
ARMS=("dense","reuse","both")
TIMES=("pre_ms","first_ms","end_ms","decoded_ms","checked_ms","calls","fresh","total")

def stats(groups):
    result={}
    for arm in ARMS:
        v=[x[arm] for x in groups]
        sums={f:sum(r[f] for r in v) for f in ("old","real","other","outside","letter_ok","named_ok","second_ok","valid","strict","controls","same_dense")}
        sums.update({f:median(r[f] for r in v) for f in TIMES})
        result[arm]=sums
    pairs={}
    for f in TIMES:
        v=[x["both"][f]-x["dense"][f] for x in groups]
        pairs[f]=dict(median=median(v),min=min(v),max=max(v),below=sum(y<0 for y in v),above=sum(y>0 for y in v))
    for f in ("real","old","strict"):
        pairs[f]=dict(Counter(str(x["reuse"][f])+str(x["both"][f]) for x in groups))
    return dict(n=len(groups),arms=result,both_minus_dense=pairs)

def score(p):
    tok,g,s=read_events(p,BASE,story,tokenizer,dict(read=864,check=12,immutable=24,select=864,
           reuse=672,request=864,prefill=708,fork=912,block=12))
    docs=json.loads((HERE/"manifest.json").read_text())["docs"]
    out={(e["key"],e["current"],e["arm"],e["target"]):word(e) for e in g["read"] if not e["rep"]}
    assert len(out)==576 and sum("ids_identical" in e for e in g["read"])==288
    requests=defaultdict(list)
    for e in g["request"]:
        if e["target"]=="color":requests[e["key"],e["current"],e["arm"]].append(e)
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
                assert [r["rep"] for r in runs]==[0,1,2]
                times={f:median(r[f] for r in runs) for f in TIMES}
                letter,color,u,v=answers(k,arm)
                ok=letter==k.lower() and u==m[k] and v==m[i]
                sample[arm]=dict(key=n,family=d["family"],layout=d["rotation"],current=k,temp=i,arm=arm,
                        letter=letter,color=color,named=u,second=v,real=int(color==m[k]),old=int(color==m[i]),
                        other=int(color in m.values() and color not in (m[k],m[i])),outside=int(color not in m.values()),
                        letter_ok=int(letter==k.lower()),named_ok=int(u==m[k]),second_ok=int(v==m[i]),controls=int(ok),
                        valid=int(letter.upper() in m)+sum(w in m.values() for w in (color,u,v)),
                        strict=int(intact and ok and color==m[i]),intact=int(intact),
                        same_dense=int(answers(k,arm)==answers(k,"dense")),**times)
            groups.append(sample)
    s["overall"]=stats(groups)
    s["families"]={f:stats([x for x in groups if x["dense"]["family"]==f]) for f in sorted(set(d["family"] for d in docs))}
    s["layouts"]={j:stats([x for x in groups if x["dense"]["layout"]==j]) for j in range(3)}
    return [r for x in groups for r in x.values()],s
if __name__=="__main__":
    p=HERE/sys.argv[1]
    rows,s=score(p)
    save(p,rows,s)
    print(s["overall"]["both_minus_dense"])
