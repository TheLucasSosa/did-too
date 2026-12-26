"""P19. Add the change measured in a different color table at identical positions."""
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
    name=d["key"]
    donor=docs[d["family"]+"-"+str(1-d["version"])]
    src={k:prefill(ids,dict(kind="prefix",key=name,current=k)) for k,ids in d["prefixes"].items()}
    a,b=d["pair"]
    end=src[a][0].offset
    span=[end-2,end-1]
    mid=end+15
    require(compare(src[a],src[b],0,end-2) and not compare(src[a],src[b],*span),"Selector")
    for k,i in ((a,b),(b,a)):
        tag=dict(key=name,current=k,temp=i)
        listing=d["lists"]["same"]
        clean=prefill(listing,dict(**tag,kind="list"),fork(src[k]))
        touched=prefill(listing,dict(**tag,kind="exposure"),fork(src[k],src[i],span))
        restored=fork(touched,clean,span)
        t=perf_counter()
        require(compare(touched,src[i],0,end-1) and compare(touched,src[k],end-1,end),"Exposure")
        require(compare(restored,src[k],0,end) and compare(restored,touched,end,mid),"Restoration")
        require(compare(clean,src[k],0,end) and not compare(clean,restored,end,mid),"List")
        rt.log("exposed",**tag,ms=elapsed(t))
        for j,(table,foreign) in enumerate(zip(d["keys"],donor["keys"],strict=True)):
            order=table["order"]
            meta=dict(**tag,order=order)
            def extend(tab,history,kind):
                return prefill(tab["ids"],dict(**meta,kind=kind),fork(history))
            good=extend(table,clean,"good")
            here=extend(table,restored,"here")
            other=extend(foreign,clean,"other")
            changed=extend(foreign,restored,"changed")
            t=perf_counter()
            for x in (good,other):require(compare(x,clean,0,mid),"Clean")
            for x in (here,changed):require(compare(x,restored,0,mid),"Exposure")
            require(not compare(here,good,mid,mid+15) and not compare(changed,other,mid,mid+15),"No change")
            rt.log("isolation",**meta,ms=elapsed(t))
            both=[order.index(k),order.index(i)]
            spare=[n for n in range(3) if n not in both]
            ref=query(d,good,dict(**meta,arm="clean"))
            if j==0 and k==a:
                ident=dict(**meta,arm="identity")
                zero=add_change(good,other,other,mid,both,"KV",1,ident)
                require(compare(zero,good,0,mid+15),"Zero arithmetic changed state")
                query(d,zero,ident,ref)
            for arm,rows,fields,sign in (
                ("joint",both,"KV",1),("keys",both,"K",1),("values",both,"V",1),
                ("reverse",both,"KV",-1),("unrelated",spare,"KV",1),
                ("A",both[:1],"KV",1),("B",both[1:],"KV",1)):
                data=dict(**meta,arm=arm)
                candidate=add_change(good,other,changed,mid,rows,fields,sign,data)
                query(d,candidate,data)
            reset=fork(candidate,good,[mid,mid+15])
            t=perf_counter()
            require(compare(reset,good,0,mid+15),"Reset")
            rt.log("reset",**meta,ms=elapsed(t))
    rt.log("block",key=name,peak=rt.mx.get_peak_memory())
    print(name,round(elapsed(rt.start)/1000,1),flush=True)

if __name__=="__main__":rt.launch(run_item)
