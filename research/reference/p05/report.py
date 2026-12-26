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
assert len(data)==384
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
assert all(v["n"]==96 and all(v[j]==count for j,count in s["all"][t].items()) for t,v in matrix.items())
print("# P05 · Which question makes a previous answer relevant?")
print()
print("We supplied one of three letters as the previous reply, then asked four questions on copies of that history. The original actor question has the same gold answer across all three histories. The other questions deliberately change their target with the previous letter. The explicit wording includes the letter in the second question.")
print()
print("| Question | Follows all three / 96 | Matches supplied option / 288 | Matches third option / 96 | Correct for question / 288 | Invalid / 288 |")
print("|---|---:|---:|---:|---:|---:|")
labels=dict(actor="Actor’s color",previous="Color for the previous letter",named="Color for the named letter",repeat="Repeat previous letter")
for t in TARGETS:
    print("|",labels[t],"|"," | ".join(str(matrix[t][x]) for x in ("three","tracking","foil","correct","invalid")),"|")
print()
print("## All three previous letters followed, by family")
print()
print("| Family | Actor | Previous | Named | Repeat |")
print("|---|---:|---:|---:|---:|")
for family,b in s["families"].items():
    print("|",family,"|"," | ".join(str(b[t]["three"])+"/24" for t in TARGETS),"|")
print()
print("## First record")
print()
print("Rose chose J. The key was read with W substituted at the source and the original story restored before the first question. J was green, W red and X brown.")
print()
print("| Supplied answer | Actor | Previous | Named | Repeat |")
print("|---|---|---|---|---|")
for letter in m["docs"][0]["ordered"]:
    print("|",letter,"|"," | ".join(data["tent-ellipsis-J-0","write",0,t][letter] for t in TARGETS),"|")
print()
print("These are imposed histories. The four questions differ in wording, length and intended referent. Each family contains repeated alternatives and roles. See the [pairs](attempt-01.pairs.csv), [trace](attempt-01.jsonl) and [timing](attempt-01.summary.json).")
