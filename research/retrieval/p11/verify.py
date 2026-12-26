"""Independently validate P11 using displayed sentences, token sequences and cache operation records."""
import json,sys,csv,itertools,re
from collections import Counter,defaultdict
from materials import HERE,BASE,story,tokenizer
p=HERE/sys.argv[1]
tok=tokenizer()
ev=list(map(json.loads,p.read_text().splitlines()))
s=json.loads(p.with_suffix(".summary.json").read_text())
assert __debug__ and s["trace_sha256"]==story.digest(p) and ev[-1]["event"]=="complete"
assert all(story.digest(BASE/f)==h for f,h in ev[0]["hashes"].items())
docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
def decode(r):
    ids=r["output"]
    stop=ids[-1]==tok.eos_token_id
    text=tok.decode(ids[:-1] if stop else ids)
    assert text==r["text"] and stop==r["stopped"]
    return text.strip().casefold().removesuffix(".") if stop else "!"
read={(r["key"],r["selection"]["donor"],r["selection"]["letter"],r["arm"],r["target"]):decode(r)
      for r in ev if r["event"]=="read"}
data={(r["key"],r["donor"],r["visible"],r["arm"]):r for r in csv.DictReader(p.with_suffix(".pairs.csv").open())}
assert len(read)==1056 and len(data)==288
out=defaultdict(Counter)
per_family=defaultdict(Counter)
lines=defaultdict(list)
pairs=defaultdict(dict)
for key,d in docs.items():
    labels=d["labels"]
    avail=tok.decode(d["first"])
    table=tok.decode(d["second"])
    items=re.findall(r"([A-Z][a-z]+) ([A-Z]) is available\.",avail)
    mapping=dict(re.findall(r" ([A-Z]) is ([a-z]+)\.",table))
    family=items[0][0].lower()
    category="same" if {i[1] for i in items}==set(labels) else "other"
    assert category==d["condition"] and len(items)==3 and set(mapping)==set(labels)
    if category=="other":assert not set(labels).intersection(i[1] for i in items)
    clean=Counter()
    for k in labels:
        txt=tok.decode(d["prefixes"][k])
        assert f"chose {family} {k}.\n\n" in txt
        assert txt+avail+table==d["prompts"][k]["color"]["text"].split("What is the color")[0]
        for field,target in (("letter",k.lower()),("color",mapping[k])):
            assert read[key,k,k,"clean",field]==read[key,k,k,"identity",field]
            clean[field]+=read[key,k,k,"clean",field]==target
    assert dict(clean)==s["clean"][key]
    for i,k in itertools.permutations(labels,2):
        for arm in ("both","table","question"):
            sig=(key,i,k,arm)
            r=data[sig]
            assert (r["expected"],r["alternative"])==(mapping[k],mapping[i])
            result=read[(*sig,"color")]
            letter=read[(*sig,"letter")]==k.lower()
            direct=read[(*sig,"named_color")]==mapping[k]
            assert r["color"]==(result if result in mapping.values() else "!")
            strict=sum(clean.values())==6 and letter and direct and result==mapping[i]
            for t,v in dict(stable=sum(clean.values())==6,letter_ok=letter,named_ok=direct,donor_win=result==mapping[i],
                visible_win=result==mapping[k],invalid=result not in mapping.values(),other_win=result in mapping.values()
                and result not in (mapping[i],mapping[k]),strict=strict).items():
                assert int(r[t])==v
                out[category,arm][t]+=v
                per_family[family,category,arm][t]+=v
            out[category,arm]["n"]+=1
            per_family[family,category,arm]["n"]+=1
            lines[family,category,arm,k].append((i,mapping[i],strict))
            pairs[family,d["version"],i,k][category+"_"+arm]={"donor_win":result==mapping[i],"strict":strict}
for (family,c,a,k),v in lines.items():
    assert len(v)==len(set((i,col) for i,col,_ in v))==4
    for z in (out[c,a],per_family[family,c,a]):
        z["complete"]+=all(x[2] for x in v)
        z["groups"]+=1
for (c,a),z in out.items():assert dict(z)==s["arms"][c][a]
for (f,c,a),z in per_family.items():assert dict(z)==s["families"][f][c][a]
for name,d in s["paired"].items():
    a,b=name.split("-")
    for t,z in d.items():assert Counter(f"{int(v[a][t])}{int(v[b][t])}" for v in pairs.values())==z
for event in ev:
    if event["event"]=="isolation":
        d=docs[event["key"]]
        end=len(d["prefixes"][event["selection"]["letter"]])
        assert event["exact"] and event["offsets"]==[end,end+15,end+30]
print("Verified",len(data),"treatment cases",len(read),"readouts",len(lines),"four-way groups",len(pairs),"pairs")
