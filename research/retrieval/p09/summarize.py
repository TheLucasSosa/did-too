"""Count independent control by varying one source phase with both other phases fixed."""
import json,csv,sys,itertools
from collections import Counter,defaultdict
from materials import HERE,BASE,FIELDS,story,tokenizer
sys.path.insert(0,str(HERE.parent))
from auditlib import read_events,word,save

def score(p):
    tok,g,s=read_events(p,BASE,story,tokenizer,dict(read=816,check=12,isolation=216,immutable=240,block=8,prefill=144))
    assert all(r["exact"] for r in g["isolation"])
    docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
    outputs={}
    for r in g["read"]:
        k,arm,t=r["key"],r["arm"],r["target"]
        sel=tuple(r["selection"][f] for f in FIELDS)
        d=docs[k]
        assert tok.decode(d["prefixes"][sel[0]]+d["first"]+d["second"]+d["prompts"][sel[0]][t]["ids"])==d["prompts"][sel[0]][t]["text"]
        assert r["input_count"]==len(d["prompts"][sel[0]][t]["ids"])
        m=d["mapping"][t.removeprefix("named_")]
        a=next((l for l,v in m.items() if v.lower()==word(r)),"!")
        assert (a==sel[0])==r["correct"]
        outputs[k,arm,sel,t]=a
    assert len(outputs)==816 and sum("ids_identical" in e for e in g["read"])==72
    rows=[]
    for k,d in docs.items():
        stable=all(outputs[k,"clean",(l,l,l),t]==l for l in d["labels"] for t in FIELDS)
        for sel in itertools.product(d["labels"],repeat=3):
            n=len(set(sel))
            row=dict(key=k,family=d["family"],order=d["order"][0],sources=n,base_all=int(stable))
            for t,l in zip(FIELDS,sel):
                val=outputs[k,"test",sel,t]
                row[t+"_source"]=l
                row[t+"_response"]=d["mapping"][t].get(val,"!")
                row[t+"_row"]=val
                row[t+"_ok"]=int(val==l)
                if n==1: assert val==outputs[k,"clean",sel,t]
            row["exact"]=int(all(row[t+"_ok"] for t in FIELDS))
            row["valid"]=int(all(row[t+"_row"]!="!" for t in FIELDS))
            row["inferred_rows"]=len({row[t+"_row"] for t in FIELDS}) if row["valid"] else 0
            if n==3:
                for f in FIELDS[1:]:
                    named=outputs[k,"test",sel,"named_"+f]
                    row["named_"+f]=d["mapping"][f].get(named,"!")
                    row["named_"+f+"_ok"]=int(named==sel[0])
                row["strict"]=int(row["exact"] and stable and row["named_color_ok"] and row["named_size_ok"])
            rows.append(row)
    def counts(batch):
        return dict(n=len(batch),**{k:sum(p.get(k,0) for p in batch) for k in
            ("exact","valid","letter_ok","color_ok","size_ok","strict","base_all","named_color_ok","named_size_ok")},
            three_different=sum(r["inferred_rows"]==3 for r in batch))
    def results(batch):
        distinct=[r for r in batch if r["sources"]==3]
        matrix={t:{f:sum(r[t+"_row"]==r[f+"_source"] for r in distinct) for f in FIELDS} for t in FIELDS}
        lines={}
        for f in FIELDS:
            groups=defaultdict(list)
            for r in batch:groups[(r["key"],*(r[t+"_source"] for t in FIELDS if t!=f))].append(r)
            assert all(len(v)==3 for v in groups.values())
            lines[f]=dict(n=len(groups),tracks=sum(all(r[f+"_ok"] for r in v) for v in groups.values()),
                          exact=sum(all(r["exact"] for r in v) for v in groups.values()))
        return dict(all=counts(batch),clean=counts([r for r in batch if r["sources"]==1]),
                    distinct=counts(distinct),match=matrix,lines=lines)
    s["overall"]=results(rows)
    s["families"]={n:results([r for r in rows if r["family"]==n]) for n in sorted({r["family"] for r in rows})}
    s["order"]={n:results([r for r in rows if r["order"]==n]) for n in ("size","color")}
    both=defaultdict(list)
    for r in rows:
        both[r["family"],*(r[t+"_source"] for t in FIELDS)].append(r)
    assert len(both)==108 and all(len(v)==2 for v in both.values())
    s["both_orders"]=dict(exact=sum(all(r["exact"] for r in v) for v in both.values()),
          distinct=sum(all(r["sources"]==3 and r["exact"] for r in v) for v in both.values()),
          strict=sum(all(r.get("strict") for r in v) for v in both.values()))
    return rows,s

if __name__=="__main__":
    p=HERE/sys.argv[1]
    rows,s=score(p)
    save(p,rows,s)
    print(s["overall"])
