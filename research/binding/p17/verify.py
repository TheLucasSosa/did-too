"""Independently reconstruct the choices and all eight subset responses from token IDs."""
import json,re,sys,csv,math
from collections import defaultdict,Counter
from materials import HERE,BASE,tokenizer,story

p=HERE/sys.argv[1]
tok=tokenizer()
summary=json.loads(p.with_suffix('.summary.json').read_text())
assert __debug__ and summary["trace_sha256"]==story.digest(p)
events=list(map(json.loads,p.open()))
assert events[-1]["event"]=="complete"
for f,h in events[0]["hashes"].items():assert story.digest(BASE/f)==h
docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
data=defaultdict(dict)
margins={}
truth={}
for e in events:
    if e["event"] not in ("read","isolation","colors"):continue
    name,k,order=e["key"],e["current"],e["order"]
    d=docs[name]
    i=next(x for x in d["pair"] if x!=k)
    z=next(x for x in order if x not in (k,i))
    assert e["temp"]==i and e["spare"]==z
    key=name,k,order
    table=next(u for u in d["keys"] if u["order"]==order)
    if e["event"]=="isolation":
        n=len(d["prefixes"][k])
        assert e["offsets"]==[n,n+15,n+30]
        for role,x in zip("ABC",(k,i,z)):
            lo,hi=e["bounds"][role]
            assert (hi-lo)==5 and lo==n+15+order.index(x)*5
            assert tok.decode(table["ids"][lo-n-15:hi-n-15]).startswith(d["family"].title()+" "+x+" is ")
        continue
    arm=e["arm"]
    if e["event"]=="colors":
        logits=e["logits"]
        assert len(logits)==12
        def logmass(x):
            ids=[u for c in d["mapping"].values() for u in d["variants"][c]]
            return math.log(sum(math.exp(v) for q,v in zip(ids,logits,strict=True)
                                if tok.decode([q]).lower().strip()==d["mapping"][x]))
        margins[key,arm]=logmass(i)-logmass(k)
        continue
    t=e["target"]
    prompt,ids=story.chat(tok,table["bodies"][k+"-same"]+d["questions"][k][t])
    assert ids==d["prefixes"][k]+d["lists"]["same"]+table["ids"]+d["queries"][k][t]
    assert f'{d["verb"]} {d["family"]} {k}.\n' in prompt
    if t in ("named","second"):assert d["questions"][k][t].endswith(" "+(k if t=="named" else i)+"?")
    mapping=dict(re.findall(r" ([A-Z]) is (?!available)([a-z]+)\.",prompt))
    assert "".join(mapping)==order and d["mapping"]==mapping
    assert set(re.findall(r" ([A-Z]) is available\.",prompt))==set(order)
    truth[key]=k.lower(),mapping[k],mapping[i],mapping[z]
    stopped=e["output"][-1]==tok.eos_token_id
    dec=tok.decode(e["output"][:-1] if stopped else e["output"])
    assert dec==e["text"] and stopped==e["stopped"]
    if arm=="identity":assert e["max_logit_error"]==0 and e["ids_identical"]
    assert (arm,t) not in data[key]
    data[key][arm,t]=dec.strip().lower().removesuffix(".") if stopped else "!"
assert len(data)==48 and sum(map(len,data.values()))==1760
rows={(r["key"],r["current"],r["order"],r["arm"]):r for r in csv.DictReader(p.with_suffix(".pairs.csv").open())}
assert len(rows)==432
count=defaultdict(Counter)
paired=Counter()
def control(key,arm):
    k,x,y,z=truth[key]
    return [data[key][arm,t] for t in ("letter","named","second")]==[k,x,y]
def perfect(key):return control(key,"clean") and data[key]["clean","color"]==truth[key][1]
for (n,a,o),ans in data.items():
    key=n,a,o
    k,x,y,z=truth[key]
    alt=next(w for w in docs[n]["pair"] if w!=a)
    intact=perfect(key) and perfect((n,alt,o))
    labels={}
    for arm in ("clean","A","B","C","AB","AC","BC","ABC","question"):
        r=rows[n,a,o,arm]
        assert all(ans[arm,t]==r[t] for t in ("letter","color","named","second"))
        assert math.isclose(margins[key,arm],float(r["margin"]),abs_tol=1e-8)
        col=ans[arm,"color"]
        counts=dict(old=col==y,real=col==x,spare_ok=col==z,other=col not in (x,y,z),
            letter_ok=r["letter"]==k,named_ok=r["named"]==x,second_ok=r["second"]==y,
            valid=int(r["letter"].upper() in o)+sum(r[t] in (x,y,z) for t in ("color","named","second")),
            strict=intact and control(key,arm) and col==y)
        assert all(int(r[t])==v for t,v in counts.items())
        count[arm].update(counts)
        labels[arm]=col if control(key,arm) else "!"
    flip=intact and labels["ABC"]==y
    joint=flip and labels["AB"]==y and [labels[t] for t in "ABC"]==[x]*3
    exact=joint and labels["AC"]==labels["BC"]==x
    paired.update(dict(joint=joint,exclusive=exact,full_flip=flip,clean_ok=intact))
    rec=next(r for r in summary["cases"] if (r["key"],r["current"],r["order"])==key)
    assert rec["joint"]==joint and rec["exclusive"]==exact and rec["full_flip"]==flip
    assert math.isclose(rec["interaction"],margins[key,"AB"]+margins[key,"clean"]-margins[key,"A"]-margins[key,"B"],abs_tol=1e-8)
assert all(summary["overall"][k]==v for k,v in paired.items())
for arm,counter in count.items():assert all(summary["arms"][arm][k]==v for k,v in counter.items())
print("Verified 1,760 responses and 48 complete paired interventions including all subset scores")
