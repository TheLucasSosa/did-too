"""Independently reconstruct the behavioral contrasts from the printed legends and tokens."""
from collections import defaultdict,Counter
import json,sys,re,csv
from materials import HERE,story,tokenizer,TARGETS

p=HERE/sys.argv[1]
s=json.loads(p.with_suffix(".summary.json").read_text())
assert story.digest(p)==s["sha256"]
m=json.loads((HERE/"manifest.json").read_text())
tok=tokenizer()
legends={d["key"]:dict(re.findall(r" ([A-Z]) is ([a-z]+)\.",tok.decode(d["legend"]))) for d in m["docs"]}
assert all(legends[d["key"]]==d["mapping"] for d in m["docs"])
data=defaultdict(dict)
rawids=defaultdict(list)
for e in map(json.loads,p.open()):
    if e["event"]=="prefill" and e["kind"]=="replay":
        rawids[e["key"],e["condition"],e["person"],e["label"]].append(e["token"])
    if e["event"]!="read":
        continue
    k,a,i,t,x=(e[field] for field in ("key","condition","person","target","forced"))
    assert tok.decode(rawids[k,a,i,x])==x+"."
    y=tok.decode(e["output"][:-1]) if e["output"][-1]==story.STOP else "!"
    target=y.strip().removesuffix(".")
    valid=legends[k].keys() if t=="repeat" else legends[k].values()
    val=target.upper() if t=="repeat" else target.lower()
    assert x not in data[k,a,i,t]
    data[k,a,i,t][x]=val if val in valid else "!"
assert len(data)==192
matrix=defaultdict(Counter)
for row in csv.DictReader(p.with_suffix(".pairs.csv").open()):
    k,a,i,t=row["key"],row["condition"],int(row["person"]),row["target"]
    seq=data[k,a,i,t]
    assert len(seq)==3
    for role in ("source","alternate","third"):
        assert seq[row[role]]==row[role+"_response"]
    ref={x:x for x in legends[k]} if t=="repeat" else legends[k]
    assert int(row["three"])==(seq==ref)
    d=matrix[t]
    d.update(n=1,three=seq==ref,tracking=sum(seq[x]==ref[x] for x in seq),
             foil=seq[row["third"]]==ref[row["third"]],invalid=list(seq.values()).count("!"),
             invariant=len(set(seq.values()))==1 and "!" not in seq.values(),
             correct=sum(seq[x]==(legends[k][row["source"]] if t=="actor" else ref[x]) for x in seq))
assert all(v["n"]==48 and all(v[j]==count for j,count in s["all"][t].items()) for t,v in matrix.items())
print("# P06 · Same imposed answers, original story cache")
print()
print("Only the cache is intact. Two of the three forced answers contradict the story. The previous-letter and repeat questions refer to what was stated.")
print()
print("| Question | All three followed / 48 | Correct / 144 | Correct with true reply / 48 | Correct with false reply / 96 | Invalid / 144 |")
print("|---|---:|---:|---:|---:|---:|")
for t in TARGETS:
    v=matrix[t]
    a=s["paired"]["write"][t]["source_clean"]
    print("|",t,"|",v["three"],"|",v["correct"],"|",a,"|",v["correct"]-a,"|",v["invalid"],"|")
print()
print("| Swap | Question | Clean correct | Swapped correct | Lost | Gained | Same response |")
print("|---|---|---:|---:|---:|---:|---:|")
for arm in ("write","read"):
    for t in TARGETS:
        v=s["paired"][arm][t]
        assert v["clean_correct"]-v["lost"]+v["gained"]==v["active_correct"]
        print("|",arm,"|",t,"|"," | ".join(str(v[k]) for k in ("clean_correct","active_correct","lost","gained","same")),"|")
print()
print("Each comparison uses the same 144 histories. Write means swap while reading the key, read means swap during the questions. Invalid answers count as wrong. See [pairs](attempt-01.pairs.csv), [trace](attempt-01.jsonl) and [timing](attempt-01.summary.json).")
