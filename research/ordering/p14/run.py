"""P14. Expose a temporary history at exactly one of three processing stages."""
from materials import HERE,story,require
from tags import FIELDS,gold
from runtime import prefill, fork, compare, elapsed, perf_counter
import runtime as rt

def ask(d,current,cache,arm,ref=None):
    before=fork(cache)
    answers={}
    for t in FIELDS:
        query=d["queries"][current][t]["ids"]
        meta=dict(key=d["key"],arm=arm,current=current,target=t)
        answers[t]=rt.answer(fork(cache),query,meta,gold(d,current)[t],None if ref is None else ref[t])
    t=perf_counter()
    require(cache[0].offset==before[0].offset and compare(cache,before,0,before[0].offset),"Readout leak")
    rt.log("immutable",key=d["key"],current=current,arm=arm,ms=elapsed(t))
    return answers

def run_item(d):
    a,b=d["alphabet"][:2]
    key=d["key"]
    src={k:prefill(d["prefixes"][k],dict(key=key,current=k,kind="choice")) for k in (a,b)}
    end=src[a][0].offset
    mid=end+len(d["availability"])
    last=mid+len(d["rename"])
    size=last+len(d["table"])
    select=[end-2,end-1]
    avail=[end,mid]
    require(compare(src[a],src[b],0,end-2) and not compare(src[a],src[b],*select),"Selector")
    for k,i in ((a,b),(b,a)):
        meta=dict(key=key,current=k,temp=i)
        def append(part,cache,mode):
            return prefill(d[part],dict(**meta,kind=part,mode=mode),fork(cache))
        listing=append("availability",src[k],"clean")
        rename=append("rename",listing,"clean")
        clean=append("table",rename,"clean")
        ref=ask(d,k,clean,"clean")
        if d["layout"]==0 and d["version"]==0:
            ask(d,k,fork(clean,clean,[end,last]),"identity",ref)
        wrong=append("availability",fork(src[k],src[i],select),"exposed")
        stale=fork(wrong,listing,select)
        raw=append("rename",stale,"rename")
        propagated=fork(raw,rename,avail)
        via=append("table",propagated,"rename")
        rename_only=fork(via,clean,[mid,last])
        direct=fork(rename,raw,avail)
        mixed=append("table",direct,"color")
        color_only=fork(mixed,clean,avail)
        question_only=fork(clean,mixed,avail)
        reset=fork(rename_only,clean,[last,size])
        t=perf_counter()
        require(compare(clean,src[k],0,end) and compare(clean,listing,0,mid) and compare(clean,rename,0,last),"Clean")
        require(compare(wrong,src[i],0,end-1) and compare(wrong,src[k],end-1,end),"Exposure")
        require(compare(stale,src[k],0,end) and compare(stale,wrong,end,mid) and not compare(stale,listing,end,mid),"List")
        require(compare(raw,stale,0,mid) and compare(propagated,listing,0,mid) and compare(propagated,raw,mid,last),"Rename recording")
        require(compare(via,propagated,0,last) and compare(rename_only,clean,0,last)
                and compare(rename_only,via,last,size),"Rename isolation")
        require(compare(direct,stale,0,mid) and compare(direct,clean,mid,last) and compare(mixed,direct,0,last)
                and compare(color_only,clean,0,last) and compare(color_only,mixed,last,size),"Color isolation")
        require(compare(question_only,stale,0,mid) and compare(question_only,clean,mid,size),"Question isolation")
        require(compare(reset,clean,0,size),"Reset")
        changes=[not compare(raw,clean,mid,last),not compare(rename_only,clean,last,size),not compare(color_only,clean,last,size)]
        rt.log("isolation",**meta,offsets=[end,mid,last,size],changes=changes,ms=elapsed(t))
        for arm,cache in (("rename",rename_only),("color",color_only),("question",question_only)):
            ask(d,k,cache,arm)
    rt.log("block",key=key,peak=rt.mx.get_peak_memory())
    print(key,round(elapsed(rt.start)/1000,1),flush=True)

if __name__=="__main__":
    require(story.digest(HERE.parent/"tags.py")=="3638dbd4cde234e89feb721a702564ecb56df0d332b1ac35536aa641fa0cd457","Changed tag materials")
    rt.launch(run_item)
