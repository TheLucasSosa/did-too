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
        letters=re.findall(r" ([A-Z]): available\.",prompt) if d["style"]==2 else re.findall(r" available: ([A-Z])\.",prompt)
        assert "".join(letters)==d["order"] and len(letters)==5
        expected=[True,True]
        for j,letter in enumerate(letters):
            slot=[tok.decode([v]) for v in d["lists"]["same"][5*j:5*j+5]]
            normal=[d["family"].title()," "+letter,":"," available",".\n"]
            if d["style"]==4:normal[1],normal[3]=normal[3],normal[1]
            assert slot==normal
            allowed={"dense":"11111","both":"11111","reuse":"00000","two":"01000","four":"00010"}
            expected.extend(arm=="dense" or (letter in (k,i) and bit=="1") for bit in allowed[arm])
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
        read=e
    if e["event"]=="request":
        for row in (e,read):assert tuple(row[x] for x in ("key","current","temp","arm","target","rep"))==uid
        assert e["first_ms"]==e["pre_ms"]+read["token_ms"][0] and e["end_ms"]==e["pre_ms"]+read["token_ms"][-1]
        assert e["end_ms"]<=e["decoded_ms"]<=e["checked_ms"]
        assert e["calls"]==sum(x[0] for x in plan)-1+len(output) and e["fresh"]==sum(expected)
        if t=="color" and not r:time[n,k,arm].append(e)
assert len(words)==480 and all(len(v)==4 for v in words.values())
rows=list(csv.DictReader(p.with_suffix(".pairs.csv").open()))
assert len(rows)==480 and len(time)==480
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
    paired[n,k][arm]=row
for a,c in counts.items():assert all(s["overall"]["arms"][a][f]==v for f,v in c.items())
totals=Counter()
for (n,k),a in paired.items():
    if docs[n]["style"]!=2:continue
    name=n[:-3]+"4"+n[-2:]
    b=paired[name,k]
    assert docs[name]["keys"][0]["ids"]==docs[n]["keys"][0]["ids"]
    for f in ("queries","prefixes","order","mapping"):assert docs[n][f]==docs[name][f]
    for j in range(0,25,5):
        old=docs[n]["lists"]["same"][j:j+5]
        assert docs[name]["lists"]["same"][j:j+5]==[old[q] for q in (0,3,2,1,4)]
    gap1=int(a["two"]["real"])-int(a["four"]["real"])
    gap2=int(b["four"]["real"])-int(b["two"]["real"])
    ok=all(v["controls"]=="1" for x in (a,b) for v in x.values()) and a["reuse"]["strict"]==b["reuse"]["strict"]=="1"
    totals.update(dict(n=1,signed=gap1+gap2,eligible=ok,strict=ok and gap1==gap2==1,
                  win=gap1==gap2==1,reverse=gap1==gap2==-1,strict_reverse=ok and gap1==gap2==-1))
assert all(s["cross"][f]==v for f,v in totals.items()) and totals["n"]==48
print("Verified 2,016 requests, both swapped positions per row and 48 matched word-order contrasts")
