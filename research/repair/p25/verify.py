"""Verify all P25 readouts directly against the printed final choices."""
import sys,json,csv,re
from collections import Counter,defaultdict
from materials import HERE,BASE,story,tokenizer
p=HERE/sys.argv[1]
s=json.loads(p.with_suffix('.summary.json').read_text())
assert __debug__ and s["trace_sha256"]==story.digest(p)
events=list(map(json.loads,p.open()))
for name,h in events[0]["hashes"].items():assert story.digest(BASE/name)==h
assert events[-1]["event"]=="complete"
tok=tokenizer()
texts={}
for d in json.loads((HERE/"manifest.json").read_text())["docs"]:
    for item in d["items"]:
        for x in item["data"]:
            body=x["body"]
            first=re.search(r"Initial choice: ([A-Z])",body)[1]
            final=re.search(r"Final choice: ([A-Z])",body)[1]
            palette=dict(re.findall(r" ([A-Z]) is (?!available)([a-z]+)\.",body))
            assert len(palette)==3 and palette==d["mapping"]
            j=body.splitlines().index("Final choice: "+final+".")
            phase={4:"before",8:"between",12:"after"}[j]
            key=d["key"],final,"".join(palette),phase,"repeat" if first==final else "update"
            assert key not in texts
            for t,v in item["questions"].items():
                _,ids=story.chat(tok,body+v)
                assert ids==x["ids"]+x["queries"][t]
            texts[key]=first,final,item["alt"],palette
assert len(texts)==288
def sig(r):return r["key"],r["current"],r["order"],r["phase"],r["mode"]
out={}
for e in events:
    if e["event"]!="read":continue
    ids=e["output"]
    stopped=ids[-1]==tok.eos_token_id
    decoded=tok.decode(ids[:-1] if stopped else ids)
    assert decoded==e["text"] and stopped==e["stopped"]
    assert (sig(e),e["target"]) not in out
    out[sig(e),e["target"]]=decoded.strip().lower().removesuffix(".") if stopped else "!"
    if e["mode"]=="identity":assert e["ids_identical"] and e["max_logit_error"]==0
assert len(out)==1480
counts=defaultdict(Counter)
def correct(key):
    first,final,i,m=texts[key]
    return [out[key,t] for t in ("initial","final","named","second")]==[first.lower(),final.lower(),m[final],m[i]]
patterns=defaultdict(dict)
for r in csv.DictReader(p.with_suffix(".pairs.csv").open()):
    key=sig(r)
    f,k,i,m=texts[key]
    assert i==r["alt"]
    for t in ("initial","final","color","named","second"):assert r[t]==out[key,t]
    ck=key[:-1]+("repeat",)
    intrusion=r["color"]==m[i]
    strict=key[-1]=="update" and intrusion and correct(key) and correct(ck) and out[ck,"color"]==m[k]
    assert int(r["strict"])==strict and int(r["controls"])==correct(key)
    counts[key[-1]+"_"+key[-2]].update(dict(strict=strict,alt_color=intrusion,real=r["color"]==m[k],controls=correct(key)))
    if key[-1]=="update":patterns[key[:3]][key[-2]]=int(strict)
for a,c in counts.items():assert all(s["arms"][a][f]==v for f,v in c.items())
assert len(patterns)==48
assert Counter("".join(str(v[ph]) for ph in ("before","between","after")) for v in patterns.values())==s["patterns"]["strict"]
print("Verified 1,480 readouts and 48 matched update groups from the literal records")

prev=HERE.parent/"p24"
old=json.loads((prev/"manifest.json").read_text())
new=json.loads((HERE/"manifest.json").read_text())
for x,y in zip(old["docs"],new["docs"],strict=True):
    for a,b in zip(x["items"],y["items"],strict=True):
        for q,r in zip(a["data"],b["data"],strict=True):
            assert q["ids"]==r["ids"] and q["body"]==r["body"]
            for f in ("initial","final"):assert q["queries"][f]==r["queries"][f]
def raw(path):
    return {(sig(e),e["target"]):e["output"] for e in map(json.loads,path.open()) if e["event"]=="read" and e["mode"]!="identity" and e["target"] in ("initial","final")}
old=raw(prev/"attempt-01.jsonl")
assert len(old)==576 and old==raw(p)
print("All P24 history IDs and 576 letter outputs reproduced")
