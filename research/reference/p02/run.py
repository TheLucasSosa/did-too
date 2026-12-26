"""Offline P02. A complete run is one JSONL, never overwritten."""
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


def branch(doc, condition, donor, current, ref=None):
    rows=[]
    for who,name in enumerate(doc["names"]):
        meta=dict(key=doc["key"],condition=condition,donor=donor,person=who)
        log("attempt",kind="read",**meta)
        local=fork(current)
        row,scores=demo.generate(model,tok,doc["queries"][name]["ids"],local)
        t=perf_counter()
        row.update(story.score(row["text"],row["stopped"],doc["gold"]))
        row["scores"]={v:scores[i].item() for v,i in doc["colors"].items()}
        row["argmax"]=scores.max().item()
        ok=True if ref is None else demo.same(ref[who],row,scores)
        require(all(c.offset==len(doc["prefix"])+len(doc["legend"]) for c in current),
                "Shared cache mutated")
        log("read",**meta,**row,score_ms=elapsed(t))
        if condition in ("identity","reset"):
            require(ok,"No-op mismatch")
        rows.append((row,scores))
    return rows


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

    for offset in range(0,len(docs),6):
        group=docs[offset:offset+6]
        prefixes={}
        for doc in group:
            if doc["label"] not in prefixes:
                prefixes[doc["label"]]=prefill(doc["prefix"],dict(key=doc["key"],kind="prefix"))
        # Verify all control constructions for each wording before testing it.
        baselines={}
        for doc in group:
            src=prefixes[doc["label"]]
            key=doc["key"]
            clean=prefill(doc["legend"],dict(key=key,kind="clean"),fork(src))
            ref=branch(doc,"clean",None,clean)
            identity=prefill(doc["legend"],dict(key=key,kind="identity"),
                             fork(src,src,doc["spans"]["phrase"]))
            require(compare(clean,identity,0,clean[0].offset),"Identity cache mismatch")
            branch(doc,"identity",None,identity,ref)
            baselines[key]=clean,ref
        for doc in group:
            clean,ref=baselines[doc["key"]]
            src=prefixes[doc["label"]]
            key=doc["key"]
            end=len(doc["prefix"])
            size=end+len(doc["legend"])
            spans=doc["spans"]
            for d,alt in enumerate(doc["donors"]):
                donor=prefixes[alt]
                require(compare(src,donor,0,spans["source"][0]),"Causal prefix changed")
                for condition,part,repair in (
                        ("stale","tail",None),("fresh_phrase","tail","phrase"),
                        ("fresh_neutral","tail","neutral"),("both","phrase",None),
                        ("source","source",None)):
                    lo,hi=spans[part]
                    meta=dict(key=key,donor=alt,part=condition)
                    swap=fork(src,donor,[lo,hi])
                    if repair is not None:
                        a,b=spans[repair]
                        swap=fork(swap,src,[a,b])
                        require(compare(swap,src,a,b) and compare(swap,donor,lo,a)
                                and compare(swap,donor,b,hi),"Oracle mismatch")
                    else:
                        require(compare(swap,donor,lo,hi),"Incomplete swap")
                    require(compare(swap,src,0,lo) and (hi==end or compare(swap,src,hi,end))
                            and not compare(src,swap,lo,hi),"Prefix mismatch")
                    influenced=prefill(doc["legend"],dict(kind="influenced",**meta),fork(swap))
                    t=perf_counter()
                    require(compare(influenced,swap,0,end),"Prefix mutation")
                    log("influence",**meta,changed=not compare(clean,influenced,end,size),ms=elapsed(t))
                    branch(doc,condition,alt,influenced)
                    if condition=="stale" and d==0:
                        reset=fork(influenced,clean,[lo,size])
                        require(compare(reset,clean,0,size),"Reset mismatch")
                        branch(doc,"reset",alt,reset,ref)
                    if condition=="source":
                        restored=fork(clean,influenced,[end,size])
                        read=fork(clean,influenced,[lo,hi])
                        t=perf_counter()
                        require(compare(restored,src,0,end) and compare(restored,influenced,end,size)
                                and compare(read,clean,end,size) and compare(read,swap,0,end),
                                "Source phase isolation failed")
                        log("restore",**meta,exact=True,ms=elapsed(t))
                        branch(doc,"source_write",alt,restored)
                        branch(doc,"source_read",alt,read)
        log("block",family=doc["family"],form=doc["form"],copies=copies,peak=mx.get_peak_memory())
        print(doc["family"],doc["form"],"complete",round(elapsed(start)/1000,1),"s",flush=True)


def main():
    global mx,make_prompt_cache,model,tok
    files=[HERE/p for p in ("materials.py","manifest.json","run.py","summarize.py")]
    files += [BASE/"did-too"/p for p in ("demo.py","story.py","snapshot.json","requirements.txt")]
    files += [HERE.parent/"p01"/p for p in ("materials.py","manifest.json","attempt-02.jsonl","summarize.py")]
    files += [HERE.parent/"audit.py"]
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
