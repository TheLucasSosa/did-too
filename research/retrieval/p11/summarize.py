"""Locked paired analysis by letter, donor, color mapping, availability list and read timing."""
import json,sys,itertools
from collections import Counter,defaultdict
from materials import HERE,BASE,FIELDS,ARMS,story,tokenizer
sys.path.insert(0,str(HERE.parent))
from auditlib import read_events,word,save

PATHS=("both","table","question")
def score(p):
    tok,g,s=read_events(p,BASE,story,tokenizer,dict(read=1056,check=12,isolation=144,immutable=384,block=16,prefill=432))
    docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
    for r in g["isolation"]:assert r["exact"]
    for r in g["prefix_check"]:
        assert r["early_changed"]==r["table_changed"]==(r["selection"]["donor"]!=r["selection"]["letter"])
    outputs={}
    for r in g["read"]:
        key,arm,t=r["key"],r["arm"],r["target"]
        i,k=r["selection"]["donor"],r["selection"]["letter"]
        d=docs[key]
        q=d["prompts"][k][t]
        assert tok.decode(d["prefixes"][k]+d["first"]+d["second"]+q["ids"])==q["text"]
        assert r["input_count"]==len(q["ids"])
        m=d["mapping"][t.removeprefix("named_")]
        a=next((l for l,v in m.items() if v.lower()==word(r)),"!")
        assert (a==k)==r["correct"]
        outputs[key,arm,i,k,t]=a
    assert len(outputs)==1056 and sum("ids_identical" in r for r in g["read"])==96
    rows=[]
    s["clean"]={}
    for key,d in docs.items():
        controls={t:sum(outputs[key,"clean",k,k,t]==k for k in d["labels"]) for t in FIELDS}
        s["clean"][key]=controls
        stable=all(v==3 for v in controls.values())
        for k in d["labels"]:
            assert all(outputs[key,"clean",k,k,t]==outputs[key,"identity",k,k,t] for t in FIELDS)
        for i,k in itertools.permutations(d["labels"],2):
            for arm in PATHS:
                test=lambda t:outputs[key,arm,i,k,t]
                result=test("color")
                named=test("named_color")
                rows.append(dict(key=key,family=d["family"],version=d["version"],condition=d["condition"],
                    arm=arm,donor=i,visible=k,expected=d["mapping"]["color"][k],alternative=d["mapping"]["color"][i],
                    letter=test("letter"),color=d["mapping"]["color"].get(result,"!"),color_row=result,
                    named_row=named,stable=int(stable),letter_ok=int(test("letter")==k),named_ok=int(named==k),
                    donor_win=int(result==i),visible_win=int(result==k),other_win=int(result not in (i,k,"!")),
                    invalid=int(result=="!"),strict=int(stable and test("letter")==k and result==i and named==k)))
    def summarize(group):
        strict=defaultdict(list)
        for r in group:strict[r["family"],r["visible"]].append(r["strict"])
        assert all(len(v)==4 for v in strict.values())
        return dict(n=len(group),complete=sum(all(v) for v in strict.values()),groups=len(strict),
             **{t:sum(r[t] for r in group) for t in ("stable","letter_ok","named_ok","donor_win","visible_win","other_win","invalid","strict")})
    def results(group):
        return {c:{a:summarize([r for r in group if r["arm"]==a and r["condition"]==c]) for a in PATHS} for c in ARMS}
    s["arms"]=results(rows)
    s["families"]={o:results([r for r in rows if r["family"]==o]) for o in sorted({r["family"] for r in rows})}
    by_pair=defaultdict(dict)
    for r in rows:
        by_pair[r["family"],r["version"],r["donor"],r["visible"]][r["condition"]+"_"+r["arm"]]=r
    assert len(by_pair)==48 and all(len(v)==6 for v in by_pair.values())
    s["paired"]={a+"-"+b:{t:dict(Counter(str(x[a][t])+str(x[b][t]) for x in by_pair.values()))
         for t in ("donor_win","strict")} for a,b in itertools.combinations(next(iter(by_pair.values())),2)}
    return rows,s

if __name__=="__main__":
    p=HERE/sys.argv[1]
    rows,s=score(p)
    save(p,rows,s)
    print(s["arms"],s["paired"]["same_table-same_question"])
