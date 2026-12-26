"""Evaluate all trials, including wrong clean answers. Do not infer transfer from agreement alone."""
from materials import HERE,BASE,tokenizer,story
from tags import FIELDS,gold
import sys,json
from collections import Counter,defaultdict
sys.path.insert(0,str(BASE/"morning"))
from auditlib import read_events,word,save
ARMS=("clean","rename","color","question")

def score(path):
    tok,g,s=read_events(path,BASE,story,tokenizer,dict(read=1056,check=12,block=32,immutable=264,isolation=64,prefill=512))
    s["changed"]=[sum(r["changes"][j] for r in g["isolation"]) for j in range(3)]
    docs=json.loads((HERE/"manifest.json").read_text())["docs"]
    out={(r["key"],r["current"],r["arm"],r["target"]):word(r) for r in g["read"]}
    assert len(out)==1056 and sum("ids_identical" in r for r in g["read"])==32
    rows=[]
    for d in docs:
        a,b=d["alphabet"][:2]
        m=d["palette"]
        for k,i in ((a,b),(b,a)):
            targets=gold(d,k)
            label={targets["color"]:"current_item",gold(d,i)["color"]:"temp_item",m[k]:"current_tag",m[i]:"temp_tag"}
            assert len(label)==4
            def answer(arm,t):return out[d["key"],k,arm,t]
            original=answer("clean","color")
            act=label.get(original,"invalid")
            for arm in ARMS:
                r=dict(key=d["key"],family=d["family"],layout=d["layout"],version=d["version"],
                       current=k,temp=i,new_current=d["assign"][k],new_temp=d["assign"][i],arm=arm,
                       clean_answer=original,baseline=act)
                for t in FIELDS:
                    v=answer(arm,t)
                    r[t]=v
                    r[t+"_ok"]=int(v==targets[t].lower())
                    r[t+"_valid"]=int(v.upper() in d["alphabet"] if t in ("old","new") else v in m.values())
                r["perfect"]=int(all(r[t+"_ok"] for t in FIELDS))
                r["outcome"]=label.get(r["color"],"invalid")
                r["switched"]=int(original!=r["color"])
                r["gained"]=int(r["outcome"]=="temp_item" and act!="temp_item")
                r["lost"]=int(r["outcome"]!="temp_item" and act=="temp_item")
                r["from_correct"]=int(act=="current_item" and r["outcome"]=="temp_item")
                r["new_id_temp"]=int(r["new"]==r["new_temp"].lower())
                rows.append(r)
    groups=defaultdict(list)
    controls=defaultdict(list)
    for r in rows:
        grp=(r["family"],r["layout"])
        if r["arm"]=="clean":controls[grp].append(r["perfect"])
        groups[(*grp,r["current"],r["arm"])].append(r)
    assert len(groups)==128 and all(len(v)==4 for v in controls.values())
    s["paired"]=[]
    for (f,j,k,arm),rs in groups.items():
        x,y=sorted(rs,key=lambda r:r["version"])
        assert x["new_temp"]!=y["new_temp"] and x["new_current"]==y["new_temp"]
        clean=all(controls[f,j])
        both=all(r["outcome"]=="temp_item" for r in rs)
        strict=both and clean and all(r["old_ok"] and r["named_ok"] for r in rs)
        s["paired"].append(dict(family=f,layout=j,current=k,arm=arm,clean=int(clean),both=int(both),
            strict=int(strict),twice_correct=int(all(r["color_ok"] for r in rs)),
            switched_both=int(both and all(r["switched"] for r in rs)),
            literal=int(all(r["outcome"]=="temp_tag" for r in rs))))
    def summarize(batch):
        selected={r["family"] for r in batch}
        return {a:arm_stats([r for r in batch if r["arm"]==a],[r for r in s["paired"] if r["family"] in selected and r["arm"]==a]) for a in ARMS}
    def arm_stats(batch,paired):
        return dict(answers=dict(Counter(r["outcome"] for r in batch)),
             by_pair={t:sum(r[t] for r in paired) for t in ("both","literal","twice_correct","clean","switched_both","strict")},
             valid=sum(r[t+"_valid"] for r in batch for t in FIELDS),
             **{t:sum(r[t] for r in batch) for t in ("old_ok","new_ok","color_ok","named_ok","perfect","switched","gained","lost","from_correct","new_id_temp")})
    s["overall"]=summarize(rows)
    s["families"]={f:summarize([r for r in rows if r["family"]==f]) for f in sorted({r["family"] for r in rows})}
    return rows,s
if __name__=="__main__":
    p=HERE/sys.argv[1]
    rows,s=score(p)
    save(p,rows,s)
    print(s["overall"])
