"""One request from a resident common prefix, old cache and new token buffer."""
import json, sys
from random import Random
from materials import HERE, FIELDS, require, story
sys.path.insert(0,str(HERE.parent))
import runtime as rt
from runtime import prefill,fork,compare,perf_counter,elapsed
docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
rng=Random(251226)

SLOTS={"noun":(0,),"label":(1,),"is":(2,),"available":(3,),"end":(4,),
       "pair":(1,2),"tail":(2,3,4),"both":tuple(range(5)),"reuse":()}
ARMS=["dense"]+list(SLOTS)

def schedule(arm,previous,current,listing,suffix):
    if arm=="dense":
        return [(True,current+listing+suffix)]
    parts=[(True,current.copy())]
    for j in range(0,len(listing),5):
        match=listing[j+1] in (previous[0],current[0])
        for slot,value in enumerate(listing[j:j+5]):
            fresh=match and slot in SLOTS[arm]
            if fresh!=parts[-1][0]:parts.append((fresh,[]))
            parts[-1][1].append(value)
    if not parts[-1][0]:parts.append((True,[]))
    parts[-1][1].extend(suffix)
    return parts

def append_old(live,old,length,tag):
    t=perf_counter()
    lo=live[0].offset
    hi=lo+length
    for a,b in zip(live,old,strict=True):
        require(a.offset==lo and b.offset>=hi,"Old bounds")
        a.update_and_fetch(*[p[:,:,lo:hi] for p in b.keys_and_values()])
    require(all(l.offset==hi for l in live) and compare(live,old,lo,hi),"Copy")
    rt.mx.synchronize()
    rt.log("reuse",**tag,start=lo,n=length,ms=elapsed(t))

def issue(d,common,old,k,i,q,arm,r,ref):
    tag=dict(key=d["key"],current=k,temp=i,arm=arm,target=q,rep=r)
    gold=k if q=="letter" else d["mapping"][i if q=="second" else k]
    wall=perf_counter()
    parts=schedule(arm,d["prefixes"][i][-2:],d["prefixes"][k][-2:],d["lists"]["same"],
                   d["keys"][0]["ids"]+d["queries"][k][q])
    rt.log("select",**tag,ms=elapsed(wall),plan=[(f,len(v)) for f,v in parts])
    live=fork(common)
    for j,(fresh,ids) in enumerate(parts[:-1]):
        if fresh:
            live=prefill(ids,dict(**tag,kind="replay",j=j),live)
        else:
            append_old(live,old,len(ids),dict(**tag,j=j))
    ids=parts[-1][1]
    rt.log("attempt",kind="read",**tag)
    prior=elapsed(wall)
    row,logits=rt.demo.generate(rt.model,rt.tok,ids,live)
    decoded=elapsed(wall)
    t=perf_counter()
    row.update(story.score(row["text"],row["stopped"],gold.lower()))
    ok=ref is None or rt.demo.same(ref,row,logits)
    rt.log("read",**tag,**row,score_ms=elapsed(t))
    require(ok,"Repeat drift")
    t=perf_counter()
    base=common[0].offset
    require(compare(live,common,0,base),"Prefix changed")
    require(all(l.offset==base+sum(len(v) for _,v in parts)+row["calls"]-1 for l in live),"Final length")
    cursor=base
    for fresh,v in parts:
        if not fresh:require(compare(live,old,cursor,cursor+len(v)),"Reuse changed")
        cursor+=len(v)
    rt.log("request",**tag,pre_ms=prior,first_ms=prior+row["first_ms"],
           end_ms=prior+row["completion_ms"],decoded_ms=decoded,checked_ms=elapsed(wall),
           ms=elapsed(t),calls=row["calls"]+sum(f for f,_ in parts)-1,
           fresh=sum(len(v) for f,v in parts if f),total=sum(len(v) for f,v in parts))
    return row,logits

def run_item(d):
    if d["version"]:return
    a,b=d["pair"]
    common=prefill(d["prefixes"][a][:-2],dict(key=d["key"],kind="source"))
    for k,i in ((a,b),(b,a)):
        old=prefill(d["prefixes"][i][-2:]+d["lists"]["same"],
                    dict(key=d["key"],kind="previous",current=i),fork(common))
        snapshot=fork(old)
        for qd in (d,docs[d["key"][:-1]+"1"]):
            for q in ("color","letter","named","second"):
                for arm in rng.sample(ARMS,len(ARMS)):
                    result=issue(qd,common,old,k,i,q,arm,0,None)
                    if q=="color" and arm=="both":ref=result
            issue(qd,common,old,k,i,"color","both",1,ref)
        t=perf_counter()
        require(compare(old,snapshot,0,old[0].offset) and compare(common,old,0,common[0].offset),"History drift")
        rt.log("immutable",key=d["key"],current=k,ms=elapsed(t))
    rt.log("block",key=d["key"],peak=rt.mx.get_peak_memory())
    print(d["key"],round(elapsed(rt.start)/1000,1),flush=True)

if __name__=="__main__":rt.launch(run_item)
