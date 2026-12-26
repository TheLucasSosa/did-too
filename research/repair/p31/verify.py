"""Reconstruct all requests and paired timings, checking each operation against the text."""
import csv,re,sys,json
from collections import Counter,defaultdict
from statistics import median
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
time=defaultdict(list)
raw={}
palettes={}
prior=HERE.parent/"p28"
original={d["key"]:d for d in json.loads((prior/"manifest.json").read_text())["docs"]}
older={(e["key"],e["current"],e["arm"],e["target"]):e["output"] for e in map(json.loads,(prior/"attempt-01.jsonl").open()) if e["event"]=="read" and not e["rep"]}
matches=Counter()
for e in events:
    if e["event"]=="select":
        n,k,i,arm,t,r=[e[x] for x in ("key","current","temp","arm","target","rep")]
        uid=(n,k,i,arm,t,r)
        d=docs[n]
        tab=d["keys"][0]
        prompt,ids=story.chat(tok,tab["bodies"][k+"-same"]+d["questions"][k][t])
        assert ids==d["prefixes"][k]+d["lists"]["same"]+tab["ids"]+d["queries"][k][t]
        assert f'{d["verb"]} {d["family"]} {k}.\n' in prompt
        assert i==next(x for x in d["pair"] if x!=k)
        if t in ("named","second"):assert d["questions"][k][t].endswith(" "+(k if t=="named" else i)+"?")
        m=dict(re.findall(r" ([A-Z]) is (?!available)([a-z]+)\.",prompt))
        assert "".join(m)==tab["order"] and m==d["mapping"]
        palettes[n]=m
        letters=re.findall(r" ([A-Z]) is available\.",prompt)
        z=n[:-4]+n[-1]
        y=original[z]
        for name in ("prefixes","queries","questions","mapping","pair"):assert y[name]==d[name]
        assert y["keys"][0]["ids"]==tab["ids"]
        assert y["lists"]["same" if d["cell"][1]=="S" else "other"][1::5]==d["lists"]["same"][1::5]
        nouns=re.findall(r"([A-Z][a-z]+) [A-Z] is available\.",prompt)
        assert nouns==[d["list_noun"].title()]*5 and (nouns[0].lower()==d["family"])==(d["cell"][0]=="S")
        assert len(letters)==5 and (set(letters)==set(d["order"]))==(d["cell"][1]=="S")
        if d["cell"]=="SS":assert y["lists"]["same"]==d["lists"]["same"]
        expected=[True,True]
        for letter in letters:expected+=[arm=="dense" or (arm=="both" and letter in (k,i))]*5
        expected+=[True]*(len(tab["ids"])+len(d["queries"][k][t]))
        plan=e["plan"]
        assert [f for f,size in plan for _ in range(size)]==expected
        assert all(x[0]!=y[0] for x,y in zip(plan,plan[1:]))
        pos=len(d["prefixes"][k])-2
        observed=[]
    if e["event"]=="reuse" or (e["event"]=="prefill" and e["kind"]=="replay"):
        assert tuple(e[x] for x in ("key","current","temp","arm","target","rep"))==uid
        assert pos==e.get("offset",e.get("start"))
        observed.append([e["event"]=="prefill",e["n"]])
        pos+=e["n"]
    if e["event"]=="read":
        observed.append([True,e["input_count"]])
        assert observed==plan and pos+e["input_count"]==len(ids)
        output=e["output"]
        stopped=output[-1]==tok.eos_token_id
        text=tok.decode(output[:-1] if stopped else output)
        assert text==e["text"] and stopped==e["stopped"]
        if r:
            assert e["ids_identical"] and not e["max_logit_error"] and raw[n,k,arm,t]==output
        else:
            assert t not in words[n,k,arm]
            words[n,k,arm][t]=text.strip().lower().removesuffix(".") if stopped else "!"
            raw[n,k,arm,t]=output
            if d["cell"]=="SS":matches[arm]+=output==older[z,k,arm,t]
        read=e
    if e["event"]=="request":
        for row in (e,read):assert tuple(row[x] for x in ("key","current","temp","arm","target","rep"))==uid
        assert e["first_ms"]==e["pre_ms"]+read["token_ms"][0] and e["end_ms"]==e["pre_ms"]+read["token_ms"][-1]
        assert e["end_ms"]<=e["decoded_ms"]<=e["checked_ms"]
        assert e["calls"]==sum(x[0] for x in plan)-1+len(output) and e["fresh"]==sum(expected)
        if t=="color" and not r:time[n,k,arm].append(e)
assert len(words)==384 and all(len(v)==4 for v in words.values())
rows=list(csv.DictReader(p.with_suffix(".pairs.csv").open()))
assert len(rows)==384 and len(time)==384
counts=defaultdict(Counter)
paired=defaultdict(dict)
for row in rows:
    n,k,arm,i=[row[x] for x in ("key","current","arm","temp")]
    q=words[n,k,arm]
    assert all(q[t]==row[t] for t in q)
    m=palettes[n]
    def controls(q,a,b):return q["letter"]==a.lower() and q["named"]==m[a] and q["second"]==m[b]
    def intact(a,b):
        clean=words[n,a,"dense"]
        return controls(clean,a,b) and clean["color"]==m[a]
    old=q["color"]==m[i]
    strict=controls(q,k,i) and old and intact(k,i) and intact(i,k)
    assert row["strict"]==str(int(strict))
    counts[arm].update(dict(real=q["color"]==m[k],old=old,controls=controls(q,k,i),strict=strict))
    assert len(time[n,k,arm])==1
    for field in ("first_ms","end_ms","checked_ms","calls","fresh"):
        assert float(row[field])==time[n,k,arm][0][field]
    if arm=="reuse":paired[n[:-4]+n[-1],k][docs[n]["cell"]]=dict(real=int(q["color"]==m[k]),old=int(old),strict=int(strict))
for a,c in counts.items():assert all(s["overall"]["arms"][a][f]==v for f,v in c.items())
assert len(paired)==48 and all(len(x)==4 for x in paired.values())
for label,stats in s["paired"].items():
    a,b=label.split("-")
    for field,c in stats.items():assert c==Counter(str(x[a][field])+str(x[b][field]) for x in paired.values())
print("Verified 1,584 requests and 48 crossed comparisons. Exact SS output matches vs P28 of 192 each",matches)
