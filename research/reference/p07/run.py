"""Offline P07. A complete run is one JSONL, never overwritten."""
from time import perf_counter
start=perf_counter()
import datetime as dt
import fcntl
import importlib.metadata
import json
import platform
import sys
from materials import HERE, BASE, MODEL, story, require, build, tokenizer
import demo
from demo import elapsed


def prefill(ids, meta, cache=None):
    log("attempt",stage="prefill",**meta)
    t=perf_counter()
    if cache is None:
        cache=make_prompt_cache(model)
    initial=cache[0].offset
    logits=model(mx.array([ids]),cache=cache)
    mx.eval(logits,*[a for layer in cache for a in layer.keys_and_values()])
    mx.synchronize()
    require(all(c.offset==initial+len(ids) for c in cache),"Bad prefill offset")
    log("prefill",**meta,n=len(ids),offset=initial,ms=elapsed(t))
    return cache


def fork(cache, donor=None, span=None):
    global copies
    t=perf_counter()
    result=demo.fork_cache(cache, donor if donor is not None else cache,span)
    copies+=1
    log("fork",n=copies,length=cache[0].offset,span=span,ms=elapsed(t))
    return result


def compare(a,b,lo,hi):
    flags=[mx.array_equal(x[:,:,lo:hi],y[:,:,lo:hi])
           for l,r in zip(a,b,strict=True)
           for x,y in zip(l.keys_and_values(),r.keys_and_values(),strict=True)]
    return mx.all(mx.stack(flags)).item()


def replay(base,seq,meta,label):
    c=fork(base)
    for j,token in enumerate(seq):
        c=prefill([token],dict(kind="replay",label=label,index=j,token=token,**meta),c)
    return c

def answer(cache,ids,meta,gold,ref=None):
    log("attempt",kind="read",**meta)
    row,logits=demo.generate(model,tok,ids,cache)
    t=perf_counter()
    row.update(story.score(row["text"],row["stopped"],gold.lower()))
    ok=ref is None or demo.same(ref,row,logits)
    log("read",**meta,**row,score_ms=elapsed(t))
    require(ok,"No-op drift")
    return row,logits

def run_item(d):
    key=d["key"]
    prefix=prefill(d["prefix"],dict(key=key,kind="prefix"))
    ident=fork(prefix,prefix,[0,len(d["prefix"])])
    for first in ["actor",*d["order"]]:
        q=d["queries"][first]
        meta=dict(key=key,first=first)
        natural=fork(prefix)
        gold=d["actor"] if first=="actor" else first
        initial=answer(natural,q["ids"],dict(**meta,target="first"),gold)
        if first=="actor":
            answer(fork(ident),q["ids"],dict(**meta,target="identity"),gold,initial)
        base=prefill(q["ids"],dict(**meta,kind="question"),fork(prefix))
        out=initial[0]["output"]
        cached=out[:-1]
        reproduced=replay(base,cached,meta,"natural")
        t=perf_counter()
        require(compare(natural,reproduced,0,natural[0].offset) and natural[0].offset==reproduced[0].offset,
                "Natural history mismatch")
        log("replayed",**meta,exact=True,ms=elapsed(t))
        for k in (d["order"] if first=="actor" else [first]):
            if first=="actor":
                seq=d["forced"][k]
                history=replay(base,seq,meta,"forced-"+k)
            else:
                seq=out[:-1] if initial[0]["stopped"] else out
                history=natural if initial[0]["stopped"] else prefill([out[-1]],dict(**meta,kind="last"),natural)
            original=fork(history)
            for field,tail in d["tails"][k].items():
                g=d["actor"] if field=="actor" else k
                if field!="repeat":g=d["mapping"][g]
                transcript=d["prefix"]+q["ids"]+seq+tail["ids"]
                require(tok.encode(tok.decode(transcript),add_special_tokens=False)==transcript,"Turn mismatch")
                require(history[0].offset==len(transcript)-len(tail["ids"]),"History offset")
                answer(fork(history),tail["ids"],dict(**meta,letter=k,target=field),g)
            t=perf_counter()
            require(compare(original,history,0,history[0].offset),"Mutated history")
            log("history",**meta,letter=k,ids=seq,ms=elapsed(t))
    require(compare(ident,prefix,0,len(d["prefix"])),"Prefix mutation")
    log("block",key=key,peak=mx.get_peak_memory())
    print(key,round(elapsed(start)/1000,1),flush=True)

def pilot(docs):
    for i,s in enumerate(story.CHECKS):
        prompt,ids=story.chat(tok,s)
        for mode in ("normal","zero","repeat"):
            log("attempt",kind="check",i=i,mode=mode)
            row,scores=demo.generate(model,tok,ids,make_prompt_cache(model),mode=="zero")
            if mode=="normal":
                ref=row,scores
            ok=demo.same(ref,row,scores)
            log("check",i=i,mode=mode,prompt=prompt,ids=ids,**row)
            require(ok,"Reproducibility failure")

    for d in docs:
        run_item(d)


def main():
    global mx,make_prompt_cache,model,tok
    files=[HERE/p for p in ("materials.py","manifest.json","run.py","summarize.py")]
    files += [BASE/"did-too"/p for p in ("demo.py","story.py","snapshot.json","requirements.txt")]
    log("start",utc=dt.datetime.now(dt.UTC).isoformat(),os=platform.platform(),
        python=platform.python_version(),hashes={str(p.relative_to(BASE)):story.digest(p) for p in files},
        snapshot=story.SNAPSHOT,seed=251226,cap=story.CAP,stop=story.STOP,mode="greedy",split="exploratory")
    require(sys.version_info[:3]==(3,14,8),"Version mismatch")
    versions={}
    for line in (BASE/"did-too/requirements.txt").read_text().splitlines():
        pkg,expected=line.split("==")
        versions[pkg]=importlib.metadata.version(pkg)
        require(versions[pkg]==expected,pkg)
    t=perf_counter()
    story.verify_snapshot(MODEL)
    tok=tokenizer()
    plan=json.loads((HERE/"manifest.json").read_text())
    require(json.loads(json.dumps(build(tok)))==plan,"Changed input")
    log("verified",ms=elapsed(t),versions=versions)
    t=perf_counter()
    import mlx.core as mx
    from mlx_lm.models.cache import KVCache,make_prompt_cache
    from mlx_lm.utils import load_model
    require(mx.metal.is_available() and mx.default_device()==mx.gpu,"Metal unavailable")
    demo.KVCache=KVCache
    demo.mx=mx
    mx.random.seed(251226)
    log("backend",ms=elapsed(t),device=str(mx.default_device()))
    t=perf_counter()
    model,cfg=load_model(MODEL)
    model.eval()
    mx.synchronize()
    require(cfg["eos_token_id"]==story.STOP and cfg["model_type"]=="qwen3","Model mismatch")
    log("load",ms=elapsed(t))
    pilot(plan["docs"])
    log("complete",peak=mx.get_peak_memory(),copies=copies)


if __name__=="__main__":
    copies=0
    io_ms=0
    with (BASE/".pilot/overnight.lock").open("a") as lock, (HERE/sys.argv[1]).open("x") as fp:
        def log(event,**row):
            global io_ms
            t=perf_counter()
            fp.write(json.dumps(dict(event=event,wall_ms=elapsed(start),io_ms=io_ms,**row),
                                allow_nan=False)+"\n")
            fp.flush()
            io_ms+=elapsed(t)
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            main()
        except BaseException as err:
            log("error",type=type(err).__name__,message=str(err))
            raise
