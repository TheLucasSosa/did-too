"""P22. Compare two ways to transfer a list when the text and history coincide."""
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

def difference(x,y,lo,hi):
    mx=rt.mx
    diffs=[mx.abs(u[:,:,lo:hi].astype(mx.float32)-v[:,:,lo:hi].astype(mx.float32))
        for a,b in zip(x,y,strict=True) for u,v in zip(a.keys_and_values(),b.keys_and_values(),strict=True)]
    maximum=mx.max(mx.stack([mx.max(diff) for diff in diffs]))
    count=mx.sum(mx.stack([mx.sum(diff!=0) for diff in diffs]))
    mx.eval(maximum,count)
    return dict(maximum=maximum.item(),count=count.item(),size=sum(u.size for u in diffs))

def run_item(d):
    if d["version"]==1:return
    name=d["key"]
    donor=docs[d["family"]+"-1"]
    src={k:prefill(ids,dict(kind="prefix",key=name,current=k)) for k,ids in d["prefixes"].items()}
    a,b=d["pair"]
    end=src[a][0].offset
    span=[end-2,end-1]
    mid=end+15
    require(compare(src[a],src[b],0,end-2) and not compare(src[a],src[b],*span),"Selector")
    for k,i in ((a,b),(b,a)):
        z=next(c for c in d["letters"] if c not in (k,i))
        tag=dict(key=name,current=k,temp=i,spare=z)
        def extend(ids,cache,kind,meta):
            return prefill(ids,dict(**meta,kind=kind),fork(cache))
        normal=extend(donor["lists"]["same"],src[k],"donor list",tag)
        touched=extend(donor["lists"]["same"],fork(src[k],src[i],span),"donor exposure",tag)
        exposed=fork(touched,normal,span)
        t=perf_counter()
        require(compare(touched,src[i],0,end-1) and compare(touched,src[k],end-1,end),"Exposure")
        require(compare(exposed,src[k],0,end) and compare(exposed,touched,end,mid),"Restoration")
        require(compare(normal,src[k],0,end) and not compare(normal,exposed,end,mid),"List")
        rt.log("exposed",**tag,ms=elapsed(t))
        rec={x:extend(d["layout"][k][d["letters"]][x+"0"]["early"],src[k],"recipient"+x,tag) for x in "01"}
        require(compare(rec["0"],normal,0,mid),"Identical list")
        receiver=rec["0"]
        for j,table in enumerate(donor["keys"]):
            order=table["order"]
            for code in ("00","01"):
                meta=dict(**tag,order=order,layout=code)
                ids=d["layout"][k][order][code]["late"]
                indirect=add_change(receiver,normal,exposed,end,[0,1,2],"KV",1,dict(**meta,arm="early"))
                direct=fork(receiver,exposed,[end,mid])
                require(compare(direct,exposed,0,mid) and compare(indirect,direct,0,end),"Source")
                def finish(cache,kind):
                    after=extend(ids,cache,kind,meta)
                    restored=fork(after,receiver_full,[end,mid])
                    require(compare(restored,normal,0,mid) and compare(restored,after,mid,mid+15),"Table isolation")
                    return restored
                receiver_full=extend(ids,receiver,"intact",meta)
                r=finish(indirect,"arithmetic")
                c=finish(direct,"copy")
                t=perf_counter()
                list_err=difference(indirect,direct,end,mid)
                key_err=difference(r,c,mid,mid+15)
                rt.log("difference",**meta,listing=list_err,table=key_err,ms=elapsed(t))
                indirect_answers=query(d,r,dict(**meta,arm="early"))
                direct_answers=query(d,c,dict(**meta,arm="exact"))
                t=perf_counter()
                mx=rt.mx
                max_error={q:mx.max(mx.abs(indirect_answers[q][1]-direct_answers[q][1])).item() for q in FIELDS}
                rt.log("logits",**meta,delta=max_error,ms=elapsed(t))
                if j==0 and code=="00":
                    zero=add_change(direct,normal,normal,end,[0,1,2],"KV",1,dict(**meta,arm="noop"))
                    require(compare(zero,direct,0,mid),"Zero list drift")
                    again=finish(zero,"noop")
                    require(compare(again,c,0,mid+15),"Zero table drift")
                    query(d,again,dict(**meta,arm="noop"),direct_answers)
    rt.log("block",key=name,peak=rt.mx.get_peak_memory())
    print(name,round(elapsed(rt.start)/1000,1),flush=True)
if __name__=="__main__":rt.launch(run_item)
