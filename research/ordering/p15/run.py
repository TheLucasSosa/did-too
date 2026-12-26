"""P15. All key orders share the same unmodified history for a given list."""
import sys
from materials import HERE, FIELDS, require
sys.path.insert(0,str(HERE.parent))
import runtime as rt
from runtime import prefill,fork,compare,perf_counter,elapsed

def query(d,cache,meta,ref=None):
    immutable=fork(cache)
    k=meta["current"]
    results={}
    for q in FIELDS:
        gold=k if q=="letter" else d["mapping"][k]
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

def run_item(d):
    name=d["key"]
    src={k:prefill(ids,dict(kind="prefix",key=name,current=k)) for k,ids in d["prefixes"].items()}
    a,b=d["pair"]
    end=src[a][0].offset
    span=[end-2,end-1]
    mid=end+25
    size=mid+25
    require(compare(src[a],src[b],0,end-2) and not compare(src[a],src[b],*span),"Selector")
    for k,i in ((a,b),(b,a)):
        for kind,listing in d["lists"].items():
            tag=dict(key=name,current=k,temp=i,listing=kind)
            clean=prefill(listing,dict(**tag,kind="list"),fork(src[k]))
            touched=prefill(listing,dict(**tag,kind="exposure"),fork(src[k],src[i],span))
            restored=fork(touched,clean,span)
            t=perf_counter()
            require(compare(touched,src[i],0,end-1) and compare(touched,src[k],end-1,end),"Exposure")
            require(compare(restored,src[k],0,end) and compare(restored,touched,end,mid),"Restoration")
            require(compare(clean,src[k],0,end) and not compare(clean,restored,end,mid),"List")
            rt.log("exposed",**tag,ms=elapsed(t))
            for j,table in enumerate(d["keys"]):
                meta=dict(**tag,order=table["order"])
                good=prefill(table["ids"],dict(**meta,kind="clean_key"),fork(clean))
                mixed=prefill(table["ids"],dict(**meta,kind="mixed_key"),fork(restored))
                changed=fork(mixed,good,[end,mid])
                late=fork(good,mixed,[end,mid])
                recovery=fork(changed,good,[mid,size])
                t=perf_counter()
                require(compare(good,clean,0,mid) and compare(mixed,restored,0,mid),"Mutation")
                require(compare(changed,good,0,mid) and compare(changed,mixed,mid,size),"Color isolation")
                require(compare(late,good,0,end) and compare(late,restored,end,mid) and compare(late,good,mid,size),"List isolation")
                require(compare(recovery,good,0,size),"Reset")
                rt.log("isolation",**meta,offsets=[end,mid,size],changed=not compare(mixed,good,mid,size),ms=elapsed(t))
                ref=query(d,good,dict(**meta,arm="clean" if kind=="same" else "other_clean"))
                if kind=="same":
                    if j==0:
                        query(d,fork(good,good,[end,mid]),dict(**meta,arm="identity"),ref)
                    query(d,changed,dict(**meta,arm="table"))
                    query(d,late,dict(**meta,arm="question"))
                else:
                    query(d,changed,dict(**meta,arm="other"))
    rt.log("block",key=name,peak=rt.mx.get_peak_memory())
    print(name,round(elapsed(rt.start)/1000,1),flush=True)

if __name__=="__main__":rt.launch(run_item)
