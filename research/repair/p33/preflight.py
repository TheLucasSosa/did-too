"""Offline generator, replay plan and scoring tests. No model loaded."""
from materials import *
from parse import parse,software
from score import score
from run import schedule

t=tokenizer()
plan=json.loads((HERE/"manifest.json").read_text())
require(plan==build(t),"Material drift")
docs={d["key"]:d for d in plan["docs"]}
examples=[]
for key,d in docs.items():
    now,a,b=d["letters"]
    for r,arm,q,k in d["schedule"]:
        p=d["palettes"][r]
        m=p["mapping"]
        parts=schedule(d,k,arm,p["board"]+d["queries"][q])
        require(d["common"]+sum((v for _,v in parts),[])==t.encode(p["prompts"][q],add_special_tokens=False),"Prompt")
        flags=sum(([f]*len(v) for f,v in parts),[])
        require(flags[2:17]==[arm=="dense" or arm=="repair" and x in (k,now)
                              for x in d["listing"] for j in range(5)],"Plan")
        city=m[k if arm=="stale" else now]
        text=dict(id=now,city=m[now],current=m[now],a=m[a],b=m[b],
                  id_first=now+" | "+city,city_first=city+" | "+now)[q]
        label,c=parse(text,True,q,m)
        examples.append(dict(key=key,r=r,old=k,arm=arm,q=q,text=text,stopped=True,
                             label=label,city=c,result=software(label,m) if q=="id" else None,
                             prefix_ids=[1,2] if q=="id_first" else []))
s,pairs=score(docs,examples)
require(s["decision"]=="advance" and len(pairs)==288,"Positive control")
for e in examples:
    if e["arm"]=="stale" and e["q"]=="id_first":
        e.update(prefix_ids=[])
require(score(docs,examples)[0]["decision"]=="stop","No ID boundary")
for e in examples:
    if e["q"]=="b":
        e.update(stopped=False,city=None)
require(score(docs,examples)[0]["decision"]=="inconclusive","Gate failure")
for bad in ("letter | city",now+" | "+m[now]+" more",now+" "+m[now],""):
    require(parse(bad,True,"id_first",m)==(None,None),"Overpermissive")
print("Passed all 1008 schedules and positive, missing-prefix, truncation, format controls")
