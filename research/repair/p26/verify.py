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
for e in events:
    if e["event"]=="reuse" or (e["event"]=="prefill" and e["kind"]=="replay"):
        k,i=e["current"],e["temp"]
        d=docs[e["key"]]
        ix=e["j"]
        letter=re.findall(r" ([A-Z]) is available\.",tok.decode(d["lists"]["same"]))[ix]
        role="A" if letter==k else "B" if letter==i else "C"
        assert role==e["role"] and (role in e["arm"])==(e["event"]=="prefill")
        assert e["n"]==5 and e.get("offset",e.get("start"))==len(d["prefixes"][k])+ix*5
        positions[e["key"],k,e["arm"]].append(ix)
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
assert len(positions)==64 and all(v==[0,1,2] for v in positions.values())
assert len(words)==400 and all(len(v)==4 for v in words.values())
rows=list(csv.DictReader(p.with_suffix(".pairs.csv").open()))
assert len(rows)==384
counts=defaultdict(Counter)
paired=defaultdict(dict)
for r in rows:
    n,k,o,arm,i=r["key"],r["current"],r["order"],r["arm"],r["temp"]
    q=words[n,k,o,arm]
    assert all(q[t]==r[t] for t in q)
    m=palettes[n]
    def controls(q,a,b):return q["letter"]==a.lower() and q["named"]==m[a] and q["second"]==m[b]
    def intact(a,b):
        clean=words[n,a,o,"ABC"]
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
print("Verified 1,600 answers, 192 append or replay decisions and all matched budget comparisons")
