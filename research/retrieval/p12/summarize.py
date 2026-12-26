"""Paired comparison across turns. Acknowledgment mismatches fail the strict check."""
import json,sys,itertools
from collections import Counter,defaultdict
from materials import HERE,BASE,FIELDS,story,tokenizer
sys.path.insert(0,str(HERE.parent))
from auditlib import read_events,word,save
PATHS=("all","list","rest")
def score(p):
    tok,g,s=read_events(p,BASE,story,tokenizer,dict(read=600,check=12,isolation=168,immutable=192,history=24,block=8))
    docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
    out={(r["key"],r["visible"],r["donor"],r["arm"],r["target"]):r for r in g["read"]}
    assert len(out)==600 and sum("ids_identical" in r for r in g["read"])==72
    iso={(r["key"],r["visible"],r["donor"],r["arm"]):r for r in g["isolation"]}
    rows=[]
    s["clean"]={}
    for key,d in docs.items():
        lookup=lambda k,i,a,t:word(out[key,k,i,a,t])
        labels=d["labels"]
        m=d["mapping"]
        responses={k:out[key,k,k,"first","ack"] for k in labels}
        clean={t:sum(lookup(k,k,"clean",t)==(k.lower() if t=="letter" else m[k]) for k in labels) for t in FIELDS}
        clean["ack"]=sum(word(r)=="ok" for r in responses.values())
        s["clean"][key]=clean
        stable=all(v==3 for v in clean.values())
        for k in labels:
            assert all(lookup(k,k,"clean",t)==lookup(k,k,"identity",t) for t in FIELDS)
        for k,i in itertools.permutations(labels,2):
            for a in PATHS:
                rec=iso[key,k,i,a]
                matched=responses[k]["output"]==responses[i]["output"]
                assert rec["match"]==matched
                letter,color,named=(lookup(k,i,a,t) for t in FIELDS)
                direct=named==m[k]
                visible=letter==k.lower()
                donor=color==m[i]
                rows.append(dict(key=key,family=d["family"],condition=d["condition"],arm=a,visible=k,donor=i,
                    expected=m[k],alternative=m[i],letter=letter,color=color,named=named,matched=int(matched),
                    changed=int(rec["changed"]),stable=int(stable),letter_ok=int(visible),named_ok=int(direct),
                    donor_win=int(donor),visible_win=int(color==m[k]),other_win=int(color in m.values() and color not in (m[k],m[i])),
                    invalid=int(color not in m.values()),strict=int(stable and matched and direct and visible and donor)))
    def group(batch):
        return {c:{a:{t:sum(r[t] for r in batch if r["condition"]==c and r["arm"]==a) for t in
            ("matched","changed","stable","letter_ok","named_ok","donor_win","visible_win","other_win","invalid","strict")}
            for a in PATHS} for c in ("same","other")}
    s["arms"]=group(rows)
    s["families"]={f:group([r for r in rows if r["family"]==f]) for f in sorted({r["family"] for r in rows})}
    paired=defaultdict(dict)
    for r in rows:paired[r["family"],r["visible"],r["donor"]][r["condition"]+"_"+r["arm"]]=r
    assert len(paired)==24 and all(len(v)==6 for v in paired.values())
    s["paired"]={a+"-"+b:{t:dict(Counter(str(v[a][t])+str(v[b][t]) for v in paired.values()))
        for t in ("donor_win","strict")} for a,b in itertools.combinations(next(iter(paired.values())),2)}
    return rows,s

if __name__=="__main__":
    p=HERE/sys.argv[1]
    rows,s=score(p)
    save(p,rows,s)
    print(s["arms"])
