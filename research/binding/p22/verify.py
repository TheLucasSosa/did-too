"""Recount from raw generations and compare every listed discrepancy with P21."""
from materials import HERE,BASE,story,tokenizer
from collections import Counter
import csv,json,sys
p=HERE/sys.argv[1]
tok=tokenizer()
s=json.loads(p.with_suffix(".summary.json").read_text())
assert __debug__ and story.digest(p)==s["trace_sha256"]
def event_key(e):return e["key"],e["order"],e["current"],e["layout"]
prior=HERE.parent/"p21"/"attempt-01.jsonl"
assert story.digest(prior)==s["previous_hash"]
emissions={}
details={}
for path in (p,prior):
    for e in map(json.loads,path.open()):
        if e["event"]=="start":
            for name,sha in e["hashes"].items():assert story.digest(BASE/name)==sha
        if e["event"]=="reconstruction":
            details[event_key(e)]=e["exact"]
        if e["event"]=="read" and e["layout"][0]=="0" and e["arm"] in ("early","exact"):
            key=event_key(e)+(e["target"],)
            seq=e["output"]
            dec=tok.decode(seq[:-1] if seq[-1]==tok.eos_token_id else seq)
            assert dec==e["text"]
            emissions[(path,key,e["arm"])]=seq
assert len(emissions)==720
values=list(csv.DictReader(p.with_suffix(".pairs.csv").open()))
assert len(values)==240
totals=Counter()
for r in values:
    key=event_key(r)+(r["target"],)
    old=emissions[prior,key,"early"]
    a,b=[emissions[p,key,arm] for arm in ("early","exact")]
    assert int(r["same_ids"])==(a==b) and int(r["repeat"])==(a==old)
    totals.update(dict(repeat=a==old,same_ids=a==b))
assert all(s["totals"][k]==v for k,v in totals.items())
errors=[e for e in map(json.loads,p.open()) if e["event"]=="difference"]
assert len(errors)==48
print("Same round-trip equality flag as P21",sum(details[event_key(e)]==(e["listing"]["count"]==0) for e in errors),"/ 48")
print("Verified 240 comparisons and all 720 ID sequences across both traces")
