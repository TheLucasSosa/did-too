"""P16. Exhaustive subsets of three table rows."""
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

def run_item(d):
    name=d["key"]
    src={k:prefill(ids,dict(kind="prefix",key=name,current=k)) for k,ids in d["prefixes"].items()}
    a,b=d["pair"]
    end=src[a][0].offset
    span=[end-2,end-1]
    mid=end+15
    size=mid+15
    require(compare(src[a],src[b],0,end-2) and not compare(src[a],src[b],*span),"Selector")
    for k,i in ((a,b),(b,a)):
        spare=next(z for z in d["letters"] if z not in (k,i))
        tag=dict(key=name,current=k,temp=i,spare=spare)
        listing=d["lists"]["same"]
        clean=prefill(listing,dict(**tag,kind="list"),fork(src[k]))
        touched=prefill(listing,dict(**tag,kind="exposure"),fork(src[k],src[i],span))
        restored=fork(touched,clean,span)
        t=perf_counter()
        require(compare(touched,src[i],0,end-1) and compare(touched,src[k],end-1,end),"Exposure")
        require(compare(restored,src[k],0,end) and compare(restored,touched,end,mid),"Restoration")
        require(compare(clean,src[k],0,end) and not compare(clean,restored,end,mid),"List")
        rt.log("exposed",**tag,ms=elapsed(t))
        for j,table in enumerate(d["keys"]):
            order=table["order"]
            meta=dict(**tag,order=order)
            good=prefill(table["ids"],dict(**meta,kind="clean_key"),fork(clean))
            mixed=prefill(table["ids"],dict(**meta,kind="mixed_key"),fork(restored))
            late=fork(good,mixed,[end,mid])
            full=fork(mixed,good,[end,mid])
            reset=fork(full,good,[mid,size])
            t=perf_counter()
            require(compare(good,clean,0,mid) and compare(mixed,restored,0,mid),"Mutation")
            require(compare(full,good,0,mid) and compare(full,mixed,mid,size),"Color isolation")
            require(compare(late,good,0,end) and compare(late,restored,end,mid) and compare(late,good,mid,size),"Question isolation")
            require(compare(reset,good,0,size),"Reset")
            bounds={}
            for role,label in zip("ABC",(k,i,spare),strict=True):
                lo=mid+5*order.index(label)
                bounds[role]=[lo,lo+5]
            changes={role:not compare(good,full,*pos) for role,pos in bounds.items()}
            rt.log("isolation",**meta,offsets=[end,mid,size],bounds=bounds,changes=changes,ms=elapsed(t))
            ref=query(d,good,dict(**meta,arm="clean"))
            if j==0:
                query(d,fork(good,good,bounds["B"]),dict(**meta,arm="identity"),ref)
            for arm in ("A","B","C","AB","AC","BC","ABC"):
                if arm=="ABC":
                    candidate=full
                elif len(arm)==1:
                    candidate=fork(good,full,bounds[arm])
                else:
                    missing=next(v for v in "ABC" if v not in arm)
                    candidate=fork(full,good,bounds[missing])
                t=perf_counter()
                require(compare(candidate,good,0,mid),"Unrestored source")
                for v,pos in bounds.items():
                    require(compare(candidate,full if v in arm else good,*pos),"Row discrepancy")
                rt.log("subset",**meta,arm=arm,ms=elapsed(t))
                query(d,candidate,dict(**meta,arm=arm))
            query(d,late,dict(**meta,arm="question"))
    rt.log("block",key=name,peak=rt.mx.get_peak_memory())
    print(name,round(elapsed(rt.start)/1000,1),flush=True)

if __name__=="__main__":rt.launch(run_item)
