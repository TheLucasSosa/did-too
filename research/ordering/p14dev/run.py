"""P14 development on completely intact histories. No donor changes."""
from materials import HERE,story,require
from tags import FIELDS,gold
import runtime as rt
from runtime import compare, fork, prefill, elapsed, perf_counter

def ask(d,k,cache,arm,ref=None):
    before=fork(cache)
    results={}
    for t in FIELDS:
        meta=dict(key=d["key"],current=k,arm=arm,target=t)
        results[t]=rt.answer(fork(cache),d["queries"][k][t]["ids"],meta,gold(d,k)[t],None if ref is None else ref[t])
    t=perf_counter()
    require(cache[0].offset==before[0].offset and compare(before,cache,0,before[0].offset),"Leak")
    rt.log("immutable",key=d["key"],current=k,arm=arm,ms=elapsed(t))
    return results

def run_item(d):
    for k in d["alphabet"][:2]:
        meta=dict(key=d["key"],current=k)
        cache=prefill(d["prefixes"][k],dict(**meta,kind="choice"))
        end=cache[0].offset
        for part in ("availability","rename","table"):
            cache=prefill(d[part],dict(**meta,kind=part),cache)
        answers=ask(d,k,cache,"clean")
        if d["layout"]==d["version"]==0 and k==d["alphabet"][0]:
            ask(d,k,fork(cache,cache,[end,end+20]),"identity",answers)
    rt.log("block",key=d["key"],peak=rt.mx.get_peak_memory())
    print(d["key"],round(elapsed(rt.start)/1000,1),flush=True)
if __name__=="__main__":
    require(story.digest(HERE.parent/"tags.py")=="3638dbd4cde234e89feb721a702564ecb56df0d332b1ac35536aa641fa0cd457","Changed tag materials")
    rt.launch(run_item)
