"""Post hoc check with raw text keyed to the two rendered paragraphs."""
import json,re,itertools
from collections import Counter
from materials import HERE,tokenizer,story,BASE
tok=tokenizer()
p=HERE/"attempt-01.jsonl"
s=json.loads(p.with_suffix(".summary.json").read_text())
assert __debug__ and s["trace_sha256"]==story.digest(p)
ev=list(map(json.loads,p.read_text().splitlines()))
for f,h in ev[0]["hashes"].items():assert story.digest(BASE/f)==h
def answer(e):
    ids=e["output"]
    assert tok.decode(ids[:-1] if e["stopped"] else ids)==e["text"]
    return e["text"].strip().casefold().removesuffix(".") if e["stopped"] else None
responses={(e["key"],e["selection"]["letter"],e["selection"]["color"],e["selection"]["size"],e["target"]):answer(e)
           for e in ev if e["event"]=="read" and e["arm"]=="test"}
counts=Counter()
for d in json.loads((HERE/"manifest.json").read_text())["docs"]:
    for l,c,z in itertools.permutations(d["labels"]):
        lookup=lambda t:responses[d["key"],l,c,z,t]
        text=d["prompts"][l]["letter"]["text"]
        keys=[dict(re.findall(r" ([A-Z]) is ([a-z]+)\.",x)) for x in text.split("\n\n") if re.search(r" [A-Z] is ",x)]
        assert len(keys)==2
        first="size" if set(keys[0].values())=={"large","small","medium"} else "color"
        m=dict(zip([first,"color" if first=="size" else "size"],keys))
        source=z if first=="size" else c
        hit={field:int(lookup(field)==table[source]) for field,table in m.items()}
        for group in ("all",first,d["family"]):
            for target,val in hit.items():counts[group,target]+=val
            counts[group,"both"]+=all(hit.values())
            counts[group,"final"]+=lookup("letter")==l.lower()
            counts[group,"n"]+=1
        if d["key"]=="card-size" and (l,c,z)==("H","M","T"):
            assert [lookup(t) for t in ("letter","size","color","named_color","named_size")]==["h","large","white","pink","small"]
print(json.dumps({group:{t:q for (g,t),q in counts.items() if group==g}
                 for group in sorted({g for g,t in counts})},indent=2))
