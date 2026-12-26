"""Independent cross-check using decoded, rendered records and raw output IDs. No model calls."""
import json,sys,csv,hashlib,re
from collections import Counter,defaultdict
from pathlib import Path

HERE=Path(__file__).resolve().parent
p=(HERE/sys.argv[1]).resolve()
sys.path.insert(0,str(p.parent))
from materials import tokenizer
tok=tokenizer()
events=[json.loads(l) for l in p.read_text().splitlines()]
assert events[-1]["event"]=="complete"
for name,expected in events[0]["hashes"].items():
    assert hashlib.sha256((HERE.parent/name).read_bytes()).hexdigest()==expected
s=json.loads(p.with_suffix(".summary.json").read_text())
assert hashlib.sha256(p.read_bytes()).hexdigest()==s["trace_sha256"]
docs={d["key"]:d for d in json.loads((p.parent/"manifest.json").read_text())["docs"]}
rows=list(csv.DictReader(p.with_suffix(".pairs.csv").open()))
def decoded(e):
    ids=e["output"]
    assert e["stopped"]==(ids[-1]==tok.eos_token_id)
    t=tok.decode(ids[:-1] if e["stopped"] else ids)
    assert t==e["text"]
    if not e["stopped"]:return "!"
    return t.strip().lower().removesuffix(".")
reads=[e for e in events if e["event"]=="read"]
for e in reads:decoded(e)
def key_for(text):
    return dict(re.findall(r" ([A-Z]) is ([a-z]+)\.",text))
if p.parent.name=="p08":
    record={(e["key"],e["letter"],e["target"]):e for e in reads}
    assert len(record)==348 and len(rows)==60
    counts=Counter()
    for r in rows:
        k,a=r["key"],r["requested"]
        d=docs[k]
        prompt=d["queries"][a]["prompt"]
        m=key_for(prompt)
        assert m==d["mapping"] and f"Reply with just the letter {a}." in prompt
        for t in ("first","previous","repeat","named"):
            value=decoded(record[k,a,t])
            assert value==(a.lower() if t in ("first","repeat") else m[a]) or not int(r[t+"_ok"])
            assert int(r[t+"_ok"])==(value==(a.lower() if t in ("first","repeat") else m[a]))
            counts[t]+=int(r[t+"_ok"])
        if d["actor"]:
            selected=re.search(r"chose [a-z]+ ([A-Z]),",prompt)[1]
            assert selected==r["actor_letter"]
            assert int(r["actor_ok"])==(decoded(record[k,a,"actor"])==m[selected])
    print(counts)
elif p.parent.name=="p09":
    fields=("letter","color","size")
    def index(e):return (e["key"],*(e["selection"][f] for f in fields),e["target"])
    record={index(e):decoded(e) for e in reads if e["arm"]=="test"}
    assert len(record)==744 and len(rows)==216
    counts=Counter()
    signatures=set()
    for r in rows:
        k=r["key"]
        d=docs[k]
        seq=tuple(r[f+"_source"] for f in fields)
        sig=(k,*seq)
        assert sig not in signatures
        signatures.add(sig)
        text=tok.decode(d["prefixes"][seq[0]]+d["first"]+d["second"])
        assert text==d["prompts"][seq[0]]["letter"]["text"].split("What is the letter")[0]
        parts=[key_for(para) for para in text.strip().split("\n\n") if key_for(para)]
        assert len(parts)==2
        m={"letter":{l:l.lower() for l in seq}}
        for mapping in parts:
            name="size" if set(mapping.values())=={"small","medium","large"} else "color"
            m[name]=mapping
        observed=[record[(*sig,f)] for f in fields]
        expected=[m[f][l] for f,l in zip(fields,seq)]
        assert (expected==observed)==bool(int(r["exact"]))
        counts["exact"]+=int(r["exact"])
        if len(set(seq))==3:
            counts["distinct"]+=int(r["exact"])
            control=all(record[(*sig,"named_"+f)]==m[f][seq[0]] for f in fields[1:])
            coherent=all(record[k,l,l,l,f]==m[f][l] for l in seq for f in fields)
            assert bool(int(r["strict"]))==(coherent and control and expected==observed)
            counts["strict"]+=int(r["strict"])
    assert counts["exact"]==s["overall"]["all"]["exact"] and counts["strict"]==s["overall"]["distinct"]["strict"]
    print(counts)
else:raise ValueError("Supply p08 or p09 trace")
