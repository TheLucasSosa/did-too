"""Paired early-list lookup control. Count failures in all denominators."""
import json,itertools,sys
from collections import Counter
from materials import HERE,BASE,FIELDS,ARMS,story,tokenizer
sys.path.insert(0,str(HERE.parent))
from auditlib import read_events,word,save

def score(p):
    tok,g,s=read_events(p,BASE,story,tokenizer,dict(read=720,check=12,isolation=216,immutable=288,block=24,prefill=648))
    docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
    for r in g["isolation"]:
        assert r["exact"] and r["delimiter"]==r["selection"]["early" if docs[r["key"]]["condition"]=="joint" else "letter"]
    outputs={}
    for r in g["read"]:
        key,arm,t=r["key"],r["arm"],r["target"]
        sel=tuple(r["selection"][f] for f in ("early","color","letter"))
        k=sel[-1]
        d=docs[key]
        q=d["prompts"][k][t]
        assert tok.decode(d["prefixes"][k]+d["first"]+d["second"]+q["ids"])==q["text"]
        assert r["input_count"]==len(q["ids"])
        m=d["mapping"][t.removeprefix("named_")]
        a=next((l for l,v in m.items() if v.lower()==word(r)),"!")
        assert (a==k)==r["correct"]
        outputs[key,arm,sel,t]=a
    assert len(outputs)==720 and sum("ids_identical" in r for r in g["read"])==144
    rows=[]
    for key,d in docs.items():
        stable=all(outputs[key,"clean",(l,l,l),t]==l for l in d["labels"] for t in FIELDS)
        for sel in [(l,l,l) for l in d["labels"]]+list(itertools.permutations(d["labels"])):
            i,j,k=sel
            test=lambda t:outputs[key,"test",sel,t]
            conflict=i!=k
            result=test("color")
            named=test("named_color") if conflict else None
            if not conflict:assert all(test(t)==outputs[key,"clean",sel,t] for t in FIELDS)
            rows.append(dict(key=key,family=d["family"],condition=d["condition"],conflict=int(conflict),
                early=i,table=j,visible=k,letter=test("letter"),color=d["mapping"]["color"].get(result,"!"),
                color_row=result,named_row=named,stable=int(stable),letter_ok=int(test("letter")==k),
                named_ok=int(named==k),early_win=int(result==i),table_win=int(result==j),
                visible_win=int(result==k),invalid=int(result=="!"),
                strict=int(stable and test("letter")==k and result==i and named==k)))
    def summarize(group):
        clean=[r for r in group if not r["conflict"]]
        conf=[r for r in group if r["conflict"]]
        return dict(clean_letter=sum(r["letter_ok"] for r in clean),clean_color=sum(r["visible_win"] for r in clean),
             **{t:sum(r[t] for r in conf) for t in ("letter_ok","named_ok","early_win","table_win","visible_win","invalid","strict")})
    s["arms"]={a:summarize([r for r in rows if r["condition"]==a]) for a in ARMS}
    s["families"]={o:{a:summarize([r for r in rows if r["family"]==o and r["condition"]==a])
                         for a in ARMS} for o in sorted({r["family"] for r in rows})}
    group={}
    for r in rows:
        if r["conflict"]:group.setdefault((r["family"],r["early"],r["table"],r["visible"]),{})[r["condition"]]=r
    assert len(group)==24 and all(len(g)==len(ARMS) for g in group.values())
    s["paired"]={a+"-"+b:{t:dict(Counter(str(x[a][t])+str(x[b][t]) for x in group.values()))
         for t in ("early_win","strict")} for a,b in itertools.combinations(ARMS,2)}
    return rows,s

if __name__=="__main__":
    p=HERE/sys.argv[1]
    rows,s=score(p)
    save(p,rows,s)
    print(s["arms"],s["paired"]["both-neither"])
