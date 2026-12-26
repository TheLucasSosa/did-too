"""Offline P33 audit. Reconstruct the intervention, answers and statistics from token IDs."""
from time import perf_counter
start=perf_counter()
from collections import Counter,defaultdict
from pathlib import Path
import hashlib,os,sys,json,csv
from itertools import product
import re

os.environ["HF_HUB_OFFLINE"]="1"
from transformers import AutoTokenizer
here=Path(__file__).resolve().parent
root=here.parents[1]
fields=("id_first","city_first","id","city","current","a","b")
arms=("dense","stale","repair")
def ensure(x,info):
    if not x:
        raise ValueError(info)

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def read_fields(text,q,m,ended):
    raw=text.strip(" \t\r\n").removesuffix(".").strip(" \t")
    words=[w.strip(" \t") for w in raw.split("|")]
    if not ended or not all(re.fullmatch("[A-Za-z]+",w) for w in words):
        return (None,None)
    if q in fields[:2]:
        if len(words)!=2:
            return None,None
        label,city=words if q==fields[0] else words[::-1]
    elif len(words)!=1:
        return None,None
    elif q=="id":
        label,city=words[0],None
    else:
        label,city=None,words[0]
    if label and label.upper() not in m or city and city.title() not in m.values():
        return None,None
    return label and label.upper(),city and city.title()

def audit(path,partial):
    raw=path.read_text().splitlines()
    rows=[json.loads(x) for x in raw if x.endswith("}")] if partial else [json.loads(x) for x in raw]
    cfg=rows[0]
    ensure((cfg["event"],cfg["seed"],cfg["cap"],cfg["mode"])==("start",251226,16,"greedy"),"Freeze")
    for f,h in cfg["hashes"].items():
        ensure(sha(root/f)==h,f)
    tok=AutoTokenizer.from_pretrained(root/".pilot/qwen",local_files_only=True,trust_remote_code=False)
    ensure(tok.eos_token_id==cfg["stop"]==151645,"Stop ID")
    enc=lambda s: tok.encode(s,add_special_tokens=False)
    plan=json.loads((here/"manifest.json").read_text())
    docs={d["key"]:d for d in plan["docs"]}
    truth={}
    for key,d in docs.items():
        now,a,b=d["letters"]
        before=d["common"]+d["edits"][now]+d["avail"]
        require_text=tok.decode(before)
        ensure(require_text.splitlines()[3].endswith(" "+now+"."),"selector")
        for old in (a,b):
            hist=d["common"]+d["edits"][old]+d["avail"]
            ensure([i for i,(x,y) in enumerate(zip(hist,before,strict=True)) if x!=y]==[len(d["common"])],"Edit")
        listing="".join(l.split()[1] for l in tok.decode(d["avail"]).splitlines())
        ensure(listing==d["listing"] and sorted(listing)==sorted([now,a,b]),"Availability")
        for r,p in enumerate(d["palettes"]):
            m={}
            for row in tok.decode(p["board"]).splitlines():
                noun,k,goes,to,city=row.split()
                ensure((noun.lower(),goes,to)==(d["family"],"goes","to") and city.endswith("."),"Record")
                m[k]=city[:-1]
            ensure(m==p["mapping"] and len(set(m.values()))==3,"Board")
            ensure(all(c not in require_text for c in m.values()),"Future value")
            truth[key,r]=m
            for q in fields:
                ensure(enc(p["prompts"][q])==before+p["board"]+d["queries"][q],"Prompt IDs")
        ensure(all(len({truth[key,r][k] for r in range(3)})==3 for k in (now,a,b)),"Rotation")
    D={}
    groups=defaultdict(Counter)
    count=Counter()
    calls=fresh=out=0
    blocks=identity=0
    mask=set()
    pending=[]
    req=[]
    for z in rows:
        e=z["event"]
        count[e]+=1
        if e=="attempt":
            pending.append(z)
        if e=="mask":
            mask.add((z["offset"],z["n"]))
        if e=="begin":
            key=z["key"]
            ensure(key==plan["docs"][blocks]["key"],"Schedule")
            d=docs[key]
            now,a,b=d["letters"]
            n=len(d["common"])
            setup={"prefix":(0,d["common"])}
            for k in (a,b):
                setup["old-"+k]=(n,d["edits"][k]+d["avail"])
            sched=[]
        if e in ("check","answer","prefill"):
            start_event=pending.pop()
            ensure(start_event["kind"]==("request" if e=="answer" else e),"Attempt")
            for f in ("key","r","arm","old","q","i","mode","name"):
                if f in start_event:
                    ensure(start_event[f]==z[f],("Trace pairing",f))
        if e=="prefill":
            off=z["offset"]
            seq=z["ids"]
            ensure((off,len(seq)) in mask,"Mask")
            if z["name"]=="edit":
                req.append((True,off,seq))
            else:
                ensure(setup.pop(z["name"])==(off,seq),"History")
            fresh+=len(seq)
            calls+=1
        if e=="reuse":
            req.append((False,z["lo"],z["hi"]-z["lo"]))
        if e=="end":
            ensure(not req and not setup and sched==d["schedule"] and key==z["key"],"Incomplete block")
            blocks+=1
        if e not in ("check","answer"):
            continue
        ids=z["output"]
        ensure(len(ids)==len(z["token_ms"])==z["calls"],"Steps")
        ended=ids[-1]==151645
        ensure(0<len(ids)<=16 and (ended or len(ids)==16) and 151645 not in ids[:-1],"Stop")
        text=tok.decode(ids[:-1] if ended else ids)
        ensure(ended==z["stopped"] and text==z["text"],("Decoded",text))
        if "ids_identical" in z:
            ensure(z["ids_identical"] and z["max_logit_error"]==0,"No-op")
            identity+=1
        calls+=len(ids)
        fresh+=z["input_count"]
        out+=len(ids)
        if e=="check":
            continue
        old,r,arm,q=[z[f] for f in ("old","r","arm","q")]
        sched.append([r,arm,q,old])
        ensure(key==z["key"] and sched[-1]==d["schedule"][len(sched)-1],"Case")
        whole=enc(d["palettes"][r]["prompts"][q])
        used=n
        for actual,begin,tokens in req:
            ensure(used==begin,"Offset")
            if actual:
                ensure(tokens==whole[used:used+len(tokens)],"Fresh tokens")
            used+=len(tokens) if actual else tokens
        ensure(used+z["input_count"]==len(whole) and (used,z["input_count"]) in mask,"Read")
        require_parts=[[flag,len(v) if flag else v] for flag,_,v in req]+[[True,z["input_count"]]]
        ensure(require_parts==z["parts"],"Segment plan")
        req=[]
        flags=sum(([f]*size for f,size in z["parts"]),[])
        intended=[True]*2
        for k in d["listing"]:
            intended.extend([arm=="dense" or arm=="repair" and k in (now,old)]*5)
        intended+=[True]*(len(whole)-n-17)
        ensure(flags==intended and sum(flags)==z["fresh"],"Row mask")
        ensure(z["serial"]==len(ids)+sum(f for f,num in z["parts"][:-1]),"Calls")
        m=truth[key,r]
        label,city=read_fields(text,q,m,ended)
        ensure((label,city)==(z["label"],z["city"]),"Parsing")
        derived=f"{label} | {m[label]}" if q=="id" and label else None
        ensure(z["result"]==derived,"Software path")
        prefix=[]
        if q=="id_first" and label:
            pre=text.split("|")[0]+"|"
            prefix=next((ids[:j] for j in range(1,len(ids)) if tok.decode(ids[:j])==pre),[])
        ensure(prefix==z["prefix_ids"],"Prefix")
        ok=False
        if not label and not city:
            category="malformed" if ended else "cap"
        elif q=="id":
            ok=label==now
            category="correct" if ok else "wrong_id"
        elif q in fields[3:]:
            ok=city==m[{"city":now,"current":now,"a":a,"b":b}[q]]
            category="correct" if ok else "wrong_city"
        else:
            ok=label==now and city==m[now]
            category=("correct" if ok else "correct_id_wrong_city" if label==now else
                      "consistent_wrong" if m[label]==city else "other_mismatch")
        ix=(key,r,old,arm,q)
        ensure(ix not in D,"Duplicate")
        groups[arm,q][category]+=1
        D[ix]=(ok,label,city,prefix,ids)
    print("Verified",blocks,"blocks and",len(D),"answers")
    if partial:
        return
    ensure(rows[-1]["event"]=="complete" and not pending and blocks==8 and len(D)==1008,"Census")
    ensure(count["check"]==12 and identity==180,"Sanity and repeats")
    summary=json.loads(path.with_suffix(".summary.json").read_text())
    failures=0
    for row in summary["checks"]:
        arm,q=row["arm"],row["q"]
        c=groups[arm,q]
        ensure(c.total()==48 and c==Counter(row["counts"]),"Categories")
        passed=c["cap"]+c["malformed"]<3 and ((arm!="dense" and q in ("city","id_first","city_first")) or c["correct"]>=41)
        ensure(row["passed"]==passed,"Threshold")
        failures+=not passed
    with path.with_suffix(".pairs.csv").open() as fp:
        pairs={(p["key"],int(p["r"]),p["arm"],p["q"]):p for p in csv.DictReader(fp)}
    ensure(len(pairs)==288,"Pairs")
    hits=Counter()
    for (key,r,arm,q),p in pairs.items():
        now,a,b=docs[key]["letters"]
        m=truth[key,r]
        clean=all(D[key,r,k,"dense",f][0] for k,f in product((a,b),fields))
        controls=all(D[key,r,k,arm,f][0] for k,f in product((a,b),("id","a","b","current")))
        for f in fields:
            ensure(D[key,r,a,"dense",f][-1]==D[key,r,b,"dense",f][-1],"Dense repeat")
        def selected(k):
            ok,label,city,prefix,_=D[key,r,k,arm,"id" if q=="lookup" else q]
            candidate=(m.get(label) if q=="lookup" else city if q=="city" or label==now else None)
            return ok,candidate,prefix
        ra,x,px=selected(a)
        rb,y,py=selected(b)
        strict=clean and controls and (x,y)==(m[a],m[b]) and (q!="id_first" or bool(px and px==py))
        for f,v in dict(strict=strict,right_a=ra,right_b=rb,clean=clean,direct=controls,
                        predicted=(x,y)==(m[a],m[b]),reverse=(x,y)==(m[b],m[a])).items():
            ensure(str(v)==p[f],(key,r,arm,q,f))
        hits[arm,q,docs[key]["family"]]+=int(strict)
    for z in summary["stats"]:
        ensure(all(hits[z["arm"],z["q"],f]==n for f,n in z["by_family"].items()),"Family counts")
    passed=sum(hits["stale","id_first",f]>0 for f in {d["family"] for d in docs.values()})
    decision="inconclusive" if failures else "advance" if passed>=3 else "stop"
    ensure(decision==summary["decision"],"Decision")
    print("Gates, 288 paired outcomes and decision agree",decision)
    print("Fresh input IDs",fresh,"generated IDs",out,"serial calls",calls,"peak",rows[-1]["peak"])
    print("Trace SHA-256",sha(path))
    print("Offline seconds",round(perf_counter()-start,4))

if __name__=="__main__":
    audit(here/sys.argv[1],"--partial" in sys.argv)
