"""Offline P04. A complete run is one JSONL, never overwritten."""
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


def answer(doc,q,cache,ids,meta,turn,forced=None,ref=None):
    log("attempt",kind="read",turn=turn,forced=forced,**meta)
    row,scores=demo.generate(model,tok,ids,cache)
    t=perf_counter()
    row.update(story.score(row["text"],row["stopped"],q["gold"].lower()))
    row["scores"]={v:scores[k].item() for v,k in doc["answers"].items()}
    row["argmax"]=scores.max().item()
    ok=True if ref is None else demo.same(ref,row,scores)
    log("read",turn=turn,forced=forced,attr=q["attr"],**meta,**row,score_ms=elapsed(t))
    require(ok,"Forced no-op drift")
    return row,scores

def replay(base,seq,meta,label):
    c=fork(base)
    for j,token in enumerate(seq):
        c=prefill([token],dict(kind="replay",label=label,index=j,token=token,**meta),c)
    return c

def branch(doc,condition,current):
    original=fork(current)
    for i,q in enumerate(doc["queries"]):
        next_q=doc["queries"][i^1]
        meta=dict(key=doc["key"],condition=condition,person=q["person"],first=q["attr"])
        local=fork(current)
        first,_=answer(doc,q,local,q["ids"],meta,1)
        expected=q["expected"][condition]
        require(all(first[k]==v for k,v in expected.items()),"P03 first answer or scores changed")
        question=prefill(q["ids"],dict(kind="question",**meta),fork(current))
        actual=first["output"][:-1]
        replayed=replay(question,actual,meta,"natural")
        t=perf_counter()
        require(local[0].offset==replayed[0].offset and compare(local,replayed,0,local[0].offset),
                "Replay differs")
        log("replay_check",**meta,exact=True,ms=elapsed(t))
        second=answer(doc,next_q,local,q["follow"],meta,2)
        if condition!="clean":
            for k in doc["ordered"]:
                seq=q["canonical"][k]
                history=replay(question,seq,meta,k)
                match=seq==actual
                if match:
                    require(compare(history,replayed,0,history[0].offset),"Forced same history mismatch")
                answer(doc,next_q,history,q["follow"],meta,2,k,second if match else None)
    t=perf_counter()
    require(compare(original,current,0,current[0].offset) and
            current[0].offset==len(doc["prefix"])+len(doc["legend"]),"Shared prefix changed")
    log("immutable",key=doc["key"],condition=condition,ms=elapsed(t))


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

    for offset in range(0,len(docs),3):
        group=docs[offset:offset+3]
        prefixes={d["label"]:prefill(d["prefix"],dict(key=d["key"],kind="prefix")) for d in group}
        for doc in group:
            key=doc["key"]
            src=prefixes[doc["label"]]
            donor=prefixes[doc["alternate"]]
            end=len(doc["prefix"])
            size=end+len(doc["legend"])
            lo,hi=doc["span"]
            require(compare(src,donor,0,lo),"Pre-source changed")
            clean=prefill(doc["legend"],dict(key=key,kind="clean"),fork(src))
            identity=prefill(doc["legend"],dict(key=key,kind="identity"),fork(src,src,[lo,hi]))
            require(compare(clean,identity,0,size),"Identity")
            swap=fork(src,donor,[lo,hi])
            influenced=prefill(doc["legend"],dict(key=key,kind="influenced"),fork(swap))
            write=fork(clean,influenced,[end,size])
            read=fork(clean,influenced,[lo,hi])
            reset=fork(write,clean,[end,size])
            t=perf_counter()
            require(compare(swap,donor,lo,hi) and not compare(swap,src,lo,hi)
                    and compare(swap,src,0,lo) and compare(swap,src,hi,end)
                    and compare(influenced,swap,0,end),"Bad source intervention")
            require(compare(write,src,0,end) and compare(write,influenced,end,size)
                    and compare(read,swap,0,end) and compare(read,clean,end,size)
                    and compare(clean,reset,0,size),"Phase pairing")
            log("restore",key=key,exact=True,changed=not compare(clean,write,end,size),ms=elapsed(t))
            for arm,state in (("clean",clean),("write",write),("read",read)):
                branch(doc,arm,state)
        log("block",family=doc["family"],form=doc["form"],copies=copies,peak=mx.get_peak_memory())
        print(doc["family"],doc["form"],"complete",round(elapsed(start)/1000,1),"s",flush=True)


def main():
    global mx,make_prompt_cache,model,tok
    files=[HERE/p for p in ("materials.py","manifest.json","run.py","summarize.py")]
    files += [BASE/"did-too"/p for p in ("demo.py","story.py","snapshot.json","requirements.txt")]
    files.append(HERE.parent/"p01"/"manifest.json")
    files.extend(HERE.parent/"p03"/name for name in ("materials.py","manifest.json","attempt-01.jsonl"))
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
