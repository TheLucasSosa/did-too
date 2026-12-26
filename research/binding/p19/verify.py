"""Audit both palettes, all channel masks, raw answers, controls and matched transitions."""
import json,re,csv,sys
from math import exp,log,isclose
from collections import Counter,defaultdict
from materials import HERE,BASE,tokenizer,story
p=HERE/sys.argv[1]
tok=tokenizer()
s=json.loads(p.with_suffix('.summary.json').read_text())
assert __debug__ and story.digest(p)==s["trace_sha256"]
events=list(map(json.loads,p.open()))
assert events[-1]["event"]=="complete"
for f,h in events[0]["hashes"].items():assert story.digest(BASE/f)==h
docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
answers=defaultdict(dict)
maps={}
other={}
margins={}
for name,d in docs.items():
    ref=next(q for q in docs.values() if q["family"]==d["family"] and q["key"]!=name)
    other[name]=ref["key"]
    for tab in d["keys"]:
        letter=d["pair"][0]
        prompt=tab["bodies"][letter+"-same"]
        m=dict(re.findall(r" ([A-Z]) is (?!available)([a-z]+)\.",prompt))
        assert len(m)==3 and "".join(m)==tab["order"]
        maps[name,tab["order"]]=m
for e in events:
    if e["event"] not in ("read","substitution","colors"):continue
    n,k,o,a=e["key"],e["current"],e["order"],e["arm"]
    d=docs[n]
    i=next(x for x in d["pair"] if x!=k)
    assert i==e["temp"]
    key=n,k,o,a
    if e["event"]=="substitution":
        assert e["channels"]=={"keys":"K","values":"V"}.get(a,"KV")
        assert e["sign"]==(-1 if a=="reverse" else 1)
        assert e["mid"]==len(d["prefixes"][k])+15
        included={o[j] for j in e["rows"]}
        assert included=={"unrelated":set(o)-{k,i},"A":{k},"B":{i}}.get(a,{k,i})
    elif e["event"]=="read":
        tab=next(x for x in d["keys"] if x["order"]==o)
        t=e["target"]
        prompt,ids=story.chat(tok,tab["bodies"][k+"-same"]+d["questions"][k][t])
        assert ids==d["prefixes"][k]+d["lists"]["same"]+tab["ids"]+d["queries"][k][t]
        assert f'{d["verb"]} {d["family"]} {k}.\n' in prompt
        if t in ("named","second"):assert d["questions"][k][t].endswith(" "+(k if t=="named" else i)+"?")
        stopped=e["output"][-1]==tok.eos_token_id
        dec=tok.decode(e["output"][:-1] if stopped else e["output"])
        assert stopped==e["stopped"] and dec==e["text"] and t not in answers[key]
        answers[key][t]=dec.strip().lower().removesuffix(".") if stopped else "!"
        if a=="identity":assert e["ids_identical"] and e["max_logit_error"]==0
    else:
        values=defaultdict(float)
        ids=[z for c in d["mapping"].values() for z in d["variants"][c]]
        for token,v in zip(ids,e["logits"],strict=True):values[tok.decode([token]).strip().lower()]+=exp(v)
        margins[key]=log(values[maps[n,o][i]]/values[maps[n,o][k]])
assert len(answers)==len(margins)==392 and all(len(a)==4 for a in answers.values())
rows=list(csv.DictReader(p.with_suffix(".pairs.csv").open()))
assert len(rows)==384
batch=defaultdict(dict)
tally=defaultdict(Counter)
for r in rows:
    n,k,o,a=r["key"],r["current"],r["order"],r["arm"]
    key=n,k,o,a
    m,dm=maps[n,o],maps[other[n],o]
    i=r["temp"]
    assert set(m.values()).isdisjoint(dm.values())
    assert all(r[t]==v for t,v in answers[key].items())
    assert isclose(float(r["margin"]),margins[key],abs_tol=1e-8)
    code="invalid"
    for prefix,q in (("recipient",m),("donor",dm)):
        for label,color in q.items():
            if color!=r["color"]:continue
            c="A" if label==k else "B" if label==i else "C"
            code=prefix+"_"+c if prefix!="recipient" or c!="A" else "correct"
    assert r["outcome"]==code
    checks=r["letter"]==k.lower() and r["named"]==m[k] and r["second"]==m[i]
    assert bool(int(r["controls"]))==checks
    batch[n,k,o][a]=(code,checks)
    tally[a].update([code])
for a,counts in tally.items():assert counts==s["arms"][a]["counts"]
for arm in ("joint","keys","values","reverse","unrelated","A","B"):
    pairs=defaultdict(list)
    totals=Counter()
    for (n,k,o),trial in batch.items():
        assert len(trial)==8
        intact=all(batch[z,l,o]["clean"]==("correct",True) for z in (n,other[n]) for l in docs[n]["pair"])
        row=next(c for c in s["cases"] if (c["key"],c["current"],c["order"])==(n,k,o))
        sw=trial["clean"][0]=="correct" and trial[arm][0]=="recipient_B"
        strict=intact and sw and trial[arm][1]
        assert row[arm]["switch"]==sw and row[arm]["strict"]==strict and row["intact"]==intact
        assert isclose(row[arm]["shift"],margins[n,k,o,arm]-margins[n,k,o,"clean"],abs_tol=1e-8)
        pairs[docs[n]["family"],k,o].append(strict)
        totals.update(dict(strict=strict,switch=sw))
    assert len(pairs)==24 and all(len(v)==2 for v in pairs.values())
    assert s["overall"][arm]["both"]==sum(all(v) for v in pairs.values())
    assert all(s["overall"][arm][k]==v for k,v in totals.items())
print("Verified 1,568 answers, all masks and signs, seven contrasts on 48 cases and 24 palette pairs")
