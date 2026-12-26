"""P23. Add the change measured in a different color table at identical positions."""
import sys,json
from materials import HERE, FIELDS, require
sys.path.insert(0,str(HERE.parent))
import runtime as rt
from runtime import prefill,fork,compare,perf_counter,elapsed

def query(d,cache,meta,ref=None):
    immutable=fork(cache)
    k=meta["current"]
    results={}
    z=meta["spare"]
    m=d["mapping"]
    for q,correct in zip(FIELDS,(k,m[k],m[k],m[meta["temp"]],m[z]),strict=True):
        results[q]=rt.answer(fork(cache),d["queries"][k][q],dict(**meta,target=q),correct,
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

def add_change(good,baseline,affected,mid,selected,channels,sign,meta):
    t=perf_counter()
    mx=rt.mx
    n=mid+15
    areas=[(0,mid)]+[(mid+5*j,mid+5*(j+1)) for j in range(3)]
    require(len(good)==len(affected)==len(baseline)==36 and sign in (-1,1),"Layers")
    result=[]
    checks=[]
    for g,u,v in zip(good,baseline,affected,strict=True):
        require(g.offset==u.offset==v.offset==n,"Offset")
        state=rt.demo.KVCache()
        entries=[]
        for channel,a,b,c in zip("KV",g.keys_and_values(),u.keys_and_values(),v.keys_and_values(),strict=True):
            require(a.shape==b.shape==c.shape==(1,8,n,128) and a.dtype==b.dtype==c.dtype,"Shape")
            blocks=[]
            for j,(lo,hi) in enumerate(areas):
                fresh=a[:,:,lo:hi]
                if j-1 in selected and channel in channels:
                    delta=c[:,:,lo:hi].astype(mx.float32)-b[:,:,lo:hi].astype(mx.float32)
                    fresh=(fresh.astype(mx.float32)+delta*sign).astype(a.dtype)
                blocks.append(fresh)
            entries.append(mx.concatenate(blocks,axis=2))
        state.update_and_fetch(*entries)
        for channel,new,a,b,c in zip("KV",state.keys_and_values(),g.keys_and_values(),u.keys_and_values(),v.keys_and_values(),strict=True):
            checks.append(mx.all(mx.isfinite(new)))
            target=a.astype(mx.float32)+sign*(c.astype(mx.float32)-b.astype(mx.float32))
            for j,(lo,hi) in enumerate(areas):
                expected=target.astype(a.dtype) if j-1 in selected and channel in channels else a
                checks.append(mx.array_equal(new[:,:,lo:hi],expected[:,:,lo:hi]))
        result.append(state)
    require(mx.all(mx.stack(checks)).item(),"Addition error")
    mx.synchronize()
    rt.log("substitution",**meta,rows=selected,channels=channels,sign=sign,mid=mid,ms=elapsed(t))
    return result

def run_item(d):
    if d["version"]==1:return
    name=d["key"]
    donor=docs[d["family"]+"-1"]
    src={k:prefill(ids,dict(kind="prefix",key=name,current=k)) for k,ids in d["prefixes"].items()}
    other={k:prefill(donor["prefixes"][l],dict(kind="donor_prefix",key=name,current=k,source=l)) for k,l in zip(d["pair"],donor["pair"],strict=True)}
    a,b=d["pair"]
    end=src[a][0].offset
    span=[end-2,end-1]
    mid=end+15
    require(compare(src[a],src[b],0,end-2) and not compare(src[a],src[b],*span),"Selector")
    require(compare(other[a],other[b],0,end-2) and not compare(other[a],other[b],*span),"Donor selector")
    for k,i in ((a,b),(b,a)):
        z=next(c for c in d["letters"] if c not in (k,i))
        tag=dict(key=name,current=k,temp=i,spare=z)
        def extend(ids,cache,kind,meta):
            return prefill(ids,dict(**meta,kind=kind),fork(cache))
        normal=extend(donor["lists"]["same"],other[k],"donor list",tag)
        touched=extend(donor["lists"]["same"],fork(other[k],other[i],span),"donor exposure",tag)
        exposed=fork(touched,normal,span)
        t=perf_counter()
        require(compare(touched,other[i],0,end-1) and compare(touched,other[k],end-1,end),"Exposure")
        require(compare(exposed,other[k],0,end) and compare(exposed,touched,end,mid),"Restoration")
        require(compare(normal,other[k],0,end) and not compare(normal,exposed,end,mid),"List")
        rt.log("exposed",**tag,ms=elapsed(t))
        rec={x:extend(d["layout"][k][d["letters"]][x+"0"]["early"],src[k],"recipient"+x,tag) for x in "01"}
        require(not compare(rec["0"],normal,end,mid),"Disjoint list")
        for j,table in enumerate(donor["keys"]):
            order=table["order"].translate(str.maketrans(donor["letters"],d["letters"]))
            donmeta=dict(**tag,order=order)
            base=extend(table["ids"],normal,"donor base",donmeta)
            alt=extend(table["ids"],exposed,"donor affected",donmeta)
            require(compare(base,normal,0,mid) and compare(alt,exposed,0,mid),"Donor changed")
            for code,view in d["layout"][k][order].items():
                meta=dict(**donmeta,layout=code)
                receiver=rec[code[0]]
                good=extend(view["late"],receiver,"clean",meta)
                ref=query(d,good,dict(**meta,arm="clean"))
                def intervene(stage,sgn,noop=False):
                    arm=("zero_" if noop else "negative_" if sgn<0 else "")+stage
                    data=dict(**meta,arm=arm)
                    if stage=="early":
                        modified=add_change(receiver,normal,normal if noop else exposed,end,[0,1,2],"KV",sgn,data)
                        observed=extend(view["late"],modified,arm,data)
                        candidate=fork(observed,good,[end,mid])
                        require(compare(candidate,observed,mid,mid+15),"Downstream table")
                    else:
                        candidate=add_change(good,base,base if noop else alt,mid,[0,1,2],"KV",sgn,data)
                    t=perf_counter()
                    require(compare(candidate,good,0,mid),"Prefix")
                    changed=not compare(candidate,good,mid,mid+15)
                    if noop:require(not changed,"Identity")
                    rt.log("isolation",**data,changed=changed,ms=elapsed(t))
                    query(d,candidate,data,ref if noop else None)
                for stage in ("early","late"):
                    if j==0 and code=="00":intervene(stage,1,True)
                    for sign in (1,-1):intervene(stage,sign)
    rt.log("block",key=name,peak=rt.mx.get_peak_memory())
    print(name,round(elapsed(rt.start)/1000,1),flush=True)
if __name__=="__main__":rt.launch(run_item)
