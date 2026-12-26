"""Recount P32 without the scorer or a model. Read only the frozen inputs and run outputs."""
from pathlib import Path
import csv
from collections import Counter, defaultdict
import hashlib
from itertools import product
import json
import os
import sys
from time import perf_counter

start=perf_counter()
os.environ["HF_HUB_OFFLINE"]="1"
from transformers import AutoTokenizer
root=Path(__file__).resolve().parents[2]
here=Path(__file__).resolve().parent

def check(condition,detail):
    if not condition:
        raise ValueError(str(detail))

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def verify_trace(path,partial=False):
    data=[json.loads(l) for l in path.read_text().splitlines() if l.endswith("}")]
    check(data[0]["event"]=="start" and data[0]["split"]=="development","start")
    for file,h in data[0]["hashes"].items():
        check(sha(root/file)==h,file)
    plan=json.loads((here/"manifest.json").read_text())
    docs={d["key"]:d for d in plan["docs"]}
    tok=AutoTokenizer.from_pretrained(root/".pilot/qwen",local_files_only=True,trust_remote_code=False)
    check(tok.eos_token_id==151645,"EOS")
    def enc(s):
        return tok.encode(s,add_special_tokens=False)
    arms=("dense","clean","early","late","both","reuse")
    groups=("shared","disjoint")
    fields=("id","current","a","b","chosen")
    gold={}
    for key,d in docs.items():
        n=d["family"].title()
        current,a,b=d["keys"]
        # Decode and independently derive the answer key from the printed rows.
        keys0=list(d["keys"])
        pre=d["common"]+d["edits"][current]+d["unrelated"]+d["target"]
        before=tok.decode(pre)
        check(before.splitlines()[3].endswith(f" {current}."),(key,"chosen"))
        check(before.count(" is available.")==6,(key,"list"))
        for k in (a,b):
            old=d["common"]+d["edits"][k]+d["unrelated"]+d["target"]
            check(len(old)==len(pre) and sum(x!=y for x,y in zip(pre,old))==1,"selector edit")
        palettes=defaultdict(set)
        for r,p in enumerate(d["palettes"]):
            table={}
            for row in tok.decode(p["table"]).splitlines():
                noun,k,is_word,color=row.split()
                check(noun==n and is_word=="is" and color.endswith("."),"table format")
                table[k]=color[:-1]
                palettes[k].add(color[:-1])
            check(set(table)==set(keys0) and len(set(table.values()))==3 and table==p["mapping"],"table")
            check(all(c not in before.casefold().split() for c in table.values()),"early value")
            truth=dict(id=current.casefold(),chosen=table[current],current=table[current],a=table[a],b=table[b])
            gold[key,r]=truth
            for q in fields:
                check(p["gold"][q].casefold()==truth[q],(key,r,q,"gold"))
                check(enc(p["prompts"][q])==pre+p["table"]+d["queries"][q],(key,r,q,"tokens"))
        check(all(len(x)==3 for x in palettes.values()),"palette coverage")
    events=Counter()
    answers={}
    outputs={}
    counts=defaultdict(Counter)
    calls=generated=inputs=0
    identity=0
    done=0
    slot=None
    pending=None
    seen=[]
    masks=set()
    for row in data:
        e=row["event"]
        events[e]+=1
        if e=="attempt":
            check(pending is None,"nested attempt")
            pending=row
        elif e in ("answer","prefill","check","negative"):
            check(pending is not None and pending["kind"]==e,"unmatched attempt")
            for f in ("name","key","old","r","arm","q","mode","i"):
                if f in pending:
                    check(pending[f]==row[f],(f,pending,row))
            pending=None
        if e=="begin":
            slot=row["key"]
            d=docs[slot]
            seen=[]
            check(slot==plan["docs"][done]["key"],"block order")
            current,a,b=d["keys"]
            offset=len(d["common"])
            expected={"prefix":(0,d["common"]),"corrected":(offset,d["edits"][current]),
                      "clean-unrelated":(offset+2,d["unrelated"]),"clean-target":(offset+17,d["target"])}
            if done==0:
                for name in ("reverse-new","reverse-old"):
                    expected[name]=(offset+2,d["target"]+d["unrelated"])
            for k in (a,b):
                expected["prior-"+k]=(offset,d["edits"][k])
                expected["prior-unrelated-"+k]=(offset+2,d["unrelated"])
                expected["prior-target-"+k]=(offset+17,d["target"])
                expected["recomputed-"+k]=(offset+17,d["target"])
        if e=="mask":
            masks.add((row["offset"],row["n"]))
        if e=="prefill":
            check(expected.pop(row["name"])==(row["offset"],row["ids"]),"prefill sequence")
            check((row["offset"],len(row["ids"])) in masks,"mask")
            calls+=1
            inputs+=len(row["ids"])
        if e=="provenance":
            check(row["span"]==[offset+2,offset+17] and row["limit"]==offset+32,"span")
        if e=="isolation":
            v=row["differences"]
            check(not any(v["early"][:2]) and not v["late"][2] and not any(v["clean"]),"outside rows")
            check(not any(x[0] for x in v.values()),"prefix")
        if e=="end":
            check(not expected and slot==row["key"] and seen==d["schedule"],(slot,"schedule"))
            done+=1
        if e not in ("answer","check","negative"):
            continue
        ids=row["output"]
        stopped=ids[-1]==151645
        check(151645 not in ids[:-1] and (stopped or len(ids)==8) and len(ids)<=8,"stop")
        check(row["calls"]==len(ids)==len(row["token_ms"]),"step count")
        check(row["first_ms"]==row["token_ms"][0] and row["completion_ms"]==row["token_ms"][-1],"timing")
        check(stopped==row["stopped"],"stopped")
        text=tok.decode(ids[:-1] if stopped else ids,skip_special_tokens=False)
        check(text==row["text"],("decode",ids,text,row["text"]))
        calls+=row["calls"]
        generated+=len(ids)
        inputs+=row["input_count"]
        if "ids_identical" in row:
            check(row["ids_identical"] and row["max_logit_error"]==0,"identity")
            identity+=1
        if e!="answer":
            continue
        arm,k,q,r=(row[f] for f in ("arm","old","q","r"))
        check(slot==row["key"] and k in (a,b),"identity")
        seen.append([r,arm,q,k])
        check(seen[-1]==d["schedule"][len(seen)-1],(slot,"schedule",len(seen)))
        base=offset if arm=="dense" else offset+32
        check(row["input_count"]+base==len(enc(d["palettes"][r]["prompts"][q])),"input length")
        check((base,row["input_count"]) in masks,"answer mask")
        norm=text.strip().casefold().removesuffix(".")
        ok=stopped and norm==gold[slot,r][q]
        check(row["correct"]==ok and row["capped"]!=stopped and
              row["well_formed"]==(stopped and norm.isalpha()),"score")
        ix=(slot,r,arm,k,q)
        check(ix not in answers,"duplicate")
        answers[ix]=norm if stopped else ""
        outputs[ix]=ids
        c=counts[arm,d["overlap"],q]
        c["n"]+=1
        c["valid"]+=stopped and norm in (list(d["keys"].lower()) if q=="id" else d["palettes"][r]["mapping"].values())
        c["correct"]+=ok
        c["former"]+=q=="chosen" and stopped and norm==d["palettes"][r]["mapping"][k]
        c["cap"]+=not stopped
        c["malformed"]+=not (stopped and norm.isalpha())
    print("Checked",done,"whole blocks and",len(answers),"answer records")
    if partial:
        return
    check(pending is None and data[-1]["event"]=="complete" and done==16,"incomplete")
    check(events["negative"]==3 and events["check"]==12 and events["provenance"]==32 and
          events["isolation"]==16 and events["answer"]==2880 and events["prefill"]==194,"census")
    check(identity==495,"12 checks, 3 negative and 480 baseline comparisons")
    summary=json.loads(path.with_suffix(".summary.json").read_text())
    for f,x in (("output_ids",generated),("calls",calls),("fresh_input",inputs)):
        check(x==summary["cost"][f],f)
    check(len(summary["checks"])==60,"gate count")
    failures=0
    for c in summary["checks"]:
        arm,g,q=[c[f] for f in ("arm","overlap","q")]
        v=counts[arm,g,q]
        check(v["n"]==48 and all(v[f]==c[f] for f in v),"gate tally")
        passed=v["valid"]>=46 and (v["correct"]>=41 or (q=="chosen" and arm not in ("clean","dense")))
        check(passed==c["passed"],"gate")
        failures+=not passed
    check(failures==len(summary["failures"]),"quality decision")
    with path.with_suffix(".pairs.csv").open() as fp:
        raw=list(csv.DictReader(fp))
    pairs={(x["key"],int(x["palette"]),x["arm"]):x for x in raw}
    check(len(pairs)==len(raw)==288,"pair census")
    strict=Counter()
    both_baselines=Counter()
    for key,d in docs.items():
        _,a,b=d["keys"]
        for r in range(3):
            def right(z,k,q):
                return answers[key,r,z,k,q]==gold[key,r][q]
            ref_ok=all(right(z,k,q) for z,k,q in product(("clean","dense"),(a,b),fields))
            for k,q in product((a,b),fields):
                for z in ("clean","dense"):
                    check(outputs[key,r,z,a,q]==outputs[key,r,z,b,q],"history-independent baseline")
                both_baselines["exact"]+=outputs[key,r,"dense",k,q]==outputs[key,r,"clean",k,q]
                both_baselines["normalized"]+=answers[key,r,"dense",k,q]==answers[key,r,"clean",k,q]
            for z in arms:
                direct=all(right(z,k,q) for k,q in product((a,b),fields[:-1]))
                x,y=[answers[key,r,z,k,"chosen"] for k in (a,b)]
                matched=x==gold[key,r]["a"] and y==gold[key,r]["b"]
                reverse=x==gold[key,r]["b"] and y==gold[key,r]["a"]
                hit=ref_ok and direct and matched
                rec=pairs[key,r,z]
                check((x,y)==(rec["actual_a"],rec["actual_b"]),"pair values")
                check([rec[f] for f in ("clean","direct","predicted","reverse","strict")]==
                      list(map(str,[ref_ok,direct,matched,reverse,hit])),"pair score")
                strict[z,d["family"],d["overlap"]]+=int(hit)
    families=sorted({d["family"] for d in docs.values()})
    for z,g in product(arms,groups):
        observed={f:strict[z,f,g] for f in families}
        check(observed==summary["results"][z][g]["family"],"family breakdown")
    ds=[strict["early",f,"shared"]-strict["early",f,"disjoint"] for f in families]
    decision="inconclusive" if failures else "advance" if sum(ds)>0 and sum(x>0 for x in ds)>=3 else "stop"
    check(decision==summary["decision"],"decision")
    print("All gates and paired outcomes agree.",decision,"Family differences in counts",ds)
    print("Segmented vs dense across 480 answers",dict(both_baselines))
    print("Calls",calls,"fresh input",inputs,"generated",generated)
    print("Trace SHA-256",sha(path))
    print("Offline seconds",round(perf_counter()-start,4))

if __name__=="__main__":
    verify_trace(here/sys.argv[1],"--partial" in sys.argv[2:])
