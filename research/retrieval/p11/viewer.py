"""Build a single-file, offline P11 recorded-case viewer. Inputs must pass verify.py first."""
from materials import HERE,story,tokenizer
import json,sys,itertools
path=HERE/sys.argv[1]
tok=tokenizer()
summary=json.loads(path.with_suffix(".summary.json").read_text())
assert __debug__ and summary["trace_sha256"]==story.digest(path)
ev=list(map(json.loads,path.read_text().splitlines()))
rs={(e["key"],e["selection"]["letter"],e["selection"]["donor"],e["arm"],e["target"]):e
    for e in ev if e["event"]=="read"}
assert len(rs)==1056
docs=json.loads((HERE/"manifest.json").read_text())["docs"]
data={}
for d in docs:
    name=d["family"]
    item=data.setdefault(name,dict(labels=d["labels"],person=d["name"],versions={}))
    v=item["versions"].setdefault(d["version"],dict(colors=d["mapping"]["color"],variants={}))
    cases={}
    v["variants"][d["condition"]]=dict(first=tok.decode(d["first"]).strip(),cases=cases)
    for k,i in itertools.permutations(d["labels"],2):
        entry=cases[k+i]={}
        for arm in ("clean","table","question","both"):
            outputs=[]
            for t in ("letter","color","named_color"):
                if t=="named_color" and arm=="clean":continue
                r=rs[d["key"],k,k if arm=="clean" else i,arm,t]
                actual=r["text"]
                assert tok.decode(r["output"][:-1] if r["stopped"] else r["output"])==actual
                outputs.append(actual+("" if r["stopped"] else " [cap]"))
            entry[arm]=outputs
payload=dict(stories=data,arms=summary["arms"],sha=summary["trace_sha256"])
page=(HERE/"template.html").read_text().replace("__PAYLOAD__",json.dumps(payload,ensure_ascii=True).replace("<","\\u003c"))
assert "__PAYLOAD__" not in page and sum(len(variant["cases"]) for item in data.values()
    for v in item["versions"].values() for variant in v["variants"].values())==96
with path.with_suffix(".html").open("x") as out:out.write(page)
