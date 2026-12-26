"""Ordinary full prompts. No changes to cache contents."""
import sys
from materials import HERE,FIELDS,require
sys.path.insert(0,str(HERE.parent))
import runtime as rt
from runtime import prefill,fork,compare,perf_counter,elapsed

def read(cache,x,meta,gold,ref=None):
    before=fork(cache)
    result={}
    for field,word in zip(FIELDS,gold,strict=True):
        result[field]=rt.answer(fork(cache),x["queries"][field],dict(**meta,target=field),word,
                                None if ref is None else ref[field])
    t=perf_counter()
    require(before[0].offset==cache[0].offset and compare(before,cache,0,cache[0].offset),"History mutation")
    rt.log("immutable",**meta,ms=elapsed(t))
    return result

def run_item(d):
    m=d["mapping"]
    for index,item in enumerate(d["items"]):
        k,i=item["final"],item["alt"]
        for x in item["data"]:
            meta=dict(key=d["key"],order=item["order"],current=k,temp=i,phase=x["phase"],mode=x["mode"])
            good=prefill(x["ids"],dict(**meta,kind="whole"))
            gold=(x["initial"],k,m[k],m[k],m[i])
            ref=read(good,x,meta,gold)
            if index%6==0 and x["mode"]=="update" and x["phase"]=="after":
                n=good[0].offset
                check=fork(good,good,[n-20,n-5])
                require(compare(good,check,0,n),"Self copy")
                read(check,x,meta|dict(mode="identity"),gold,ref)
    rt.log("block",key=d["key"],peak=rt.mx.get_peak_memory())
    print(d["key"],round(elapsed(rt.start)/1000,1),flush=True)
if __name__=="__main__":rt.launch(run_item)
