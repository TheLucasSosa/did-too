"""P18. Selectively replace keys or values while keeping the recipient colors fixed."""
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

def substitute(good,donor,mid,selected,channels,meta):
    t=perf_counter()
    mx=rt.mx
    n=mid+15
    areas=[(0,mid)]+[(mid+5*j,mid+5*(j+1)) for j in range(3)]
    masks=[[False]+[c in channels and j in selected for j in range(3)] for c in "KV"]
    require(len(good)==len(donor)==36,"Layers")
    states=[]
    checks=[]
    for g,h in zip(good,donor,strict=True):
        require(g.offset==h.offset==n,"Offset")
        expected=[]
        for u,v,mask in zip(g.keys_and_values(),h.keys_and_values(),masks,strict=True):
            require(u.shape==v.shape==(1,8,n,128),"Shape")
            expected.append([(v if take else u)[:,:,lo:hi] for (lo,hi),take in zip(areas,mask,strict=True)])
        state=rt.demo.KVCache()
        state.update_and_fetch(*[mx.concatenate(blocks,axis=2) for blocks in expected])
        for result,u,v,mask in zip(state.keys_and_values(),g.keys_and_values(),h.keys_and_values(),masks,strict=True):
            for j,(lo,hi) in enumerate(areas):
                checks.append(mx.array_equal(result[:,:,lo:hi],(v if mask[j] else u)[:,:,lo:hi]))
        states.append(state)
    require(mx.all(mx.stack(checks)).item(),"Replacement")
    mx.synchronize()
    rt.log("substitution",**meta,rows=selected,channels=channels,mid=mid,ms=elapsed(t))
    return states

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
                query(d,substitute(good,good,mid,both,"K",ident),ident,ref)
            for arm,other_cache,rows,fields in (
                ("joint",here,both,"KV"),("keys",here,both,"K"),("values",here,both,"V"),
                ("baseline",other,both,"K"),("transfer",changed,both,"K"),
                ("spare_base",other,spare,"K"),("spare_delta",changed,spare,"K")):
                data=dict(**meta,arm=arm)
                candidate=substitute(good,other_cache,mid,rows,fields,data)
                query(d,candidate,data)
            reset_meta=dict(**meta,arm="reset")
            reset=substitute(candidate,good,mid,spare,"K",reset_meta)
            t=perf_counter()
            require(compare(reset,good,0,mid+15),"Reset")
            rt.log("reset",**meta,ms=elapsed(t))
    rt.log("block",key=name,peak=rt.mx.get_peak_memory())
    print(name,round(elapsed(rt.start)/1000,1),flush=True)

if __name__=="__main__":rt.launch(run_item)
