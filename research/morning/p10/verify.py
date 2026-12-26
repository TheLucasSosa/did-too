"""Recompute counts using the displayed key and raw token IDs, independently of the scorer."""
import json,sys,csv,itertools
from collections import Counter
from materials import HERE,BASE,story,tokenizer
import re
p=HERE/sys.argv[1]
tok=tokenizer()
ev=list(map(json.loads,p.read_text().splitlines()))
s=json.loads(p.with_suffix(".summary.json").read_text())
assert __debug__ and s["trace_sha256"]==story.digest(p) and ev[-1]["event"]=="complete"
assert all(story.digest(BASE/f)==h for f,h in ev[0]["hashes"].items())
docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
def index(r):
    return r["key"],r["selection"]["early"],r["selection"]["color"],r["selection"]["letter"]
def decode(r):
    ids=r["output"]
    stop=ids[-1]==tok.eos_token_id
    text=tok.decode(ids[:-1] if stop else ids)
    assert text==r["text"] and stop==r["stopped"]
    return text.strip().casefold().removesuffix(".") if stop else "!"
read={(*index(r),r["target"]):decode(r) for r in ev if r["event"]=="read" and r["arm"]=="test"}
data={(r["key"],r["early"],r["table"],r["visible"]):r for r in csv.DictReader(p.with_suffix(".pairs.csv").open())}
assert len(read)==576 and len(data)==216
out={a:Counter() for a in s["arms"]}
for key,d in docs.items():
    z=out[d["condition"]]
    choices=d["labels"]
    clean=True
    for k in choices:
        txt=tok.decode(d["prefixes"][k]+d["first"]+d["second"])
        assert txt==d["prompts"][k]["color"]["text"].split("What is the color")[0]
        assert f"chose {d['family']} {k}." in txt
        mapping=dict(re.findall(d["family"].title()+r" ([A-Z]) is ([a-z]+)\.",txt.strip().split("\n\n")[-1]))
        assert set(mapping)==set(choices)
        for field,target in (("letter",k.lower()),("color",mapping[k])):
            ok=read[key,k,k,k,field]==target
            z["clean_"+field]+=ok
            clean=clean and ok
    for i,j,k in itertools.permutations(choices):
        sig=(key,i,j,k)
        r=data[sig]
        result=read[(*sig,"color")]
        letter=read[(*sig,"letter")]==k.lower()
        direct=read[(*sig,"named_color")]==mapping[k]
        for metric,flag in dict(letter_ok=letter,named_ok=direct,early_win=result==mapping[i],
            table_win=result==mapping[j],visible_win=result==mapping[k],invalid=result not in mapping.values(),
            strict=clean and letter and direct and result==mapping[i]).items():
            assert bool(int(r[metric]))==flag
            z[metric]+=flag
assert {a:dict(c) for a,c in out.items()}==s["arms"]
print("Verified",len(data),"schedules",len(read),"test answers")
