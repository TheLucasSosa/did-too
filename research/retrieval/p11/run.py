"""Offline P11. A complete run is one JSONL, never overwritten."""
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

def evaluate(d,cache,selection,arm,ref=None):
    key=d["key"]
    current=selection["letter"]
    check=fork(cache)
    outputs={}
    fields=list(FIELDS)
    if selection["donor"]!=current:
        fields+=["named_color"]
    for field in fields:
        query=d["prompts"][current][field]
        attr=field.removeprefix("named_")
        orig=d["mapping"][attr][current]
        meta=dict(key=key,arm=arm,selection=selection,target=field)
        outputs[field]=answer(fork(cache),query["ids"],meta,orig,None if ref is None else ref[field])
    t=perf_counter()
    require(cache[0].offset==check[0].offset and compare(cache,check,0,check[0].offset),"Question leak")
    log("immutable",key=key,arm=arm,selection=selection,ms=elapsed(t))
    return outputs

def run_item(d):
    key=d["key"]
    labels=d["labels"]
    end=len(d["prefixes"][labels[0]])
    mid=end+len(d["first"])
    size=mid+len(d["second"])
    span=[end-2,end-1]
    src={}
    first={}
    full={}
    baseline={}
    for k in labels:
        src[k]=prefill(d["prefixes"][k],dict(key=key,kind="prefix",label=k))
        first[k]=prefill(d["first"],dict(key=key,kind="first",label=k),fork(src[k]))
        full[k]=prefill(d["second"],dict(key=key,kind="second",label=k),fork(first[k]))
        require(compare(full[k],src[k],0,end) and compare(full[k],first[k],end,mid),"Mutation")
        baseline[k]=evaluate(d,full[k],dict(donor=k,letter=k),"clean")
    for k in labels:
        for i in labels:
            same=i==k
            selection=dict(donor=i,letter=k)
            exposed=fork(src[k],src[i],span)
            marked=prefill(d["first"],dict(key=key,kind="availability",selection=selection),exposed)
            restored=fork(marked,first[k],span)
            mixed=prefill(d["second"],dict(key=key,kind="color",selection=selection),fork(restored))
            t=perf_counter()
            require(compare(src[i],src[k],0,end-2) and bool(compare(src[i],src[k],*span))==same,"Prefix")
            require(compare(marked,src[i],0,end-1) and compare(marked,src[k],end-1,end),"Exposure")
            require(compare(restored,src[k],0,end) and compare(restored,marked,end,mid),"Restore")
            require(compare(mixed,restored,0,mid),"Changed while reading table")
            early_changed=not compare(mixed,full[k],end,mid)
            table_changed=not compare(mixed,full[k],mid,size)
            require(early_changed==table_changed== (not same),"State change check")
            log("prefix_check",key=key,selection=selection,early_changed=early_changed,
                table_changed=table_changed,ms=elapsed(t))
            table=fork(mixed,full[k],[end,mid])
            question=fork(full[k],mixed,[end,mid])
            recovery=fork(table,full[k],[mid,size])
            t=perf_counter()
            require(compare(recovery,full[k],0,size),"Failed restoration")
            require(compare(table,full[k],0,mid) and compare(table,mixed,mid,size),"Table isolation")
            require(compare(question,full[k],0,end) and compare(question,mixed,end,mid)
                    and compare(question,full[k],mid,size),"Question isolation")
            require(compare(mixed,src[k],0,end),"Source error")
            log("isolation",key=key,selection=selection,exact=True,ms=elapsed(t),offsets=[end,mid,size])
            if same:
                evaluate(d,table,selection,"identity",baseline[k])
            else:
                for arm,view in (("both",mixed),("table",table),("question",question)):
                    evaluate(d,view,selection,arm)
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
