"""P33. Resident old records, fresh board, free greedy decoding. Helpers adapted from P32."""
from parse import parse,software
from time import perf_counter
start=perf_counter()
import datetime as dt
import fcntl
import importlib.metadata
import json
import platform
import sys
from materials import HERE, ROOT, MODEL, PROJECT, SEED, story, require, tokenizer, build
import demo
from demo import elapsed

io=0
seen_masks=set()
def log(event,**fields):
    global io
    t=perf_counter()
    fp.write(json.dumps(dict(event=event,wall_ms=elapsed(start),io_ms=io,**fields),allow_nan=False)+"\n")
    fp.flush()
    io+=elapsed(t)

def checkmask(cache,n):
    offset=cache[0].offset
    require(len(cache)==36 and all(c.offset==offset for c in cache),"Offset mismatch")
    if (offset,n) not in seen_masks:
        t=perf_counter()
        require(n>1 and cache[0].make_mask(n,return_array=False,window_size=None)=="causal",
                "Noncausal mask")
        mask=cache[0].make_mask(n,return_array=True,window_size=None)
        require(mask.tolist()==[[col<=offset+j for col in range(offset+n)] for j in range(n)],
                "Wrong mask bounds")
        require(cache[0].make_mask(1,return_array=False,window_size=None) is None, "Decode mask")
        seen_masks.add((offset,n))
        log("mask",offset=offset,n=n,ms=elapsed(t))

def prefill(name,ids,cache=None):
    log("attempt",kind="prefill",name=name)
    if cache is None:
        cache=make_prompt_cache(model)
    checkmask(cache,len(ids))
    off=cache[0].offset
    t=perf_counter()
    logits=model(mx.array([ids]),cache=cache)
    mx.eval(logits,*[v for l in cache for v in l.keys_and_values()])
    mx.synchronize()
    require(all(c.offset==off+len(ids) for c in cache),"Prefill bounds")
    log("prefill",name=name,ids=ids,offset=off,ms=elapsed(t))
    return cache

def fork(base,name="fork",source=None,span=None):
    t=perf_counter()
    out=demo.fork_cache(base,source if source is not None else base,span)
    log("copy",name=name,span=span,n=base[0].offset,ms=elapsed(t))
    return out

def identical(x,y,lo,hi):
    require(0<=lo<hi<=min(x[0].offset,y[0].offset),"Cache bounds")
    # Compare bits, including signed zeros.
    tests=[mx.array_equal(a[:,:,lo:hi].view(mx.uint8),b[:,:,lo:hi].view(mx.uint8))
           for p,q in zip(x,y,strict=True)
           for a,b in zip(p.keys_and_values(),q.keys_and_values(),strict=True)]
    return bool(mx.all(mx.stack(tests)).item())

def sanity():
    for i,s in enumerate(story.CHECKS):
        prompt,ids=story.chat(tok,s)
        for mode in ("normal","zero","repeat"):
            log("attempt",kind="check",i=i,mode=mode)
            row,scores=demo.generate(model,tok,ids,make_prompt_cache(model),mode=="zero")
            if mode=="normal":
                ref=row,scores
            ok=demo.same(ref,row,scores)
            log("check",i=i,mode=mode,prompt=prompt,ids=ids,**row)
            require(ok,"No-op drift")


def schedule(d,k,arm,suffix):
    # Merge adjacent fresh spans, including the revised ID and the new board.
    now=d["letters"][0]
    edit=d["edits"][now]
    old=d["edits"][k][0]
    parts=[(True,edit.copy())]
    for j in range(0,len(d["avail"]),5):
        row=d["avail"][j:j+5]
        fresh=arm=="dense" or (arm=="repair" and row[1] in (old,edit[0]))
        if parts[-1][0]!=fresh:
            parts.append((fresh,[]))
        parts[-1][1].extend(row)
    if not parts[-1][0]:
        parts.append((True,[]))
    parts[-1][1].extend(suffix)
    return parts

def restore(live,old,n):
    t=perf_counter()
    lo=live[0].offset
    hi=lo+n
    for c,z in zip(live,old,strict=True):
        require(c.offset==lo and z.offset>=hi,"Old bounds")
        c.update_and_fetch(*[v[:,:,lo:hi] for v in z.keys_and_values()])
    require(all(c.offset==hi for c in live) and identical(live,old,lo,hi),"Stale copy")
    mx.synchronize()
    log("reuse",lo=lo,hi=hi,ms=elapsed(t))

def block(d,index):
    start_block=perf_counter()
    now,a,b=d["letters"]
    log("begin",key=d["key"])
    common=prefill("prefix",d["common"])
    histories={k:prefill("old-"+k,d["edits"][k]+d["avail"],fork(common)) for k in (a,b)}
    saved={k:fork(h,"snapshot") for k,h in histories.items()}
    refs={}
    for r,arm,q,k in d["schedule"]:
        p=d["palettes"][r]
        tail=p["board"]+d["queries"][q]
        tag=dict(key=d["key"],r=r,arm=arm,q=q,old=k)
        log("attempt",kind="request",**tag)
        t=perf_counter()
        parts=schedule(d,k,arm,tail)
        select=elapsed(t)
        live=fork(common)
        for fresh,ids in parts[:-1]:
            if fresh:
                prefill("edit",ids,live)
            else:
                restore(live,histories[k],len(ids))
        ids=parts[-1][1]
        checkmask(live,len(ids))
        before=elapsed(t)
        row,scores=demo.generate(model,tok,ids,live)
        decoded=elapsed(t)
        tt=perf_counter()
        label,city=parse(row["text"],row["stopped"],q,p["mapping"])
        parsed=elapsed(tt)
        result=software(label,p["mapping"]) if q=="id" else None
        finished=elapsed(t)
        lookup=elapsed(tt)-parsed if q=="id" else 0
        tt=perf_counter()
        # Store the raw ID-first generated prefix through the vertical bar.
        prefix_ids=[]
        if q=="id_first" and label:
            for j in range(1,len(row["output"])):
                chunk=tok.decode(row["output"][:j])
                if "|" in chunk:
                    if chunk.endswith("|") and chunk==row["text"].partition("|")[0]+"|":
                        prefix_ids=row["output"][:j]
                    break
        ok=True
        if arm=="dense":
            ix=(r,q)
            if ix in refs:
                ok=demo.same(refs.pop(ix),row,scores)
            else:
                refs[ix]=(row,scores)
        off=common[0].offset
        require(identical(live,common,0,off),"Prefix drift")
        require(sum((v for f,v in parts),[])==d["edits"][now]+d["avail"]+tail,"Segment IDs")
        for fresh,v in parts:
            if not fresh:
                require(identical(live,histories[k],off,off+len(v)),"Reused span drift")
            off+=len(v)
        require(all(c.offset==off+row["calls"]-1 for c in live),"Final length")
        ms=elapsed(tt)
        log("answer",**tag,**row,label=label,city=city,result=result,prefix_ids=prefix_ids,
            parts=[[f,len(v)] for f,v in parts],fresh=sum(len(v) for f,v in parts if f),
            serial=row["calls"]+len(parts)//2,select_ms=select,setup_ms=before,
            first_total_ms=before+row["first_ms"],stop_total_ms=before+row["completion_ms"],
            decoded_ms=decoded,parse_ms=parsed,lookup_ms=lookup,finished_ms=finished,
            validation_ms=ms,checked_ms=elapsed(t))
        require(ok,"Dense no-op drift")
    require(not refs,"Missing clean repeat")
    for k in (a,b):
        require(identical(saved[k],histories[k],0,histories[k][0].offset),"Old drift")
    log("end",key=d["key"],ms=elapsed(start_block),peak=mx.get_peak_memory())
    print(index+1,d["key"],round(elapsed(start)/1000,1),flush=True)

def main():
    global mx,make_prompt_cache,model,tok
    files=[HERE/f for f in ("manifest.json","materials.py","run.py","score.py","parse.py")]
    files += [PROJECT/f for f in ("story.py","demo.py","snapshot.json","requirements.txt")]
    hashes={str(p.relative_to(ROOT)):story.digest(p) for p in files}
    log("start",utc=dt.datetime.now(dt.UTC).isoformat(),os=platform.platform(),
        python=platform.python_version(),hashes=hashes,snapshot=story.SNAPSHOT,seed=SEED,
        cap=16,stop=story.STOP,mode="greedy",split="development")
    require(sys.version_info[:3]==(3,14,8) and (story.STOP,story.CAP)==(151645,8),"Settings")
    versions={}
    for line in (PROJECT/"requirements.txt").read_text().splitlines():
        pkg,expected=line.split("==")
        versions[pkg]=importlib.metadata.version(pkg)
        require(versions[pkg]==expected,pkg)
    t=perf_counter()
    story.verify_snapshot(MODEL)
    tok=tokenizer()
    plan=json.loads((HERE/"manifest.json").read_text())
    require(plan==build(tok),"Changed input")
    require(plan['cap']==16 and plan['stop']==story.STOP,'Generation settings')
    log("verified",ms=elapsed(t),versions=versions)
    t=perf_counter()
    import mlx.core as mx
    from mlx_lm.models.cache import KVCache,make_prompt_cache
    from mlx_lm.utils import load_model
    require(mx.metal.is_available() and mx.default_device()==mx.gpu,"Metal unavailable")
    demo.CAP=16
    demo.KVCache=KVCache
    demo.mx=mx
    mx.random.seed(SEED)
    log("backend",ms=elapsed(t),device=str(mx.default_device()))
    t=perf_counter()
    model,cfg=load_model(MODEL)
    model.eval()
    mx.synchronize()
    require(cfg["eos_token_id"]==story.STOP and cfg["model_type"]=="qwen3","Model mismatch")
    log("load",ms=elapsed(t))
    sanity()
    for j,d in enumerate(plan["docs"]):
        block(d,j)
    log("complete",peak=mx.get_peak_memory())

if __name__=="__main__":
    with (ROOT/".pilot/overnight.lock").open("a") as lock, (HERE/sys.argv[1]).open("x") as fp:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            main()
        except BaseException as err:
            log("error",type=type(err).__name__,message=str(err))
            raise
