"""Two histories per corrected sequence. Launch once with an unused attempt file."""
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

def reverse_check(d,now,prior):
    # Target first, unrelated second. Inject old entries only after the target
    # has already been computed, then restore those entries before the table.
    pos=now[0].offset+15
    new=prefill("reverse-new",d["target"]+d["unrelated"],fork(now))
    old=prefill("reverse-old",d["target"]+d["unrelated"],fork(prior))
    span=[pos,pos+15]
    changed=fork(new,"reverse-change",old,span)
    restored=fork(changed,"reverse-restore",new,span)
    require(identical(changed,new,0,pos) and identical(new,restored,0,pos+15),"Reverse bounds")
    require(not identical(new,changed,pos,pos+15),"Reverse intervention ineffective")
    same=fork(new,"identity",new,span)
    ids=d["palettes"][0]["table"]+d["queries"]["chosen"]
    prompt=tok.decode(d["common"]+d["edits"][d["keys"][0]]+d["target"]+d["unrelated"]+ids)
    require(tok.encode(prompt,add_special_tokens=False)[-len(ids):]==ids,"Reverse seam")
    for mode,base in (("reverse",new),("restored",restored),("identity",same)):
        log("attempt",kind="negative",mode=mode)
        row,scores=demo.generate(model,tok,ids,fork(base))
        if mode=="reverse":
            ref=row,scores
        ok=demo.same(ref,row,scores)
        log("negative",mode=mode,prompt=prompt,**row)
        require(ok,"Reverse order or identity drift")

def block(d,index):
    block_start=perf_counter()
    key=d["key"]
    now,a,b=d["keys"]
    log("begin",key=key)
    common=prefill("prefix",d["common"])
    current=prefill("corrected",d["edits"][now],fork(common))
    clean_d=prefill("clean-unrelated",d["unrelated"],fork(current))
    clean=prefill("clean-target",d["target"],fork(clean_d))
    lo=current[0].offset
    mid=lo+15
    end=mid+15
    span=[lo,mid]
    states={}
    for k in (a,b):
        previous=prefill("prior-"+k,d["edits"][k],fork(common))
        if index==0 and k==a:
            reverse_check(d,current,previous)
        old_d=prefill("prior-unrelated-"+k,d["unrelated"],fork(previous))
        old=prefill("prior-target-"+k,d["target"],fork(old_d))
        mixed=fork(clean_d,"before-"+k,old_d,span)
        refreshed=prefill("recomputed-"+k,d["target"],mixed)
        arms={"dense":common,"clean":clean,"both":refreshed,
              "early":fork(refreshed,"restore-"+k,clean,span),
              "late":fork(clean,"late-"+k,old,span),
              "reuse":fork(clean,"old-lists-"+k,old,[lo,end])}
        t=perf_counter()
        for arm,src_d,src_t in (("early",clean,refreshed),("late",old,clean),
                                ("both",old,refreshed),("reuse",old,old)):
            require(identical(arms[arm],current,0,lo) and identical(arms[arm],src_d,lo,mid)
                    and identical(arms[arm],src_t,mid,end), "Unexpected provenance")
        require(identical(arms["early"],clean,0,mid), "Stale row left in primary arm")
        log("provenance",old=k,span=span,limit=end,ms=elapsed(t))
        states[k]=arms
    t=perf_counter()
    diffs={}
    for arm in ("early","late","both","reuse","clean"):
        x,y=states[a][arm],states[b][arm]
        diffs[arm]=[not identical(x,y,l,h) for l,h in ((0,lo),(lo,mid),(mid,end))]
    require(all(not v[0] for v in diffs.values()) and not diffs["early"][1]
            and not diffs["late"][2] and not any(diffs["clean"]), "History leaked")
    log("isolation",key=key,differences=diffs,ms=elapsed(t))
    references={}
    for r,arm,q,k in d["schedule"]:
        tag=dict(key=key,old=k,r=r,arm=arm,q=q)
        log("attempt",kind="answer",**tag)
        t=perf_counter()
        p=d["palettes"][r]
        ids=p["table"]+d["queries"][q]
        if arm=="dense":
            ids=d["edits"][now]+d["unrelated"]+d["target"]+ids
        base=states[k][arm]
        select=elapsed(t)
        live=fork(base)
        checkmask(live,len(ids))
        before=elapsed(t)
        row,scores=demo.generate(model,tok,ids,live)
        after=elapsed(t)
        tt=perf_counter()
        require(all(c.offset==base[0].offset+len(ids)+row["calls"]-1 for c in live), "Answer offsets")
        row.update(story.score(row["text"],row["stopped"],p["gold"][q].lower()))
        ok=True
        if arm in ("dense","clean"):
            idx=(r,arm,q)
            if idx in references:
                ok=demo.same(references.pop(idx),row,scores)
            else:
                references[idx]=(row,scores)
        score=elapsed(tt)
        log("answer",**tag,**row,score_ms=score,select_ms=select,setup_ms=before,
            first_total_ms=before+row["first_ms"],end_total_ms=before+row["completion_ms"],
            answer_ms=after)
        require(ok,"Identical clean read drift")
    require(not references, "Unmatched baselines")
    require(identical(states[a]["early"],states[b]["early"],0,mid),"Cached prefix changed")
    log("end",key=key,ms=elapsed(block_start),peak=mx.get_peak_memory())
    print(index+1,key,round(elapsed(start)/1000,1),flush=True)

def main():
    global mx,make_prompt_cache,model,tok
    files=[HERE/f for f in ("manifest.json","materials.py","run.py","score.py")]
    files += [PROJECT/f for f in ("story.py","demo.py","snapshot.json","requirements.txt")]
    hashes={str(p.relative_to(ROOT)):story.digest(p) for p in files}
    log("start",utc=dt.datetime.now(dt.UTC).isoformat(),os=platform.platform(),
        python=platform.python_version(),hashes=hashes,snapshot=story.SNAPSHOT,seed=SEED,
        cap=story.CAP,stop=story.STOP,mode="greedy",split="development")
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
    log("verified",ms=elapsed(t),versions=versions)
    t=perf_counter()
    import mlx.core as mx
    from mlx_lm.models.cache import KVCache,make_prompt_cache
    from mlx_lm.utils import load_model
    require(mx.metal.is_available() and mx.default_device()==mx.gpu,"Metal unavailable")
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
