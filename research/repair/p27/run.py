"""P27. Replay selected availability rows using only the preceding states."""
import sys,json
from materials import HERE, FIELDS, require
sys.path.insert(0,str(HERE.parent))
import runtime as rt
from runtime import prefill,fork,compare,perf_counter,elapsed

def query(d,cache,meta,ref=None):
    immutable=fork(cache)
    k=meta["current"]
    results={}
    for q in FIELDS:
        gold=k if q=="letter" else d["mapping"][meta["temp"] if q=="second" else k]
        results[q]=rt.answer(fork(cache),d["queries"][k][q],dict(**meta,target=q),gold,
                             None if ref is None else ref[q])
    t=perf_counter()
    logits=results["color"][1]
    values=logits[rt.mx.array([v for c in d["mapping"].values() for v in d["variants"][c]])].tolist()
    rt.log("colors",**meta,logits=values,ms=elapsed(t))
    t=perf_counter()
    require(cache[0].offset==immutable[0].offset and compare(cache,immutable,0,cache[0].offset),"Question leak")
    rt.log("immutable",**meta,ms=elapsed(t))
    return results

docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}

from itertools import combinations
from random import Random
ARMS=("none",)+tuple(map("".join,combinations("ABCDE",2)))+("all","whole")
rng=Random(251226)

def append_old(cache,old,lo,hi,meta):
    """Append one old row to private storage at its original absolute position."""
    t=perf_counter()
    mx=rt.mx
    for a,b in zip(cache,old,strict=True):
        require(a.offset==lo and b.offset>=hi,"Row offset")
        a.update_and_fetch(*[part[:,:,lo:hi] for part in b.keys_and_values()])
    require(all(layer.offset==hi for layer in cache) and compare(cache,old,lo,hi),"Reused row")
    mx.synchronize()
    rt.log("reuse",**meta,start=lo,n=hi-lo,ms=elapsed(t))

def run_item(d):
    if d["version"]:return
    mapping=[d,docs[d["key"][:-1]+"1"]]
    a,b=d["pair"]
    ids=d["lists"]["same"]
    prefix={k:prefill(v,dict(key=d["key"],kind="source",current=k)) for k,v in d["prefixes"].items()}
    start=prefix[a][0].offset
    end=start+len(ids)
    require(compare(prefix[a],prefix[b],0,start-2) and not compare(prefix[a],prefix[b],start-2,start-1),"Choice")
    complete={}
    for k in (a,b):
        x=fork(prefix[k])
        for j in range(5):
            x=prefill(ids[5*j:5*j+5],dict(key=d["key"],kind="reference",current=k,j=j),x)
        complete[k]=x
    for k,i in ((a,b),(b,a)):
        for arm in rng.sample(ARMS,len(ARMS)):
            tag=dict(key=d["key"],current=k,temp=i,arm=arm)
            wall=perf_counter()
            t=perf_counter()
            spare=iter("CDE")
            roles="".join("A" if v==k else "B" if v==i else next(spare) for v in d["order"])
            require(set(roles)==set("ABCDE"),"Five roles")
            selected=[j for j,r in enumerate(roles) if arm in ("all","whole") or r in arm]
            rt.log("select",**tag,roles=roles,selected=selected,ms=elapsed(t))
            live=fork(prefix[k])
            if arm=="whole":
                live=prefill(ids,dict(**tag,kind="replay",j=0,role="whole"),live)
            else:
                for j,role in enumerate(roles):
                    meta=dict(**tag,j=j,role=role)
                    lo=start+5*j
                    require(live[0].offset==lo,"Future leakage")
                    if j in selected:
                        live=prefill(ids[5*j:5*j+5],dict(**meta,kind="replay"),live)
                    else:
                        append_old(live,complete[i],lo,lo+5,meta)
            t=perf_counter()
            require(all(l.offset==end for l in live) and compare(live,prefix[k],0,start),"Wrong source")
            if arm=="all":require(compare(live,complete[k],0,end),"Full replay")
            if arm=="none":require(compare(live,complete[i],start,end),"Old list")
            for j,role in enumerate(roles):
                if j not in selected:require(compare(live,complete[i],start+5*j,start+5*j+5),"Corrupted reuse")
            rt.log("policy",**tag,ms=elapsed(t),whole_ms=elapsed(wall))
            for q in mapping:
                for j,table in enumerate(q["keys"]):
                    meta=dict(key=q["key"],order=table["order"],current=k,temp=i,arm=arm)
                    t=perf_counter()
                    full=prefill(table["ids"],dict(**meta,kind="table"),fork(live))
                    ref=query(q,full,meta)
                    rt.log("branch",**meta,whole_ms=elapsed(t))
                    require(compare(full,live,0,end),"Prefix mutation")
                    if arm=="all" and q["version"]==0:
                        ident=dict(meta,arm="identity")
                        clone=prefill(table["ids"],dict(**ident,kind="identity"),fork(complete[k]))
                        require(compare(clone,full,0,end+25),"Independent replay")
                        query(q,clone,ident,ref)
    rt.log("block",key=d["key"],peak=rt.mx.get_peak_memory())
    print(d["key"],round(elapsed(rt.start)/1000,1),flush=True)

if __name__=="__main__":rt.launch(run_item)
