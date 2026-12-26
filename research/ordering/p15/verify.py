"""Independent audit. Decode every output and printed row, then recount the paired differences."""
import csv
import json
from collections import Counter,defaultdict
from math import isclose, exp, log
import re
import sys
from materials import HERE,BASE,story,tokenizer

p=HERE/sys.argv[1]
s=json.loads(p.with_suffix(".summary.json").read_text())
assert __debug__ and s["trace_sha256"]==story.digest(p)
tok=tokenizer()
events=list(map(json.loads,p.read_text().splitlines()))
assert events[-1]["event"]=="complete"
for f,h in events[0]["hashes"].items():assert story.digest(BASE/f)==h
docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
records={}
effects={}
for e in events:
    if e["event"]=="isolation":
        start=len(docs[e["key"]]["prefixes"][e["current"]])
        assert e["offsets"]==[start,start+25,start+50]
    if e["event"]!="read":continue
    d=docs[e["key"]]
    k,i,a,t=e["current"],e["temp"],e["arm"],e["target"]
    key=next(x for x in d["keys"] if x["order"]==e["order"])
    listing=e["listing"]
    assert listing==("other" if a.startswith("other") else "same")
    question=d["questions"][k][t]
    prompt,ids=story.chat(tok,key["bodies"][k+"-"+listing]+question)
    assert ids==d["prefixes"][k]+d["lists"][listing]+key["ids"]+d["queries"][k][t]
    assert f'{d["verb"]} {d["family"]} {k}.\n' in prompt
    if t=="named":assert question.endswith(" "+k+"?")
    palette=dict(re.findall(r" ([A-Z]) is (?!available)([a-z]+)\.",prompt))
    order="".join(palette)
    available=re.findall(r" ([A-Z]) is available\.",prompt)
    assert len(order)==5 and palette==d["mapping"] and order==e["order"]
    assert set(available)==set(order) if listing=="same" else set(available).isdisjoint(order)
    seq=e["output"]
    stopped=seq[-1]==tok.eos_token_id
    text=tok.decode(seq[:-1] if stopped else seq)
    assert text==e["text"] and stopped==e["stopped"]
    sig=e["key"],k,order,a,t
    assert sig not in records
    records[sig]=text.strip().lower().removesuffix(".") if stopped else "!"
    effects[e["key"],k,order]=palette
assert len(records)==2460 and len(effects)==160
assert all(e["ids_identical"] and e["max_logit_error"]==0 for e in events if e["event"]=="check" or "ids_identical" in e)
margins={}
for e in events:
    if e["event"]!="colors": continue
    d=docs[e["key"]]
    lx=e["logits"]
    scores={}
    for letter,v in d["mapping"].items():
        for form in (v,v.title()," "+v," "+v.title()):
            idx=tok.encode(form,add_special_tokens=False)
            assert len(idx)==1
            scores[idx[0]]=lx[len(scores)]
    assert len(scores)==len(lx)==20
    def mass(letter):
        v=d["mapping"][letter]
        return sum(exp(x) for token,x in scores.items() if tok.decode([token]).lower().strip()==v)
    sig=e["key"],e["current"],e["order"],e["arm"]
    assert sig not in margins
    margins[sig]=log(mass(e["temp"])/mass(e["current"]))
assert len(margins)==820
rows=list(csv.DictReader(p.with_suffix(".pairs.csv").open()))
assert len(rows)==800
recount=defaultdict(Counter)
hits={}
for r in rows:
    name,k,order,arm=r["key"],r["current"],r["order"],r["arm"]
    d=docs[name]
    i=next(x for x in d["pair"] if x!=k)
    sig=(name,k,order)
    m=effects[sig]
    assert r["temp"]==i and r["temporary"]==m[i] and r["expected"]==m[k]
    assert order[int(r["temp_pos"])-1]==i and order[int(r["current_pos"])-1]==k
    assert re.findall(r" ([A-Z]) is available\.",tok.decode(d["lists"]["same"]))[int(r["list_pos"])-1]==i
    get=lambda target:records[(*sig,arm,target)]
    letter,color,named=(get(x) for x in ("letter","color","named"))
    assert (letter,color,named)==(r["letter"],r["color"],r["named"])
    clean="other_clean" if arm.startswith("other") else "clean"
    stable=all(records[name,j,order,clean,t]==(j.lower() if t=="letter" else m[j]) for j in (i,k) for t in ("letter","color","named"))
    hit=color==m[i]
    strict=hit and stable and letter==k.lower() and named==m[k]
    flags=dict(hit=hit,strict=strict,visible=color==m[k],letter_ok=letter==k.lower(),named_ok=named==m[k],
                outside=color not in m.values(),invalid_named=named not in m.values(),invalid_letter=letter.upper() not in m,
                in_set=sum([letter.upper() in m,color in m.values(),named in m.values()]))
    for metric,flag in flags.items():assert int(r[metric])==flag
    assert isclose(float(r["margin"]),margins[(*sig,arm)],abs_tol=1e-8)
    hits[(*sig,arm,"margin")]=margins[(*sig,arm)]
    recount[arm].update(flags)
    recount[arm]["n"]+=1
    for t,v in (("hit",hit),("strict",strict)):hits[(*sig,arm,t)]=int(v)
assert s["overall"]["arms"]=={a:dict(c) for a,c in recount.items()}
for which in ("temp","current"):
    for form in ("hit","strict","margin"):
        delta=defaultdict(list)
        for name,d in docs.items():
            for k in d["pair"]:
                i=next(x for x in d["pair"] if x!=k)
                fixed,moved=(k,i) if which=="temp" else (i,k)
                for pos in (2,4):
                    layouts=[o for n,c,o in effects if (n,c)==(name,k) and o[pos-1]==fixed]
                    assert len(layouts)==2
                    middle=next(o for o in layouts if o[2]==moved)
                    outer=next(o for o in layouts if o[0 if pos==2 else 4]==moved)
                    assert sum(l!=r for l,r in zip(middle,outer,strict=True))==2
                    for o in (outer,middle):assert abs(o.index(fixed)-o.index(moved))==1
                    val=lambda key:hits[name,k,key,"table",form]-hits[name,k,key,"question",form]
                    for level in ("overall",d["family"],str(pos)):
                        delta[level].append(val(middle)-val(outer))
        assert len(delta["overall"])==40
        for level,v in delta.items():
            target=s["families"].get(level,s["overall"])["move_"+which+"_pos"][level if level in ("2","4") else "pooled"]
            assert target["n"]==len(v) and isclose(target[form]["net"],sum(v),abs_tol=1e-8)
            if form!="margin":
                assert target[form]["gains"]==sum(x>0 for x in v) and target[form]["losses"]==sum(x<0 for x in v)
print("Verified 2,460 outputs, 800 arm records, 40 primary pairs and 40 reversed pairs including color margins")
