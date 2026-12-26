"""P19. A matched donor changes how the list was computed while holding all colors fixed."""
from materials import HERE,BASE,story,tokenizer,FIELDS
import json,sys
from math import log,exp
from collections import Counter,defaultdict
from statistics import mean
sys.path.insert(0,str(BASE/"morning"))
from auditlib import read_events,word,save
ARMS=("clean","joint","keys","values","reverse","unrelated","A","B")

def pair_stats(cases):
    return {a:dict(n=len(cases),switch=sum(c[a]["switch"] for c in cases),
                 strict=sum(c[a]["strict"] for c in cases),
                 both=sum(v==2 for v in Counter((c["family"],c["order"],c["current"]) for c in cases if c[a]["strict"]).values()),
                 mean_shift=mean(c[a]["shift"] for c in cases)) for a in ARMS[1:]}

def score(path):
    tok,g,s=read_events(path,BASE,story,tokenizer,dict(read=1568,check=12,immutable=392,exposed=16,
            colors=392,isolation=48,substitution=344,reset=48,block=8,prefill=240))
    docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
    def key(e):return e["key"],e["current"],e["order"],e["arm"]
    out={(*key(e),e["target"]):word(e) for e in g["read"]}
    scores={key(e):e["logits"] for e in g["colors"]}
    assert len(out)==1568 and len(scores)==392 and sum("ids_identical" in e for e in g["read"])==32
    rows=[]
    cases=[]
    for name,d in docs.items():
        a,b=d["pair"]
        version=d["version"]
        partner=d["family"]+"-"+str(1-version)
        m=d["mapping"]
        other=docs[partner]["mapping"]
        for table in d["keys"]:
            order=table["order"]
            def read(n,k,arm):return tuple(out[n,k,order,arm,f] for f in FIELDS)
            def valid(n,k,i):
                lookup=docs[n]["mapping"]
                return read(n,k,"clean")== (k.lower(),lookup[k],lookup[k],lookup[i])
            intact=all(valid(n,k,i) for n in (name,partner) for k,i in ((a,b),(b,a)))
            for k,i in ((a,b),(b,a)):
                batch={}
                spare=next(x for x in order if x not in (k,i))
                categories={m[k]:"correct",m[i]:"recipient_B",m[spare]:"recipient_C",
                     other[k]:"donor_A",other[i]:"donor_B",other[spare]:"donor_C"}
                assert len(categories)==6
                for arm in ARMS:
                    letter,color,named,second=read(name,k,arm)
                    sc=scores[name,k,order,arm]
                    def mass(label):
                        start=list(m).index(label)*4
                        return sum(exp(x) for x in sc[start:start+4])
                    controls=int(letter==k.lower() and named==m[k] and second==m[i])
                    r=dict(key=name,family=d["family"],version=version,order=order,current=k,temp=i,arm=arm,
                        letter=letter,color=color,named=named,second=second,intact=int(intact),controls=controls,
                        outcome=categories.get(color,"invalid"),letter_ok=int(letter==k.lower()),
                        named_ok=int(named==m[k]),second_ok=int(second==m[i]),
                        valid=int(letter.upper() in m)+sum(c in categories for c in (color,named,second)),
                        local=int(letter.upper() in m)+sum(c in m.values() for c in (color,named,second)),
                        margin=log(mass(i)/mass(k)))
                    batch[arm]=r
                    rows.append(r)
                case=dict(key=name,family=d["family"],order=order,current=k,temp=i,intact=int(intact))
                for arm in ARMS[1:]:
                    switch=batch["clean"]["outcome"]=="correct" and batch[arm]["outcome"]=="recipient_B"
                    case[arm]=dict(switch=int(switch),strict=int(switch and intact and batch[arm]["controls"]),
                                   shift=batch[arm]["margin"]-batch["clean"]["margin"])
                cases.append(case)
    prev=HERE.parent/"p18"/"attempt-02.jsonl"
    assert story.digest(HERE/"manifest.json")==story.digest(prev.parent/"manifest.json")
    assert story.digest(prev)==json.loads(prev.with_suffix(".summary.json").read_text())["trace_sha256"]
    def clean(events):
        return {(*key(e),e["target"]):e["output"] for e in events if e["event"]=="read" and e["arm"]=="clean"}
    recorded=clean(g["read"])
    assert len(recorded)==192 and recorded==clean(map(json.loads,prev.open()))
    s["clean_identical"]=len(recorded)
    s["previous_hash"]=story.digest(prev)
    assert len(rows)==384 and len(cases)==48
    s["arms"]={}
    for arm in ARMS:
        group=[r for r in rows if r["arm"]==arm]
        s["arms"][arm]=dict(counts=dict(Counter(r["outcome"] for r in group)),
                **{t:sum(r[t] for r in group) for t in ("letter_ok","named_ok","second_ok","valid","local","controls")})
    s["cases"]=cases
    s["overall"]=pair_stats(cases)
    s["families"]={f:pair_stats([c for c in cases if c["family"]==f]) for f in sorted(set(c["family"] for c in cases))}
    return rows,s
if __name__=="__main__":
    p=HERE/sys.argv[1]
    rows,s=score(p)
    save(p,rows,s)
    print(s["overall"],s["arms"])
