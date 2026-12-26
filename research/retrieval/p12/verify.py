"""Validate displayed turn boundaries and recompute results from model outputs."""
import json,sys,csv,re,itertools
from collections import defaultdict,Counter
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
    return text.strip().lower().removesuffix(".") if stop else "!"
def sig(r):return r["key"],r["visible"],r["donor"],r["arm"]
raw={(*sig(r),r["target"]):r for r in ev if r["event"]=="read"}
past={(r["key"],r["visible"]):r["ids"] for r in ev if r["event"]=="history"}
iso={sig(r):r for r in ev if r["event"]=="isolation"}
data={sig(r):r for r in csv.DictReader(p.with_suffix(".pairs.csv").open())}
assert (len(raw),len(data),len(past),len(iso))==(600,144,24,168)
out=defaultdict(Counter)
per=defaultdict(Counter)
paired=defaultdict(dict)
for key,d in docs.items():
    new=tok.decode(d["new"])
    m=dict(re.findall(r" ([A-Z]) is ([a-z]+)\.",new))
    assert len(m)==3 and new.startswith("<|im_end|>\n<|im_start|>user\n")
    available=set(re.findall(r" ([A-Z]) is available",tok.decode(d["first"])))
    c="same" if available==set(m) else "other"
    assert len(available)==3 and (c=="same" or available.isdisjoint(m))
    assert m==d["mapping"] and d["condition"]==c
    clean=Counter()
    ack={}
    for k in m:
        a=raw[key,k,k,"first","ack"]
        ack[k]=a["output"]
        clean["ack"]+=decode(a)=="ok"
        turn=tok.decode(past[key,k])
        assert turn==d["prompts"][k]["initial"]+a["text"]
        assert "chose "+d["family"]+" "+k+".\n\n" in turn
        for target in ("letter","color","named_color"):
            gold=k.lower() if target=="letter" else m[k]
            ans=decode(raw[key,k,k,"clean",target])
            clean[target]+=ans==gold
            assert ans==decode(raw[key,k,k,"identity",target])
            q=d["prompts"][k]["tails"][target]
            assert turn+q["text"]==tok.decode(past[key,k]+d["new"]+q["ids"])
            if target=="named_color":assert "of "+d["family"]+" "+k+"?" in q["text"]
    assert dict(clean)==s["clean"][key]
    for k,i in itertools.permutations(m,2):
        for arm in ("all","list","rest"):
            idx=(key,k,i,arm)
            r=data[idx]
            step=iso[idx]
            x,y,l,z=step["offsets"]
            assert y-x==15 and l==len(past[key,k]) and z-l==len(d["new"])
            assert step["span"]==dict(all=[x,l],list=[x,y],rest=[y,l])[arm]
            let,col,named=(decode(raw[(*idx,t)]) for t in ("letter","color","named_color"))
            assert (r["letter"],r["color"],r["named"])==(let,col,named)
            match=ack[k]==ack[i]
            strict=sum(clean.values())==12 and match and let==k.lower() and named==m[k] and col==m[i]
            flags=dict(matched=match,changed=step["changed"],stable=sum(clean.values())==12,
                     letter_ok=let==k.lower(),named_ok=named==m[k],donor_win=col==m[i],visible_win=col==m[k],
                     other_win=col in m.values() and col not in (m[k],m[i]),invalid=col not in m.values(),strict=strict)
            for t,v in flags.items():
                assert int(r[t])==v
                out[c,arm][t]+=v
                per[d["family"],c,arm][t]+=v
            paired[d["family"],k,i][c+"_"+arm]=flags
for (c,a),z in out.items():assert dict(z)==s["arms"][c][a]
for (f,c,a),z in per.items():assert dict(z)==s["families"][f][c][a]
for name,d in s["paired"].items():
    a,b=name.split("-")
    for t,z in d.items():assert Counter(f"{int(v[a][t])}{int(v[b][t])}" for v in paired.values())==z
print("Verified",len(data),"treatment cases",len(raw),"readouts",len(past),"transcripts",len(paired),"pairs")
