"""Offline P12. A complete run is one JSONL, never overwritten."""
from time import perf_counter
start=perf_counter()
import datetime as dt
import fcntl
import importlib.metadata
import json
import platform
import sys
from materials import FIELDS,HERE, BASE, MODEL, story, require, build, tokenizer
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


def answer(cache,ids,meta,gold,ref=None):
    log("attempt",kind="read",**meta)
    row,logits=demo.generate(model,tok,ids,cache)
    t=perf_counter()
    row.update(story.score(row["text"],row["stopped"],gold.lower()))
    ok=ref is None or demo.same(ref,row,logits)
    log("read",**meta,**row,score_ms=elapsed(t))
    require(ok,"No-op drift")
    return row,logits

def evaluate(d,cache,k,i,arm,ref=None):
    meta=dict(key=d["key"],visible=k,donor=i,arm=arm)
    check=fork(cache)
    result={}
    for target in FIELDS:
        question=d["prompts"][k]["tails"][target]["ids"]
        gold=k if target=="letter" else d["mapping"][k]
        result[target]=answer(fork(cache),question,dict(**meta,target=target),gold,None if ref is None else ref[target])
    t=perf_counter()
    require(check[0].offset==cache[0].offset and compare(cache,check,0,cache[0].offset),"Leak")
    log("immutable",**meta,ms=elapsed(t))
    return result

def run_item(d):
    key=d["key"]
    labels=d["labels"]
    past,full,baseline,outputs={},{},{},{}
    for k,v in d["prompts"].items():
        meta=dict(key=key,visible=k,donor=k)
        end=len(v["prefix"])
        mid=end+len(d["first"])
        hist=prefill(v["prefix"],dict(**meta,kind="prefix"))
        hist=prefill(d["first"],dict(**meta,kind="availability"),hist)
        original=fork(hist)
        r,_=answer(hist,v["ack"],dict(**meta,arm="first",target="ack"),"ok")
        seq=r["output"][:-1] if r["stopped"] else r["output"]
        if not r["stopped"]:hist=prefill([seq[-1]],dict(**meta,kind="last"),hist)
        outputs[k]=r["output"]
        replay=prefill(v["ack"],dict(**meta,kind="ack"),original)
        for index,token in enumerate(seq):
            replay=prefill([token],dict(**meta,kind="replay",index=index,token=token),replay)
        t=perf_counter()
        length=hist[0].offset
        require(length==replay[0].offset==mid+len(v["ack"])+len(seq) and compare(hist,replay,0,length),"Replay")
        history=v["prefix"]+d["first"]+v["ack"]+seq
        for field,tail in v["tails"].items():
            transcript=history+d["new"]+tail["ids"]
            require(tok.decode(transcript)==v["initial"]+r["text"]+tail["text"],"History")
            require(tok.encode(tok.decode(transcript),add_special_tokens=False)==transcript,"Turn alignment")
        log("history",**meta,ms=elapsed(t),ids=history,stopped=r["stopped"])
        past[k]=hist
        full[k]=prefill(d["new"],dict(**meta,kind="clean_new"),fork(hist))
        baseline[k]=evaluate(d,full[k],k,k,"clean")
    require(all(c[0].offset==length for c in past.values()),"Incompatible acknowledgment length")
    size=length+len(d["new"])
    for k in labels:
        for i in labels:
            spans={"identity":[end,length]} if i==k else {"all":[end,length],"list":[end,mid],"rest":[mid,length]}
            for mode,span in spans.items():
                meta=dict(key=key,visible=k,donor=i,arm=mode)
                old=fork(past[k],past[i],span)
                encoded=prefill(d["new"],dict(**meta,kind="new_turn"),fork(old))
                final=fork(encoded,full[k],[end,length])
                reset=fork(final,full[k],[length,size])
                t=perf_counter()
                require(compare(past[k],past[i],0,end-2) and (i==k)==bool(compare(past[k],past[i],end-2,end-1)),"Choice")
                require(compare(old,past[k],0,end) and compare(old,past[i],*span),"Edit")
                require(compare(encoded,old,0,length) and compare(final,past[k],0,length) and compare(final,encoded,length,size),"Boundary")
                require(compare(reset,full[k],0,size),"Reset")
                changed=not compare(final,full[k],length,size)
                if k==i:require(not changed,"Identity")
                log("isolation",**meta,match=outputs[k]==outputs[i],changed=changed,
                    span=span,offsets=[end,mid,length,size],ms=elapsed(t))
                evaluate(d,final,k,i,mode,baseline[k] if k==i else None)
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
    files.append(HERE.parent/"auditlib.py")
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
