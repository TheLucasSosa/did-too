"""Read the printed lists and color key from the rendered prompts and check all paired rows."""
from collections import Counter
import json, csv, re, sys
from materials import HERE,tokenizer,story
p=HERE/sys.argv[1]
tok=tokenizer()
docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
rows=list(csv.DictReader(p.with_suffix(".pairs.csv").open()))
events=[json.loads(l) for l in p.read_text().splitlines()]
data={(r["key"],r["first"],r.get("letter"),r["target"]):r for r in events if r["event"]=="read"}
def decode(r):
    out=r["output"]
    return tok.decode(out[:-1]) if out[-1]==story.STOP else "!"
totals=Counter()
assert len(rows)==48 and len(data)==232
for r in rows:
    doc=docs[r["key"]]
    letter=r["target"]
    first=letter if r["mode"]=="natural" else "actor"
    q=doc["queries"][first]["prompt"]
    palette=dict(re.findall(r" ([A-Z]) is ([a-z]+)\.",q))
    order=q.split("Copy list: ")[1].split(".")[0].split(", ")
    assert palette==doc["mapping"] and set(order)==set(palette)
    if first!="actor":
        ordinal=re.search("Copy only the (first|second|third) letter",q).group(1)
        assert order[["first","second","third"].index(ordinal)]==letter
        answer=decode(data[r["key"],first,None,"first"])
    else:
        answer=letter+"."
    a=answer.strip().upper().removesuffix(".")
    resp=decode(data[r["key"],first,letter,"previous"]).strip().lower().removesuffix(".")
    assert (a==letter and resp==palette[letter])==bool(int(r["joint"]))
    totals[r["mode"],r["form"],"score"]+=int(r["joint"])
    totals[r["mode"],r["form"],"total"]+=1
print(totals)
