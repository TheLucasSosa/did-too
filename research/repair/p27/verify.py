"""Audit requested replay policy at each row and rescore from raw tokens."""
import csv,re,sys,json
from collections import Counter,defaultdict
from materials import HERE,BASE,story,tokenizer
p=HERE/sys.argv[1]
s=json.loads(p.with_suffix('.summary.json').read_text())
assert __debug__ and story.digest(p)==s["trace_sha256"]
events=list(map(json.loads,p.open()))
for name,h in events[0]["hashes"].items():assert story.digest(BASE/name)==h
assert events[-1]["event"]=="complete"
tok=tokenizer()
docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
words=defaultdict(dict)
palettes={}
positions=defaultdict(list)
picks={}
for e in events:
    if e["event"]=="select" or e["event"]=="reuse" or (e["event"]=="prefill" and e["kind"]=="replay"):
        n,k,i,a=e["key"],e["current"],e["temp"],e["arm"]
        d=docs[n]
        order=re.findall(r" ([A-Z]) is available\.",tok.decode(d["lists"]["same"]))
        assert "".join(order)==d["order"]
        lookup={k:"A",i:"B"}
        lookup.update(zip((x for x in order if x not in lookup),"CDE",strict=True))
        selected=[j for j,x in enumerate(order) if a in ("all","whole") or lookup[x] in a]
        if e["event"]=="select":
            assert e["selected"]==selected and e["roles"]=="".join(lookup[x] for x in order)
            assert (n,k,a) not in picks
            picks[n,k,a]=selected
            continue
        ix=e["j"]
        assert (ix in selected)==(e["event"]=="prefill")
        if a=="whole":
            assert ix==0 and e["role"]=="whole" and e["n"]==25
        else:
            assert e["role"]==lookup[order[ix]] and e["n"]==5
        assert e.get("offset",e.get("start"))==len(d["prefixes"][k])+ix*5
        positions[n,k,a].extend(range(ix,ix+e["n"]//5))
    if e["event"]!="read":continue
    n,k,i,o,arm,t=e["key"],e["current"],e["temp"],e["order"],e["arm"],e["target"]
    d=docs[n]
    tab=next(a for a in d["keys"] if a["order"]==o)
    prompt,ids=story.chat(tok,tab["bodies"][k+"-same"]+d["questions"][k][t])
    assert ids==d["prefixes"][k]+d["lists"]["same"]+tab["ids"]+d["queries"][k][t]
    assert f'{d["verb"]} {d["family"]} {k}.\n' in prompt
    assert i==next(x for x in d["pair"] if x!=k)
    if t in ("named","second"):assert d["questions"][k][t].endswith(" "+(k if t=="named" else i)+"?")
    m=dict(re.findall(r" ([A-Z]) is (?!available)([a-z]+)\.",prompt))
    assert "".join(m)==o and m==d["mapping"]
    palettes[n]=m
    ids=e["output"]
    stopped=ids[-1]==tok.eos_token_id
    text=tok.decode(ids[:-1] if stopped else ids)
    assert text==e["text"] and e["stopped"]==stopped
    if arm=="identity":assert e["ids_identical"] and e["max_logit_error"]==0
    assert t not in words[n,k,o,arm]
    words[n,k,o,arm][t]=text.strip().lower().removesuffix(".") if stopped else "!"
assert len(positions)==len(picks)==312 and all(v==[0,1,2,3,4] for v in positions.values())
assert len(words)==648 and all(len(v)==4 for v in words.values())
rows=list(csv.DictReader(p.with_suffix(".pairs.csv").open()))
assert len(rows)==624
counts=defaultdict(Counter)
paired=defaultdict(dict)
for r in rows:
    n,k,o,arm,i=r["key"],r["current"],r["order"],r["arm"],r["temp"]
    assert r["pos"]=="".join(str(x+1) for x in picks[n[:-1]+"0",k,arm])
    q=words[n,k,o,arm]
    assert all(q[t]==r[t] for t in q)
    m=palettes[n]
    def controls(q,a,b):return q["letter"]==a.lower() and q["named"]==m[a] and q["second"]==m[b]
    def intact(a,b):
        clean=words[n,a,o,"all"]
        return controls(clean,a,b) and clean["color"]==m[a]
    old=q["color"]==m[i]
    real=q["color"]==m[k]
    valid=controls(q,k,i)
    strict=valid and old and intact(k,i) and intact(i,k)
    assert r["strict"]==str(int(strict))
    counts[arm].update(dict(real=real,old=old,controls=valid,strict=strict))
    paired[n,k,o][arm]=dict(old=int(old),strict=int(strict),real=int(real))
for a,c in counts.items():assert all(s["overall"]["arms"][a][f]==v for f,v in c.items())
for pair,table in s["overall"]["paired"].items():
    a,b=pair.split("-")
    for f,c in table.items():assert c==Counter(str(d[a][f])+str(d[b][f]) for d in paired.values())
assert len(paired)==48 and all(len(c)==13 for c in paired.values())
from math import isclose
gap=sum(3*c["AB"]["real"]-sum(c[x]["real"] for x in ("CD","CE","DE")) for c in paired.values())
assert isclose(gap/144,s["overall"]["avg_gap"])
for arm in counts:
    for ref in ("whole","all"):
        assert sum(words[n,k,o,arm]==words[n,k,o,ref] for n,k,o in paired)==s["overall"]["arms"][arm]["same_"+ref]
print("Verified 2,592 answers, 312 schedules, 1,560 row decisions and all paired color comparisons")
