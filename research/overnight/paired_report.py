"""Recount exact paired responses directly from JSONL and check the per-pilot CSV."""
from collections import Counter,defaultdict
from itertools import groupby
from pathlib import Path
import csv
import hashlib
import json
import sys

def decode(r):
    word=r["text"].strip().removesuffix(".").casefold()
    return word if word.isalpha() and r["stopped"] else "!"

def report(p):
    p=Path(p).resolve()
    s=json.loads(p.with_suffix(".summary.json").read_text())
    assert s.get("run_sha256",s.get("sha256"))==hashlib.sha256(p.read_bytes()).hexdigest()
    m=json.loads((p.parent/"manifest.json").read_text())
    docs={d["key"]:d for d in m["docs"]}
    events=[json.loads(x) for x in p.read_text().splitlines()]
    data={(e["key"],e["condition"],e["donor"],e["person"]):e for e in events if e["event"]=="read"}
    pairs=list(csv.DictReader(p.with_suffix(".pairs.csv").open()))
    arms=m["conditions"]
    assert len(pairs)==len(docs)*2*len(arms)
    assert len({(r["key"],r["donor"],r["condition"]) for r in pairs})==len(pairs)
    print("#",p.parent.name.upper(),"· Paired generation audit")
    print()
    print("Each row covers 48 donor–legend pairs from 24 records in four families. Clean and identity results are shared across donors. Each cell counts a pair unless marked as a single actor. The original letter stays visible in all but the explicit source interventions. The donor letter points to another color in the same legend.")
    print()
    print("A selective hit requires the first answer to be correct and the second to name the donor color. A foil hit uses the third color instead. New hits start from two correct answers. A crossover requires a selective hit on both legends for one donor, or under both donors for a single record. Each crossover column has 24 opportunities. The final column counts pairs where either person gave an answer outside the three colors.")
    print()
    for form in ("ellipsis","overt"):
        print("##",form.title())
        print()
        print("| Condition | Both right | First donor | Second donor | Selective | Foil | New | Both legends | Both donors | Invalid |")
        print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        examples=[]
        for arm in arms:
            ct=Counter()
            legends=Counter()
            donors=Counter()
            for row in pairs:
                if row["form"]!=form or row["condition"]!=arm:
                    continue
                k,d=row["key"],row["donor"]
                doc=docs[k]
                def get(c):
                    return [decode(data[k,c,None if c in ("clean","identity") else d,i]) for i in (0,1)]
                a,b=get(arm)
                palette=doc["mapping"]
                g,t=palette[doc["label"]],palette[d]
                u=next(v for letter,v in palette.items() if letter not in (d,doc["label"]))
                assert [a,b,g,t,u]==[row[key] for key in ("first","second","gold","target","foil")]
                hit=a==g and b==t
                new=hit and get("clean")==[g,g]
                assert hit==bool(int(row["selective"]))
                if hit:
                    legends[doc["family"],doc["label"],d]+=1
                    donors[k]+=1
                if new:
                    examples.append((arm,k,d,g,t,u))
                ct.update(dict(right=a==b==g,a=a==t,b=b==t,hits=hit,foil=a==g and b==u,
                               new=new,invalid=any(v not in palette.values() for v in (a,b)),n=1))
            x=sum(v==2 for v in legends.values())
            y=sum(v==2 for v in donors.values())
            r=s[form][arm]
            observed=[ct[j] for j in ("right","a","b","hits","foil","new")]+[x]
            assert ct["n"]==48 and observed==[r["correct"],*r["actor_donor"],r["selective"],
                                              r["foil_only"],r["from_clean"],r["cross"]]
            print("|",arm,"|"," | ".join(map(str,observed+[y,ct["invalid"]])),"|")
        print()
        if examples:
            print("### New selective hits")
            print()
            print("| Condition | Key | Donor | First answer | Second answer | Unused color |")
            print("|---|---|---|---|---|---|")
            for row in examples:
                print("|"," | ".join(row),"|")
            print()
    print("The columns can overlap. Questions, alternative letters, conditions and legends share content. These counts describe the four fixtures only.")
    print()
    print("[Raw run]("+p.name+") · [Paired CSV]("+p.with_suffix(".pairs.csv").name+") · [Summary and timings]("+p.with_suffix(".summary.json").name+")")

if __name__=="__main__":
    report(sys.argv[1])
